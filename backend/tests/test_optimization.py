"""Optimization phase acceptance tests (PT-10 series).

Traceability:
PT-10.01 eligibility result pages are cached and served without touching the DB,
PT-10.02 archiving an officer invalidates every cached eligibility page,
PT-10.03 changing course rules invalidates that course's cached page,
PT-10.04 background eligibility job persists the same result as the sync run,
PT-10.05 background CSV onboarding job imports officers,
PT-10.06 background endpoints return 202 with a task id,
PT-10.07 broker failure returns 503 instead of a 500,
PT-10.08 audit partitions are planned by month and degrade on SQLite,
PT-10.09 the audit model uses a composite primary key and RANGE partitioning,
PT-10.10 the cache facade stores values and bumps epochs,
PT-10.11 the cache can be disabled entirely.
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.cache import Cache
from app.core.config import Settings
from app.db.partitions import ensure_audit_partitions, partition_plan
from app.models.audit import AuditLog
from app.models.eligibility import CourseEligibilityEvaluation
from app.models.personnel import Officer
from app.models.user import User
from app.services import jobs
from app.services.background import BackgroundDispatchError
from tests.conftest import TEST_ADMIN_EMAIL
from tests.test_eligibility import (
    _course_payload,
    _create_course,
    _create_officer,
    _login,
    _reference,
    _run,
)


async def _results(client: AsyncClient, course_id: str) -> Any:
    response = await client.get(f"/api/v1/courses/{course_id}/eligibility/results")
    assert response.status_code == 200, response.text
    return response


def _categories(result: Any) -> list[str]:
    return [item["category"] for item in result.json()["items"]]


async def _admin_id(factory: async_sessionmaker[AsyncSession]) -> uuid.UUID:
    async with factory() as session:
        admin = await session.scalar(select(User).where(User.email == TEST_ADMIN_EMAIL))
        assert admin is not None
        return admin.id


async def _prepare(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
) -> tuple[dict[str, Any], dict[str, Any]]:
    await _login(client)
    reference = await _reference(client)
    course = await _create_course(client, reference)
    officer = await _create_officer(client, reference, "N/OPT-001")
    await _run(client, course["id"])
    return course, officer


async def test_pt10_01_eligibility_pages_are_served_from_cache(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    course, _ = await _prepare(client, seeded_factory)

    first = await _results(client, course["id"])
    assert first.headers["x-cache"] == "MISS"
    assert _categories(first) == ["pending_verification"]

    async with seeded_factory() as session:
        await session.execute(
            update(CourseEligibilityEvaluation)
            .where(CourseEligibilityEvaluation.course_id == uuid.UUID(course["id"]))
            .values(category="not_eligible", decision_reason="Drifted outside the API.")
        )
        await session.commit()

    cached = await _results(client, course["id"])
    assert cached.headers["x-cache"] == "HIT"
    assert _categories(cached) == ["pending_verification"]

    cors = await client.get(
        f"/api/v1/courses/{course['id']}/eligibility/results",
        headers={"Origin": "http://localhost:5173"},
    )
    assert cors.headers["x-cache"] == "HIT"
    assert cors.headers["access-control-allow-origin"] == "http://localhost:5173"

    bypass = await client.get(
        f"/api/v1/courses/{course['id']}/eligibility/results",
        headers={"Cache-Control": "no-cache"},
    )
    assert bypass.status_code == 200
    assert "x-cache" not in bypass.headers
    assert _categories(bypass) == ["not_eligible"]


async def test_pt10_02_officer_changes_invalidate_cached_pages(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    course, officer = await _prepare(client, seeded_factory)
    first = await _results(client, course["id"])
    assert first.headers["x-cache"] == "MISS"
    assert first.json()["total"] == 1

    archived = await client.delete(f"/api/v1/officers/{officer['id']}")
    assert archived.status_code == 204, archived.text

    refreshed = await _results(client, course["id"])
    assert refreshed.headers["x-cache"] == "MISS"
    assert refreshed.json()["total"] == 0


async def test_pt10_03_rule_changes_invalidate_course_cache(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    course, _ = await _prepare(client, seeded_factory)
    reference = await _reference(client)
    first = await _results(client, course["id"])
    assert first.headers["x-cache"] == "MISS"
    assert first.json()["total"] == 1

    payload = _course_payload(reference, ranks=("MAJ",))
    replaced = await client.put(
        f"/api/v1/courses/{course['id']}/eligibility",
        json=payload["eligibility"],
    )
    assert replaced.status_code == 200, replaced.text

    refreshed = await _results(client, course["id"])
    assert refreshed.headers["x-cache"] == "MISS"
    assert refreshed.json()["total"] == 0


async def test_pt10_04_background_eligibility_job_matches_sync_run(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course = await _create_course(client, reference)
    await _create_officer(client, reference, "N/OPT-002")
    actor_id = await _admin_id(seeded_factory)

    result = await jobs.recalculate_course_eligibility(
        uuid.UUID(course["id"]), actor_id, session_factory=seeded_factory
    )

    assert result["course"] == course["code"]
    assert result["total"] == 1
    assert result["summary"]["pending_verification"] == 1
    async with seeded_factory() as session:
        stored = (
            await session.scalars(
                select(CourseEligibilityEvaluation).where(
                    CourseEligibilityEvaluation.course_id == uuid.UUID(course["id"])
                )
            )
        ).all()
    assert len(stored) == 1


async def test_pt10_05_background_csv_job_imports_officers(
    seeded_factory: async_sessionmaker[AsyncSession],
) -> None:
    csv_text = (
        "service_number,intake_number,first_name,last_name,rank,corps\n"
        "N/OPT-900,NA/DSSC/45,Queued,Import,CAPT,INF\n"
    )

    result = await jobs.import_officers(csv_text, session_factory=seeded_factory)

    assert result["created"] == 1
    assert result["failed"] == 0
    async with seeded_factory() as session:
        officer = await session.scalar(
            select(Officer).where(Officer.service_number == "N/OPT-900")
        )
        assert officer is not None


async def test_pt10_06_background_endpoints_return_accepted(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _login(client)
    reference = await _reference(client)
    course = await _create_course(client, reference)
    monkeypatch.setattr(
        "app.api.v1.courses.dispatch_task", lambda name, *args: "task-abc"
    )

    response = await client.post(
        f"/api/v1/courses/{course['id']}/eligibility/run",
        params={"background": "true"},
    )
    assert response.status_code == 202, response.text
    body = response.json()
    assert body["task_id"] == "task-abc"
    assert body["status_url"].endswith("/tasks/task-abc")

    run_all = await client.post("/api/v1/courses/eligibility/run-all")
    assert run_all.status_code == 202, run_all.text
    assert run_all.json()["task_id"] == "task-abc"

    monkeypatch.setattr(
        "app.api.v1.officers.dispatch_task", lambda name, *args: "task-csv"
    )
    imported = await client.post(
        "/api/v1/officers/import",
        params={"background": "true"},
        files={
            "file": (
                "officers.csv",
                "service_number,intake_number,first_name,last_name,rank,corps\n",
                "text/csv",
            )
        },
    )
    assert imported.status_code == 202, imported.text
    assert imported.json()["task_id"] == "task-csv"


async def test_pt10_07_broker_failure_returns_service_unavailable(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _login(client)
    reference = await _reference(client)
    course = await _create_course(client, reference)

    def _unavailable(name: str, *args: Any) -> str:
        raise BackgroundDispatchError("Background processing is unavailable.")

    monkeypatch.setattr("app.api.v1.courses.dispatch_task", _unavailable)
    response = await client.post(
        f"/api/v1/courses/{course['id']}/eligibility/run",
        params={"background": "true"},
    )
    assert response.status_code == 503, response.text
    assert "unavailable" in response.json()["detail"].lower()


def test_pt10_08_audit_partition_plan_and_model_shape() -> None:
    plan = partition_plan(2, start=date(2026, 11, 14))
    assert [name for name, _, _ in plan] == [
        "audit_logs_2026_11",
        "audit_logs_2026_12",
        "audit_logs_2027_01",
    ]
    assert plan[1][1:] == ("2026-12-01", "2027-01-01")

    primary_key = [column.name for column in AuditLog.__table__.primary_key.columns]
    assert primary_key == ["id", "timestamp"]
    assert (
        AuditLog.__table__.dialect_options["postgresql"]["partition_by"]
        == "RANGE (timestamp)"
    )


async def test_pt10_09_audit_partitions_are_a_noop_on_sqlite(
    seeded_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with seeded_factory() as session:
        assert await ensure_audit_partitions(session, months_ahead=3) == []

        entry = AuditLog(
            action_type="test.partition",
            target_entity="Partition probe",
            description="Inserted by PT-10.09.",
        )
        session.add(entry)
        await session.commit()
        loaded = await session.get(AuditLog, (entry.id, entry.timestamp))
        assert loaded is not None
        assert loaded.action_type == "test.partition"


async def test_pt10_10_cache_facade_roundtrip_and_epochs() -> None:
    cache = Cache(
        Settings(cache_backend="memory", eligibility_cache_ttl_seconds=30)
    )
    key = cache.key("demo")
    assert cache.enabled
    assert not cache.using_redis
    assert await cache.get_text(key) is None

    await cache.set_text(key, "payload")
    assert await cache.get_text(key) == "payload"
    assert await cache.version("demo") == 0

    await cache.bump("demo")
    assert await cache.version("demo") == 1
    assert await cache.versions(["demo", "other"]) == [1, 0]

    await cache.clear()
    assert await cache.get_text(key) is None


def test_pt10_11_cache_can_be_disabled() -> None:
    cache = Cache(Settings(cache_backend="disabled"))
    assert not cache.enabled
