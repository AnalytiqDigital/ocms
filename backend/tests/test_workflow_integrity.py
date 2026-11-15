"""Workflow integrity regressions (PT-9 series).

PT-9.01: a verified grade writes the officer course history consumed by the
eligibility engine, so duplicate attendance is detected and prerequisites work.
PT-9.02: written requirements are advisory and prerequisites are optional, so a
course can be created, published, and assessed without blocking the pool.
PT-9.03: the course-history backfill is idempotent.
PT-9.04: nominations are refused outside the configured open/close window.
PT-9.05: changing course criteria discards screening results that have gone stale.
PT-9.06: changing an officer's qualifying data discards their screening results.
PT-9.07: a nomination re-evaluates the officer instead of trusting an old snapshot.
PT-9.08: officer accounts only see their own nominations.
PT-9.09: cancelling a roster entry is audited and frees the slot.
PT-9.10: a capacity or duplicate 409 names the recovery path and approval
succeeds once the roster entry is cancelled.
PT-9.11: roster cancellation requires assignments:manage and a justification.
PT-9.12: an assessment run evaluates the whole active roster but returns a
paginated summary instead of every result in one body.
PT-9.13: command-day boundaries follow the configured business timezone.
PT-9.14: attendance cannot be recorded on a cancelled assignment.
PT-9.15: a completed assignment cannot be cancelled.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.clock import business_timezone, local_today, to_local
from app.models.audit import AuditLog
from app.models.courses import Course
from app.models.eligibility import CourseEligibilityEvaluation, OfficerCourseRecord
from app.models.personnel import Officer
from scripts.backfill_course_records import BackfillSummary, backfill
from tests.test_assessments import _assign, _complete, _patch_attendance
from tests.test_eligibility import _course_payload, _create_officer
from tests.test_nominations import (
    _action,
    _action_ok,
    _add_record,
    _approve_path,
    _create_course,
    _create_nomination,
    _login,
    _lookup,
    _nomination_payload,
    _prepare,
    _reference,
    _run,
)

COMPLETED_COURSE_MESSAGE = "already completed this course"


def _by_service(result: dict[str, Any], service_number: str) -> dict[str, Any]:
    match = [
        item
        for item in result["items"]
        if item["officer"]["service_number"] == service_number
    ]
    assert len(match) == 1, result
    return match[0]


def _check_statuses(item: dict[str, Any]) -> dict[str, str]:
    return {check["code"]: check["status"] for check in item["checks"]}


async def _course_records(
    factory: async_sessionmaker[AsyncSession],
    course_id: str,
    officer_id: str,
) -> list[OfficerCourseRecord]:
    async with factory() as session:
        return list(
            (
                await session.scalars(
                    select(OfficerCourseRecord).where(
                        OfficerCourseRecord.course_id == UUID(course_id),
                        OfficerCourseRecord.officer_id == UUID(officer_id),
                    )
                )
            ).all()
        )


async def test_pt9_01_verified_grade_writes_course_history(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course = await _create_course(
        client, reference, code="PT9-HIST-901", legacy_number=9901
    )
    officer = await _create_officer(client, reference, "N/PT9-001")
    await _add_record(seeded_factory, "N/PT9-001", "RC-BCT-01")
    await _run(client, course["id"])

    attendance = await _assign(client, course, officer)
    await _complete(client, attendance["id"])
    graded = await client.put(
        f"/api/v1/course-grades/{attendance['assignment_id']}",
        json={"grade": "distinction", "score": "92.50", "remarks": "Outstanding"},
    )
    assert graded.status_code == 200, graded.text

    records = await _course_records(
        seeded_factory, course["id"], officer["id"]
    )
    assert len(records) == 1
    assert records[0].status == "completed"
    assert records[0].completion_date is not None
    assert records[0].grade == "distinction"

    amended = await client.put(
        f"/api/v1/course-grades/{attendance['assignment_id']}",
        json={"grade": "merit", "score": 84, "remarks": "Moderated score"},
    )
    assert amended.status_code == 200, amended.text
    records = await _course_records(seeded_factory, course["id"], officer["id"])
    assert len(records) == 1
    assert records[0].grade == "merit"

    rerun = _by_service(await _run(client, course["id"]), "N/PT9-001")
    assert rerun["category"] == "not_eligible"
    assert COMPLETED_COURSE_MESSAGE in rerun["decision_reason"]


async def test_pt9_02_advisory_requirements_and_optional_prerequisites(
    client: AsyncClient,
) -> None:
    await _login(client)
    reference = await _reference(client)
    payload = _course_payload(
        reference,
        code="PT9-OPT-902",
        legacy_number=9902,
        min_time_in_rank_months=0,
        min_years_of_service=0,
        additional_requirements="Medical fitness category A.",
        prerequisites=[],
    )
    created = await client.post("/api/v1/courses", json=payload)
    assert created.status_code == 201, created.text
    course = created.json()
    assert course["eligibility"]["prerequisites"] == []
    assert course["eligibility_complete"] is True

    published = await client.post(f"/api/v1/courses/{course['id']}/publish")
    assert published.status_code == 200, published.text

    officer = await _create_officer(client, reference, "N/PT9-002")
    result = _by_service(await _run(client, course["id"]), officer["service_number"])
    assert result["category"] == "eligible"
    assert _check_statuses(result)["additional_requirements"] == "info"
    assert "Medical fitness category A." in result["decision_reason"]
    assert "verify at nomination review" in result["decision_reason"]


async def test_pt9_03_backfill_is_idempotent(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course = await _create_course(
        client, reference, code="PT9-BACK-903", legacy_number=9903
    )
    officer = await _create_officer(client, reference, "N/PT9-003")
    await _add_record(seeded_factory, "N/PT9-003", "RC-BCT-01")
    await _run(client, course["id"])

    attendance = await _assign(client, course, officer)
    await _complete(client, attendance["id"])
    graded = await client.put(
        f"/api/v1/course-grades/{attendance['assignment_id']}",
        json={"grade": "pass", "score": 70, "remarks": ""},
    )
    assert graded.status_code == 200, graded.text

    async with seeded_factory() as session:
        record = await session.scalar(
            select(OfficerCourseRecord).where(
                OfficerCourseRecord.course_id == UUID(course["id"]),
                OfficerCourseRecord.officer_id == UUID(officer["id"]),
            )
        )
        assert record is not None
        await session.delete(record)
        await session.commit()

    async with seeded_factory() as session:
        dry_run = await backfill(session, apply=False)
    assert dry_run == BackfillSummary(examined=1, created=1, skipped=0)

    async with seeded_factory() as session:
        applied = await backfill(session, apply=True)
    assert applied == BackfillSummary(examined=1, created=1, skipped=0)

    records = await _course_records(
        seeded_factory, course["id"], officer["id"]
    )
    assert len(records) == 1
    assert records[0].status == "completed"
    assert records[0].grade == "pass"

    async with seeded_factory() as session:
        repeated = await backfill(session, apply=True)
    assert repeated == BackfillSummary(examined=1, created=0, skipped=1)


async def _set_course_window(
    factory: async_sessionmaker[AsyncSession],
    course_id: str,
    *,
    open_date: date | None,
    close_date: date | None,
) -> None:
    async with factory() as session:
        course = await session.get(Course, UUID(course_id))
        assert course is not None
        course.nomination_open_date = open_date
        course.nomination_close_date = close_date
        await session.commit()


async def _stored_category(
    factory: async_sessionmaker[AsyncSession],
    course_id: str,
    officer_id: str,
) -> str | None:
    async with factory() as session:
        row = await session.scalar(
            select(CourseEligibilityEvaluation).where(
                CourseEligibilityEvaluation.course_id == UUID(course_id),
                CourseEligibilityEvaluation.officer_id == UUID(officer_id),
            )
        )
        return None if row is None else row.category


async def test_pt9_04_nomination_window_is_enforced(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)
    today = local_today()

    await _set_course_window(
        seeded_factory,
        course["id"],
        open_date=today - timedelta(days=20),
        close_date=today - timedelta(days=1),
    )
    closed = await client.post(
        "/api/v1/nominations",
        json=_nomination_payload(course["id"], officers[0]["id"]),
    )
    assert closed.status_code == 422, closed.text
    assert "closed on" in closed.json()["detail"]

    await _set_course_window(
        seeded_factory,
        course["id"],
        open_date=today + timedelta(days=1),
        close_date=today + timedelta(days=20),
    )
    upcoming = await client.post(
        "/api/v1/nominations",
        json=_nomination_payload(course["id"], officers[0]["id"]),
    )
    assert upcoming.status_code == 422, upcoming.text
    assert "open on" in upcoming.json()["detail"]

    await _set_course_window(
        seeded_factory,
        course["id"],
        open_date=today - timedelta(days=10),
        close_date=today + timedelta(days=10),
    )
    draft = await _create_nomination(
        client, course["id"], officers[0]["id"], submit=False
    )
    assert draft["status"] == "draft"

    await _set_course_window(
        seeded_factory,
        course["id"],
        open_date=today - timedelta(days=20),
        close_date=today - timedelta(days=1),
    )
    late = await client.post(
        f"/api/v1/nominations/{draft['id']}/submit", json={"comment": ""}
    )
    assert late.status_code == 422, late.text
    assert "closed on" in late.json()["detail"]


async def test_pt9_05_rule_change_discards_stale_screening(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)

    ranks = _lookup(reference["ranks"])
    corps = _lookup(reference["corps"])
    officer_types = _lookup(reference["officer_types"])
    prerequisites = _lookup(reference["prerequisite_courses"])
    criteria = {
        "eligible_rank_ids": [ranks["CAPT"]["id"]],
        "eligible_corps_ids": [corps["INF"]["id"]],
        "eligible_officer_type_ids": [officer_types["REG"]["id"]],
        "min_time_in_rank_months": 0,
        "min_years_of_service": 0,
        "additional_requirements": "",
        "prerequisites": [
            {
                "prerequisite_course_id": prerequisites["RC-BCT-01"]["id"],
                "requirement": prerequisites["RC-BCT-01"]["title"],
                "is_mandatory": True,
                "notes": "",
            }
        ],
    }

    unchanged = await client.put(
        f"/api/v1/courses/{course['id']}/eligibility", json=criteria
    )
    assert unchanged.status_code == 200, unchanged.text
    screening = await client.get(
        f"/api/v1/courses/{course['id']}/eligibility/results"
    )
    assert screening.json()["total"] == 4

    changed = await client.put(
        f"/api/v1/courses/{course['id']}/eligibility",
        json={**criteria, "eligible_rank_ids": [ranks["MAJ"]["id"]]},
    )
    assert changed.status_code == 200, changed.text
    screening = await client.get(
        f"/api/v1/courses/{course['id']}/eligibility/results"
    )
    assert screening.json()["total"] == 0

    blocked = await client.post(
        "/api/v1/nominations",
        json=_nomination_payload(course["id"], officers[0]["id"]),
    )
    assert blocked.status_code == 409, blocked.text
    assert "Run the course eligibility assessment" in blocked.json()["detail"]

    rerun = _by_service(await _run(client, course["id"]), "N/NOM-001")
    assert rerun["category"] == "not_eligible"


async def test_pt9_06_officer_change_discards_own_screening(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)

    officer_types = _lookup(reference["officer_types"])
    patched = await client.patch(
        f"/api/v1/officers/{officers[0]['id']}",
        json={"officer_type_id": officer_types["DSSC"]["id"]},
    )
    assert patched.status_code == 200, patched.text

    assert (
        await _stored_category(
            seeded_factory, course["id"], officers[0]["id"]
        )
        is None
    )
    screening = await client.get(
        f"/api/v1/courses/{course['id']}/eligibility/results"
    )
    assert screening.json()["total"] == 3

    blocked = await client.post(
        "/api/v1/nominations",
        json=_nomination_payload(course["id"], officers[0]["id"]),
    )
    assert blocked.status_code == 409, blocked.text
    assert "Run the course eligibility assessment" in blocked.json()["detail"]

    rerun = _by_service(await _run(client, course["id"]), "N/NOM-001")
    assert rerun["category"] == "not_eligible"


async def test_pt9_07_nomination_recomputes_eligibility(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course = await _create_course(
        client, reference, code="PT9-REFRESH-907", legacy_number=9907
    )
    officer = await _create_officer(client, reference, "N/PT9-007")
    await _add_record(seeded_factory, "N/PT9-007", "YO-BOC-02")

    initial = _by_service(await _run(client, course["id"]), "N/PT9-007")
    assert initial["category"] == "not_eligible"
    assert (
        await _stored_category(seeded_factory, course["id"], officer["id"])
        == "not_eligible"
    )

    await _add_record(seeded_factory, "N/PT9-007", "RC-BCT-01")
    nomination = await _create_nomination(
        client, course["id"], officer["id"]
    )
    assert nomination["eligibility_category"] == "eligible"
    assert (
        await _stored_category(seeded_factory, course["id"], officer["id"])
        == "eligible"
    )


async def test_pt9_08_officer_account_sees_only_own_nominations(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)
    first = await _create_nomination(
        client, course["id"], officers[0]["id"]
    )
    second = await _create_nomination(
        client, course["id"], officers[1]["id"]
    )

    roles = (await client.get("/api/v1/admin/roles")).json()
    officer_role = next(role for role in roles if role["code"] == "officer")
    created = await client.post(
        "/api/v1/admin/users",
        json={
            "email": "selfservice@ocms.example.com",
            "password": "SelfService@2026",
            "first_name": "Self",
            "last_name": "Service",
            "service_number": "N/NOM-002",
            "role_ids": [officer_role["id"]],
        },
    )
    assert created.status_code == 201, created.text

    async with seeded_factory() as session:
        officer = await session.scalar(
            select(Officer).where(Officer.service_number == "N/NOM-002")
        )
        assert officer is not None
        assert officer.user_id == UUID(created.json()["id"])

    await _login(
        client, "selfservice@ocms.example.com", "SelfService@2026"
    )
    register = await client.get("/api/v1/nominations")
    assert register.status_code == 200, register.text
    payload = register.json()
    assert payload["total"] == 1
    assert payload["summary"]["total"] == 1
    assert [
        item["officer"]["service_number"] for item in payload["items"]
    ] == ["N/NOM-002"]

    assert (
        await client.get(f"/api/v1/nominations/{first['id']}")
    ).status_code == 404
    own = await client.get(f"/api/v1/nominations/{second['id']}")
    assert own.status_code == 200, own.text
    assert (
        await client.get(
            "/api/v1/nominations/eligible-officers",
            params={"course_id": course["id"]},
        )
    ).status_code == 403


async def _cancel(
    client: AsyncClient,
    assignment_id: str,
    justification: str = (
        "Reassigned to an operational tasking before course delivery."
    ),
) -> Any:
    return await client.post(
        f"/api/v1/course-assignments/{assignment_id}/cancel",
        json={"justification": justification},
    )


async def test_pt9_09_assignment_cancellation_is_audited(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)
    attendance = await _assign(client, course, officers[0])

    cancelled = await _cancel(client, attendance["assignment_id"])
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"
    assert "Reassigned to an operational tasking" in cancelled.json()["remarks"]

    roster = await client.get(
        "/api/v1/course-assignments", params={"course_id": course["id"]}
    )
    assert roster.status_code == 200, roster.text
    assert roster.json()["summary"] == {
        "total": 1,
        "assigned": 0,
        "completed": 0,
        "cancelled": 1,
    }

    async with seeded_factory() as session:
        entry = await session.scalar(
            select(AuditLog).where(
                AuditLog.action_type == "assignment.cancelled"
            )
        )
    assert entry is not None
    assert entry.actor_name == "Test Administrator"
    assert "NOM-AC-901" in entry.target_entity
    assert "Adeyemi" in entry.target_entity
    assert "Reassigned to an operational tasking" in entry.description

    repeated = await _cancel(client, attendance["assignment_id"])
    assert repeated.status_code == 409, repeated.text
    assert "already cancelled" in repeated.json()["detail"]


async def test_pt9_10_capacity_conflict_names_recovery_and_recovers(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(
        client, seeded_factory, reference, slots=1
    )
    first = await _create_nomination(client, course["id"], officers[0]["id"])
    await _approve_path(client, first["id"])

    second = await _create_nomination(client, course["id"], officers[1]["id"])
    await _action_ok(client, second["id"], "review")
    await _action_ok(client, second["id"], "recommend")
    blocked = await _action(client, second["id"], "approve")
    assert blocked.status_code == 409, blocked.text
    assert "Cancel a roster entry" in blocked.json()["detail"]

    roster = await client.get(
        "/api/v1/course-assignments", params={"course_id": course["id"]}
    )
    assignment = roster.json()["items"][0]
    assert assignment["officer"]["service_number"] == "N/NOM-001"
    freed = await _cancel(client, assignment["id"])
    assert freed.status_code == 200, freed.text

    approved = await _action_ok(client, second["id"], "approve")
    assert approved["status"] == "approved"

    roster = await client.get(
        "/api/v1/course-assignments", params={"course_id": course["id"]}
    )
    statuses = {
        item["officer"]["service_number"]: item["status"]
        for item in roster.json()["items"]
    }
    assert statuses == {"N/NOM-001": "cancelled", "N/NOM-002": "assigned"}


async def test_pt9_11_assignment_cancellation_permissions_and_validation(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
    make_user: Any,
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)
    attendance = await _assign(client, course, officers[0])
    assignment_id = attendance["assignment_id"]

    short = await _cancel(client, assignment_id, justification="Too short")
    assert short.status_code == 422, short.text

    missing = await _cancel(client, str(uuid4()))
    assert missing.status_code == 404, missing.text

    await make_user(
        email="roster-readonly@ocms.example.com",
        password="ReadOnly@2026",
        role_code="read_only",
    )
    await _login(client, "roster-readonly@ocms.example.com", "ReadOnly@2026")
    forbidden = await _cancel(client, assignment_id)
    assert forbidden.status_code == 403, forbidden.text


async def test_pt9_12_assessment_run_pages_results_but_keeps_roster(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course = await _create_course(
        client, reference, code="PT9-PAGE-912", legacy_number=9912
    )
    for index in range(1, 4):
        await _create_officer(client, reference, f"N/PT9-{index:03d}")

    first = await client.post(
        f"/api/v1/courses/{course['id']}/eligibility/run",
        params={"page": 1, "page_size": 2},
    )
    assert first.status_code == 200, first.text
    payload = first.json()
    assert len(payload["items"]) == 2
    assert payload["total"] == 3
    assert payload["pages"] == 2
    assert payload["summary"]["total"] == 3

    second = await client.post(
        f"/api/v1/courses/{course['id']}/eligibility/run",
        params={"page": 2, "page_size": 2},
    )
    assert second.status_code == 200, second.text
    assert len(second.json()["items"]) == 1

    async with seeded_factory() as session:
        stored = await session.scalar(
            select(func.count()).select_from(CourseEligibilityEvaluation)
        )
    assert stored == 3


async def test_pt9_13_command_days_follow_business_timezone(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
    monkeypatch: Any,
) -> None:
    zone = business_timezone()
    assert str(zone) == "Africa/Lagos"
    assert local_today() == datetime.now(zone).date()
    utc_evening = datetime(2026, 1, 1, 23, 30, tzinfo=UTC)
    assert to_local(utc_evening).date() == date(2026, 1, 2)

    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)

    shifted = local_today() + timedelta(days=11)
    monkeypatch.setattr(
        "app.services.nominations.local_today", lambda: shifted
    )
    closed = await client.post(
        "/api/v1/nominations",
        json=_nomination_payload(course["id"], officers[0]["id"]),
    )
    assert closed.status_code == 422, closed.text
    assert "closed on" in closed.json()["detail"]


async def test_pt9_14_cancelled_assignment_rejects_attendance(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)
    attendance = await _assign(client, course, officers[0])
    cancelled = await _cancel(client, attendance["assignment_id"])
    assert cancelled.status_code == 200, cancelled.text

    rejected = await _patch_attendance(
        client, attendance["id"], attendance_status="present"
    )
    assert rejected.status_code == 409, rejected.text
    assert "cancelled course assignment" in rejected.json()["detail"]

    completion = await _patch_attendance(
        client, attendance["id"], completion_status="completed"
    )
    assert completion.status_code == 409, completion.text


async def test_pt9_15_completed_assignment_cannot_be_cancelled(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)
    attendance = await _assign(client, course, officers[0])
    await _complete(client, attendance["id"])
    graded = await client.put(
        f"/api/v1/course-grades/{attendance['assignment_id']}",
        json={"grade": "pass", "score": 70, "remarks": ""},
    )
    assert graded.status_code == 200, graded.text

    rejected = await _cancel(client, attendance["assignment_id"])
    assert rejected.status_code == 409, rejected.text
    assert "completed" in rejected.json()["detail"].lower()
