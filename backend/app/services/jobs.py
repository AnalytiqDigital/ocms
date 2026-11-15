"""Async job bodies executed by Celery workers.

Each function accepts an optional ``session_factory``: workers pass ``None`` and
get a short-lived engine bound to the task (safe for the prefork model), while
tests inject the SQLite fixture and exercise exactly the production code path.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.db.partitions import ensure_audit_partitions
from app.models.courses import Course
from app.models.user import User
from app.services.courses import CourseError, CourseValidationError, get_course
from app.services.eligibility import run_course_eligibility
from app.services.officers import import_officers_from_csv

TASK_RECALCULATE_COURSE = "ocms.recalculate_course_eligibility"
TASK_RECALCULATE_ALL = "ocms.recalculate_all_eligibility"
TASK_IMPORT_OFFICERS = "ocms.import_officers"
TASK_ENSURE_AUDIT_PARTITIONS = "ocms.ensure_audit_partitions"

SessionFactory = async_sessionmaker[AsyncSession]


class JobError(Exception):
    """A background job could not start or complete."""


@asynccontextmanager
async def job_session(
    session_factory: SessionFactory | None,
) -> AsyncIterator[AsyncSession]:
    if session_factory is not None:
        async with session_factory() as session:
            yield session
        return

    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    factory = async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
    )
    try:
        async with factory() as session:
            yield session
    finally:
        await engine.dispose()


async def _require_actor(session: AsyncSession, actor_id: uuid.UUID | None) -> User:
    if actor_id is None:
        raise JobError("A requesting user is required to stamp the evaluation.")
    actor = await session.get(User, actor_id)
    if actor is None:
        raise JobError("The requesting user no longer exists; rerun the job from the UI.")
    return actor


async def recalculate_course_eligibility(
    course_id: uuid.UUID,
    actor_id: uuid.UUID | None,
    *,
    session_factory: SessionFactory | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    async with job_session(session_factory) as session:
        course = await get_course(session, course_id)
        actor = await _require_actor(session, actor_id)
        result = await run_course_eligibility(
            session, course, actor=actor, page=page, page_size=page_size
        )
        return {
            "course_id": str(course.id),
            "course": course.code,
            "total": result.total,
            "summary": result.summary.model_dump(),
            "last_evaluated_at": (
                result.last_evaluated_at.isoformat()
                if result.last_evaluated_at is not None
                else None
            ),
        }


async def recalculate_all_course_eligibility(
    actor_id: uuid.UUID | None,
    *,
    session_factory: SessionFactory | None = None,
    page_size: int = 1,
) -> dict[str, Any]:
    async with job_session(session_factory) as session:
        actor = await _require_actor(session, actor_id)
        course_ids = list(
            (
                await session.scalars(
                    select(Course.id)
                    .where(Course.status != "archived")
                    .order_by(Course.created_at)
                )
            ).all()
        )
        evaluated: list[str] = []
        skipped: list[str] = []
        for course_id in course_ids:
            course = await get_course(session, course_id)
            try:
                await run_course_eligibility(
                    session, course, actor=actor, page=1, page_size=page_size
                )
            except CourseValidationError:
                skipped.append(course.code)
            except CourseError as exc:
                raise JobError(f"Eligibility run failed for {course.code}: {exc}") from exc
            else:
                evaluated.append(course.code)
        return {
            "courses": len(course_ids),
            "evaluated": evaluated,
            "skipped": skipped,
        }


async def import_officers(
    csv_text: str,
    *,
    session_factory: SessionFactory | None = None,
) -> dict[str, Any]:
    async with job_session(session_factory) as session:
        result = await import_officers_from_csv(session, csv_text.encode("utf-8"))
        return result.model_dump(mode="json")


async def ensure_audit_partition_set(
    *,
    session_factory: SessionFactory | None = None,
    months_ahead: int | None = None,
) -> dict[str, Any]:
    async with job_session(session_factory) as session:
        created = await ensure_audit_partitions(
            session,
            months_ahead=(
                months_ahead
                if months_ahead is not None
                else get_settings().audit_partition_months_ahead
            ),
        )
        await session.commit()
        return {"created": created, "count": len(created)}


__all__ = [
    "JobError",
    "TASK_ENSURE_AUDIT_PARTITIONS",
    "TASK_IMPORT_OFFICERS",
    "TASK_RECALCULATE_ALL",
    "TASK_RECALCULATE_COURSE",
    "ensure_audit_partition_set",
    "import_officers",
    "job_session",
    "recalculate_all_course_eligibility",
    "recalculate_course_eligibility",
]
