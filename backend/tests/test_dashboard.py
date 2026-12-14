"""Phase 1 dashboard alert tests (PT-1.18) and the Phase 7 30-day window.

Traceability:
PT-1.18 the dashboard summary counts courses starting in the next 30 days and
the distinct active officers assessed as eligible (or exception approved) for
them, excludes started or later courses, and returns zeroed counters on an
empty registry.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.courses import Course
from app.models.eligibility import OfficerCourseRecord
from app.models.personnel import Officer
from tests.conftest import TEST_ADMIN_EMAIL, TEST_ADMIN_PASSWORD


async def _login(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": TEST_ADMIN_EMAIL, "password": TEST_ADMIN_PASSWORD},
    )
    assert response.status_code == 200, response.text


def _lookup(entries: list[dict[str, Any]], key: str = "code") -> dict[str, dict[str, Any]]:
    return {entry[key]: entry for entry in entries}


async def _course_reference(client: AsyncClient) -> dict[str, Any]:
    response = await client.get("/api/v1/courses/reference")
    assert response.status_code == 200, response.text
    return response.json()


async def _create_course(
    client: AsyncClient, reference: dict[str, Any]
) -> dict[str, Any]:
    categories = _lookup(reference["categories"])
    ranks = _lookup(reference["ranks"])
    corps = _lookup(reference["corps"])
    officer_types = _lookup(reference["officer_types"])
    prerequisite = _lookup(reference["prerequisite_courses"])["RC-BCT-01"]
    response = await client.post(
        "/api/v1/courses",
        json={
            "code": "TEST-DASH-970",
            "legacy_number": 970,
            "title": "Dashboard alert course",
            "category_id": categories["SPECIALIST"]["id"],
            "organising_body": "Training and Doctrine Command (TRADOC)",
            "description": "Course used by the dashboard acceptance suite.",
            "nomination_open_date": "2027-01-05",
            "nomination_close_date": "2027-01-20",
            "start_date": "2027-02-01",
            "end_date": "2027-05-14",
            "slots": 30,
            "eligibility": {
                "eligible_rank_ids": [ranks["CAPT"]["id"]],
                "eligible_corps_ids": [corps["INF"]["id"]],
                "eligible_officer_type_ids": [officer_types["REG"]["id"]],
                "min_time_in_rank_months": 12,
                "min_years_of_service": 4,
                "additional_requirements": "",
                "prerequisites": [
                    {
                        "prerequisite_course_id": prerequisite["id"],
                        "requirement": prerequisite["title"],
                        "is_mandatory": True,
                        "notes": "",
                    }
                ],
            },
            "financial": {
                "fee_amount": "10000.00",
                "allowance_amount": "50000.00",
                "currency": "NGN",
                "funding_source": "Nigerian Army Training Vote",
                "budget_code": "TRADOC/DASH/2027",
                "remarks": "",
            },
            "materials": [],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _create_officer(
    client: AsyncClient, reference: dict[str, Any], service_number: str
) -> dict[str, Any]:
    ranks = _lookup(reference["ranks"])
    corps = _lookup(reference["corps"])
    officer_types = _lookup(reference["officer_types"])
    response = await client.post(
        "/api/v1/officers",
        json={
            "service_number": service_number,
            "intake_number": "NA/DSSC/45",
            "first_name": "Dashboard",
            "last_name": "Candidate",
            "rank_id": ranks["CAPT"]["id"],
            "corps_id": corps["INF"]["id"],
            "officer_type_id": officer_types["REG"]["id"],
            "date_commissioned": "2015-01-01",
            "date_of_last_promotion": "2020-01-01",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _complete_prerequisite(
    factory: async_sessionmaker[AsyncSession],
    service_number: str,
) -> None:
    async with factory() as session:
        officer = await session.scalar(
            select(Officer).where(Officer.service_number == service_number)
        )
        course = await session.scalar(
            select(Course).where(Course.code == "RC-BCT-01")
        )
        assert officer is not None and course is not None
        session.add(
            OfficerCourseRecord(
                officer_id=officer.id,
                course_id=course.id,
                status="completed",
                completion_date=date(2024, 6, 1),
            )
        )
        await session.commit()


async def test_pt1_18_dashboard_counts_upcoming_courses_and_eligible_officers(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _login(client)

    baseline = await client.get("/api/v1/dashboard/summary")
    assert baseline.status_code == 200, baseline.text
    empty = baseline.json()
    assert empty["as_of"] == date.today().isoformat()
    assert empty["total_officers"] == 0
    assert empty["active_courses"] >= 1
    assert empty["pending_nominations"] == 0
    assert empty["attendance_rate"] is None
    assert empty["nomination_queue_visible"] is True
    assert empty["eligible_officers"] == 0
    assert empty["eligible_assignments"] == 0
    assert all(
        alert["eligible_officers"] == 0 for alert in empty["upcoming"]
    )
    baseline_courses = empty["upcoming_courses"]

    course_reference = await _course_reference(client)
    personnel_reference = (
        await client.get("/api/v1/officers/reference")
    ).json()
    course = await _create_course(client, course_reference)
    first = await _create_officer(client, personnel_reference, "N/DASH-001")
    await _create_officer(client, personnel_reference, "N/DASH-002")
    await _complete_prerequisite(seeded_factory, "N/DASH-001")
    await _complete_prerequisite(seeded_factory, "N/DASH-002")

    today = date.today()
    start = today + timedelta(days=10)
    async with seeded_factory() as session:
        stored = await session.get(Course, uuid.UUID(course["id"]))
        assert stored is not None
        stored.nomination_open_date = today - timedelta(days=20)
        stored.nomination_close_date = today + timedelta(days=5)
        stored.start_date = start
        stored.end_date = start + timedelta(days=90)
        await session.commit()

    for status in ("published", "upcoming"):
        response = await client.patch(
            f"/api/v1/courses/{course['id']}/status", json={"status": status}
        )
        assert response.status_code == 200, response.text

    assessed = await client.post(
        f"/api/v1/courses/{course['id']}/eligibility/run"
    )
    assert assessed.status_code == 200, assessed.text
    assert {
        item["category"] for item in assessed.json()["items"]
    } == {"eligible"}
    nomination = await client.post(
        "/api/v1/nominations",
        json={
            "course_id": course["id"],
            "officer_id": first["id"],
            "justification": "Selected for the next command readiness cycle.",
            "submit": True,
        },
    )
    assert nomination.status_code == 201, nomination.text

    summary = await client.get("/api/v1/dashboard/summary")
    assert summary.status_code == 200, summary.text
    body = summary.json()
    assert body["as_of"] == date.today().isoformat()
    assert body["total_officers"] == 2
    assert body["pending_nominations"] == 1
    assert body["nomination_queue"][0]["service_number"] == "N/DASH-001"
    assert len(body["course_pipeline"]) <= 5
    assert body["window_days"] == 30
    assert body["window_end"] == (today + timedelta(days=30)).isoformat()
    assert body["upcoming_courses"] == baseline_courses + 1
    assert body["eligible_officers"] == 2
    assert body["eligible_assignments"] == 2
    alert = next(
        entry for entry in body["upcoming"] if entry["code"] == "TEST-DASH-970"
    )
    assert alert == {
        "course_id": course["id"],
        "code": "TEST-DASH-970",
        "title": "Dashboard alert course",
        "start_date": start.isoformat(),
        "status": "upcoming",
        "eligible_officers": 2,
    }

    archived = await client.delete(f"/api/v1/officers/{first['id']}")
    assert archived.status_code == 204, archived.text
    after_archive = (await client.get("/api/v1/dashboard/summary")).json()
    assert after_archive["total_officers"] == 2
    assert after_archive["eligible_officers"] == 1
    assert after_archive["eligible_assignments"] == 1

    async with seeded_factory() as session:
        stored = await session.get(Course, uuid.UUID(course["id"]))
        assert stored is not None
        stored.start_date = today + timedelta(days=31)
        stored.end_date = today + timedelta(days=120)
        await session.commit()

    beyond_window = (await client.get("/api/v1/dashboard/summary")).json()
    assert beyond_window["upcoming_courses"] == baseline_courses
    assert all(
        entry["code"] != "TEST-DASH-970" for entry in beyond_window["upcoming"]
    )

    async with seeded_factory() as session:
        stored = await session.get(Course, uuid.UUID(course["id"]))
        assert stored is not None
        stored.nomination_open_date = date(2025, 11, 1)
        stored.nomination_close_date = date(2025, 12, 1)
        stored.start_date = date(2026, 1, 1)
        await session.commit()

    started = (await client.get("/api/v1/dashboard/summary")).json()
    assert started["upcoming_courses"] == baseline_courses
    assert started["eligible_officers"] == 0
    assert started["eligible_assignments"] == 0
    assert all(
        entry["code"] != "TEST-DASH-970" for entry in started["upcoming"]
    )
