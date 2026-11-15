"""Phase 2 promotion workflow tests (PT-2.19 - PT-2.21).

Traceability:
PT-2.19 the dedicated promotion endpoint appends immutable rank and promotion
history, resets time in rank to zero, and records the promotion authority;
PT-2.20 a promotion rechecks course eligibility and flags newly available
courses; PT-2.21 promotion guardrails (seniority, dates, archived records) and
permissions.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.courses import Course
from app.models.eligibility import OfficerCourseRecord
from app.models.personnel import Officer
from tests.conftest import TEST_ADMIN_EMAIL, TEST_ADMIN_PASSWORD


async def _login(
    client: AsyncClient,
    email: str = TEST_ADMIN_EMAIL,
    password: str = TEST_ADMIN_PASSWORD,
) -> None:
    response = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    assert response.status_code == 200, response.text


def _lookup(
    entries: list[dict[str, Any]], key: str = "code"
) -> dict[str, dict[str, Any]]:
    return {entry[key]: entry for entry in entries}


async def _personnel_reference(client: AsyncClient) -> dict[str, Any]:
    response = await client.get("/api/v1/officers/reference")
    assert response.status_code == 200, response.text
    return response.json()


async def _course_reference(client: AsyncClient) -> dict[str, Any]:
    response = await client.get("/api/v1/courses/reference")
    assert response.status_code == 200, response.text
    return response.json()


async def _create_officer(
    client: AsyncClient,
    reference: dict[str, Any],
    service_number: str,
    *,
    rank: str = "CAPT",
    commissioned: str | None = "2015-01-01",
    promoted: str | None = "2020-01-01",
) -> dict[str, Any]:
    ranks = _lookup(reference["ranks"])
    corps = _lookup(reference["corps"])
    officer_types = _lookup(reference["officer_types"])
    response = await client.post(
        "/api/v1/officers",
        json={
            "service_number": service_number,
            "intake_number": "NA/DSSC/45",
            "first_name": "Promotion",
            "last_name": "Candidate",
            "rank_id": ranks[rank]["id"],
            "corps_id": corps["INF"]["id"],
            "officer_type_id": officer_types["REG"]["id"],
            "date_commissioned": commissioned,
            "date_of_last_promotion": promoted,
        },
    )
    assert response.status_code == 201, response.text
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
            "code": "TEST-PROMO-950",
            "legacy_number": 950,
            "title": "Promotion eligibility course",
            "category_id": categories["SPECIALIST"]["id"],
            "organising_body": "Training and Doctrine Command (TRADOC)",
            "description": "Course used by the promotion acceptance suite.",
            "nomination_open_date": "2027-01-05",
            "nomination_close_date": "2027-01-20",
            "start_date": "2027-02-01",
            "end_date": "2027-05-14",
            "slots": 30,
            "eligibility": {
                "eligible_rank_ids": [ranks["MAJ"]["id"]],
                "eligible_corps_ids": [corps["INF"]["id"]],
                "eligible_officer_type_ids": [officer_types["REG"]["id"]],
                "min_time_in_rank_months": 0,
                "min_years_of_service": 0,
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
                "budget_code": "TRADOC/PROMO/2027",
                "remarks": "",
            },
            "materials": [],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _add_record(
    factory: async_sessionmaker[AsyncSession],
    service_number: str,
    course_code: str,
) -> None:
    async with factory() as session:
        officer = await session.scalar(
            select(Officer).where(Officer.service_number == service_number)
        )
        course = await session.scalar(
            select(Course).where(Course.code == course_code)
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


async def _promote(
    client: AsyncClient,
    officer_id: str,
    rank_id: str,
    *,
    effective_date: str = "2026-01-10",
    **overrides: Any,
) -> Any:
    payload: dict[str, Any] = {
        "rank_id": rank_id,
        "effective_date": effective_date,
        "promotion_type": "substantive",
        "authority": "Army Council 12/2026",
        "remarks": "Annual promotion board.",
    }
    payload.update(overrides)
    return await client.post(f"/api/v1/officers/{officer_id}/promote", json=payload)


async def test_pt2_19_promotion_appends_history_and_resets_time_in_rank(
    client: AsyncClient,
) -> None:
    await _login(client)
    reference = await _personnel_reference(client)
    ranks = _lookup(reference["ranks"])
    officer = await _create_officer(client, reference, "N/PROMO-001")

    response = await _promote(client, officer["id"], ranks["MAJ"]["id"])
    assert response.status_code == 201, response.text
    result = response.json()

    assert result["previous_rank"]["code"] == "CAPT"
    assert result["previous_promotion_date"] == "2020-01-01"
    assert result["previous_time_in_rank_days"] == (
        date(2026, 1, 10) - date(2020, 1, 1)
    ).days
    assert result["time_in_rank_days"] == 0
    assert result["effective_date"] == "2026-01-10"

    promoted = result["officer"]
    assert promoted["rank"]["code"] == "MAJ"
    assert promoted["date_of_last_promotion"] == "2026-01-10"
    assert len(promoted["rank_history"]) == 2
    history_rank = {entry["rank"]["code"]: entry for entry in promoted["rank_history"]}
    assert history_rank["MAJ"]["effective_date"] == "2026-01-10"
    assert history_rank["MAJ"]["reference"] == "Army Council 12/2026"
    assert history_rank["CAPT"]["effective_date"] == "2015-01-01"

    assert len(promoted["promotion_history"]) == 1
    promotion = promoted["promotion_history"][0]
    assert promotion["from_rank"]["code"] == "CAPT"
    assert promotion["to_rank"]["code"] == "MAJ"
    assert promotion["promotion_type"] == "substantive"
    assert promotion["authority"] == "Army Council 12/2026"
    assert promotion["effective_date"] == "2026-01-10"

    detail = await client.get(f"/api/v1/officers/{officer['id']}")
    assert detail.status_code == 200, detail.text
    persisted = detail.json()
    assert persisted["rank"]["code"] == "MAJ"
    assert len(persisted["rank_history"]) == 2
    assert len(persisted["promotion_history"]) == 1

    listing = await client.get("/api/v1/officers", params={"q": "N/PROMO-001"})
    assert listing.json()["items"][0]["rank"]["code"] == "MAJ"


async def test_pt2_20_promotion_flags_newly_available_courses(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    personnel_reference = await _personnel_reference(client)
    course_reference = await _course_reference(client)
    ranks = _lookup(personnel_reference["ranks"])
    course = await _create_course(client, course_reference)
    officer = await _create_officer(client, personnel_reference, "N/PROMO-002")
    await _add_record(seeded_factory, "N/PROMO-002", "RC-BCT-01")

    baseline = await client.post(f"/api/v1/courses/{course['id']}/eligibility/run")
    assert baseline.status_code == 200, baseline.text
    baseline_item = baseline.json()["items"][0]
    assert baseline_item["category"] == "not_eligible"
    assert {check["code"]: check["status"] for check in baseline_item["checks"]}[
        "rank"
    ] == "fail"

    response = await _promote(
        client,
        officer["id"],
        ranks["MAJ"]["id"],
        effective_date=date.today().isoformat(),
    )
    assert response.status_code == 201, response.text
    result = response.json()
    assert result["courses_reassessed"] >= 1
    flagged = {entry["course_id"]: entry for entry in result["newly_eligible_courses"]}
    assert course["id"] in flagged
    assert flagged[course["id"]]["code"] == "TEST-PROMO-950"
    assert flagged[course["id"]]["category"] == "eligible"

    results = await client.get(
        f"/api/v1/courses/{course['id']}/eligibility/results"
    )
    assert results.status_code == 200, results.text
    item = results.json()["items"][0]
    assert item["officer"]["service_number"] == "N/PROMO-002"
    assert item["category"] == "eligible"
    assert item["evaluated_by"] == "Test Administrator"


async def test_pt2_21_promotion_guardrails_and_permissions(
    client: AsyncClient, make_user: Callable[..., object]
) -> None:
    await _login(client)
    reference = await _personnel_reference(client)
    ranks = _lookup(reference["ranks"])
    officer = await _create_officer(client, reference, "N/PROMO-003")

    same_rank = await _promote(client, officer["id"], ranks["CAPT"]["id"])
    assert same_rank.status_code == 409
    assert "senior" in same_rank.json()["detail"].lower()

    lower_rank = await _promote(client, officer["id"], ranks["LT"]["id"])
    assert lower_rank.status_code == 409

    future = await _promote(
        client,
        officer["id"],
        ranks["MAJ"]["id"],
        effective_date=(date.today() + timedelta(days=1)).isoformat(),
    )
    assert future.status_code == 422

    before_commissioning = await _promote(
        client, officer["id"], ranks["MAJ"]["id"], effective_date="2014-12-31"
    )
    assert before_commissioning.status_code == 422
    assert "current rank" in before_commissioning.json()["detail"].lower()

    unknown_rank = await _promote(
        client, officer["id"], str(uuid.uuid4())
    )
    assert unknown_rank.status_code == 422

    missing = await _promote(
        client, "00000000-0000-0000-0000-000000000000", ranks["MAJ"]["id"]
    )
    assert missing.status_code == 404

    archived = await _create_officer(client, reference, "N/PROMO-004")
    archived_response = await client.delete(f"/api/v1/officers/{archived['id']}")
    assert archived_response.status_code == 204
    archived_promotion = await _promote(
        client, archived["id"], ranks["MAJ"]["id"]
    )
    assert archived_promotion.status_code == 409
    assert "archived" in archived_promotion.json()["detail"].lower()

    detail = await client.get(f"/api/v1/officers/{officer['id']}")
    assert detail.json()["rank"]["code"] == "CAPT"
    assert len(detail.json()["promotion_history"]) == 0

    await make_user(
        email="readonly-promotion@example.com",
        password="ReadOnly@2026",
        role_code="read_only",
    )
    await _login(client, "readonly-promotion@example.com", "ReadOnly@2026")
    forbidden = await _promote(client, officer["id"], ranks["MAJ"]["id"])
    assert forbidden.status_code == 403
