"""Analytical queries for officer distribution and course completion."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import and_, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import CourseAttendance
from app.models.courses import Course
from app.models.personnel import Corps, Officer, Rank
from app.models.workflow import CourseAssignment
from app.schemas.reports import (
    CompletionReport,
    CorpsReport,
    CourseCompletionRow,
    OfficerCorpsRow,
    OfficerRankRow,
    RankReport,
    ReportsSummary,
)

COMPLETION_STATUSES = ("completed", "incomplete", "withdrawn")


async def officers_by_rank(session: AsyncSession) -> list[OfficerRankRow]:
    rows = (
        await session.execute(
            select(
                Rank.id,
                Rank.title,
                Rank.abbreviation,
                Rank.precedence,
                func.count(Officer.id),
            )
            .select_from(Rank)
            .outerjoin(
                Officer,
                and_(Officer.rank_id == Rank.id, Officer.is_active.is_(True)),
            )
            .group_by(Rank.id, Rank.title, Rank.abbreviation, Rank.precedence)
            .order_by(Rank.precedence)
        )
    ).all()
    return [
        OfficerRankRow(
            rank_id=rank_id,
            rank=title,
            abbreviation=abbreviation,
            precedence=precedence,
            officer_count=count,
        )
        for rank_id, title, abbreviation, precedence, count in rows
    ]


async def officers_by_corps(session: AsyncSession) -> list[OfficerCorpsRow]:
    rows = (
        await session.execute(
            select(Corps.id, Corps.name, Corps.code, func.count(Officer.id))
            .select_from(Corps)
            .outerjoin(
                Officer,
                and_(Officer.corps_id == Corps.id, Officer.is_active.is_(True)),
            )
            .group_by(Corps.id, Corps.name, Corps.code)
            .order_by(Corps.name)
        )
    ).all()
    return [
        OfficerCorpsRow(
            corps_id=corps_id,
            corps=name,
            code=code,
            officer_count=count,
        )
        for corps_id, name, code, count in rows
    ]


def _rate(completed: int, roster: int) -> float:
    return round((completed / roster) * 100, 1) if roster else 0.0


async def course_completion_rates(
    session: AsyncSession,
    *,
    status: str | None = None,
    limit: int = 100,
) -> list[CourseCompletionRow]:
    roster = func.count(CourseAssignment.id).filter(
        CourseAssignment.status != "cancelled"
    )
    completed = func.coalesce(
        func.sum(
            case((CourseAttendance.completion_status == "completed", 1), else_=0)
        ),
        0,
    )
    incomplete = func.coalesce(
        func.sum(
            case((CourseAttendance.completion_status == "incomplete", 1), else_=0)
        ),
        0,
    )
    withdrawn = func.coalesce(
        func.sum(
            case((CourseAttendance.completion_status == "withdrawn", 1), else_=0)
        ),
        0,
    )

    statement = (
        select(
            Course.id,
            Course.code,
            Course.title,
            Course.status,
            Course.start_date,
            Course.end_date,
            roster.label("roster_count"),
            completed.label("completed_count"),
            incomplete.label("incomplete_count"),
            withdrawn.label("withdrawn_count"),
        )
        .select_from(Course)
        .outerjoin(
            CourseAssignment,
            and_(
                CourseAssignment.course_id == Course.id,
                CourseAssignment.status != "cancelled",
            ),
        )
        .outerjoin(
            CourseAttendance,
            CourseAttendance.assignment_id == CourseAssignment.id,
        )
        .where(Course.status != "archived")
        .group_by(
            Course.id,
            Course.code,
            Course.title,
            Course.status,
            Course.start_date,
            Course.end_date,
        )
        .order_by(
            Course.start_date.desc().nulls_last(),
            Course.code,
        )
        .limit(limit)
    )
    if status:
        statement = statement.where(Course.status == status)

    rows = (await session.execute(statement)).all()
    return [
        CourseCompletionRow(
            course_id=course_id,
            code=code,
            title=title,
            status=course_status,
            start_date=start,
            end_date=end,
            roster_count=roster_count,
            completed_count=completed_count,
            incomplete_count=incomplete_count,
            withdrawn_count=withdrawn_count,
            completion_rate=_rate(completed_count, roster_count),
        )
        for (
            course_id,
            code,
            title,
            course_status,
            start,
            end,
            roster_count,
            completed_count,
            incomplete_count,
            withdrawn_count,
        ) in rows
    ]


async def active_officer_total(session: AsyncSession) -> int:
    return (
        await session.scalar(
            select(func.count()).select_from(Officer).where(Officer.is_active.is_(True))
        )
    ) or 0


async def _active_course_total(session: AsyncSession) -> int:
    return (
        await session.scalar(
            select(func.count()).select_from(Course).where(Course.status != "archived")
        )
    ) or 0


def _summary(
    *,
    generated_at: datetime,
    active_officers: int,
    courses: int,
    rows: list[CourseCompletionRow],
) -> ReportsSummary:
    roster = sum(row.roster_count for row in rows)
    completed = sum(row.completed_count for row in rows)
    return ReportsSummary(
        generated_at=generated_at,
        active_officers=active_officers,
        courses=courses,
        roster_count=roster,
        completed_count=completed,
        completion_rate=_rate(completed, roster),
    )


async def rank_report(session: AsyncSession) -> RankReport:
    now = datetime.now(UTC)
    rows = await officers_by_rank(session)
    return RankReport(
        generated_at=now,
        items=rows,
        total_officers=sum(row.officer_count for row in rows),
    )


async def corps_report(session: AsyncSession) -> CorpsReport:
    now = datetime.now(UTC)
    rows = await officers_by_corps(session)
    return CorpsReport(
        generated_at=now,
        items=rows,
        total_officers=sum(row.officer_count for row in rows),
    )


async def completion_report(
    session: AsyncSession, *, status: str | None = None, limit: int = 100
) -> CompletionReport:
    now = datetime.now(UTC)
    rows = await course_completion_rates(session, status=status, limit=limit)
    return CompletionReport(
        generated_at=now,
        summary=_summary(
            generated_at=now,
            active_officers=await active_officer_total(session),
            courses=await _active_course_total(session),
            rows=rows,
        ),
        items=rows,
    )


__all__ = [
    "COMPLETION_STATUSES",
    "active_officer_total",
    "completion_report",
    "corps_report",
    "course_completion_rates",
    "officers_by_corps",
    "officers_by_rank",
    "rank_report",
]
