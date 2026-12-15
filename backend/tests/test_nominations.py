"""Phase 5 nomination workflow and assignment tests (PT-5 series).

Traceability:
PT-5.01 eligible-list submission and draft/submitted audit, PT-5.02 duplicate
prevention and re-nomination after withdrawal, PT-5.03 full approval path with
automatic assignment, PT-5.04 illegal transitions, PT-5.05 rejection audit,
PT-5.06 return for correction and resubmission, PT-5.07 withdrawal,
PT-5.08 separation-of-duties permissions, PT-5.09 course capacity,
PT-5.10 register filtering/summary, PT-5.11 assignment roster, PT-5.12
eligibility gating and input validation, PT-5.13 manual override injection,
PT-5.14 manual override removal and roster reinstatement, PT-5.15 override
guards and permissions.
"""

from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.clock import local_today
from app.models.courses import Course
from app.models.eligibility import OfficerCourseRecord
from app.models.personnel import Officer
from app.models.workflow import CourseAssignment, CourseNomination
from tests.conftest import TEST_ADMIN_EMAIL, TEST_ADMIN_PASSWORD

JUSTIFICATION = "Selected for command readiness and sustained performance."
REVIEW_COMMENT = "Service record and eligibility snapshot verified at intake."
RECOMMEND_COMMENT = "Suitable for the course; forwarded for final approval."
APPROVAL_COMMENT = "Approved against the training plan and available capacity."
REJECT_COMMENT = "Not required for this training cycle; nominate in the next window."
RETURN_COMMENT = "Attach the updated recommendation letter before resubmission."
OVERRIDE_INJECT_REASON = (
    "Command directed placement for the operational readiness cycle."
)
OVERRIDE_REMOVE_REASON = (
    "Officer reassigned to a priority command task before course delivery."
)

OFFICERS = (
    ("N/NOM-001", "Adeyemi"),
    ("N/NOM-002", "Balogun"),
    ("N/NOM-003", "Chukwu"),
    ("N/NOM-004", "Danjuma"),
)


async def _login(
    client: AsyncClient,
    email: str = TEST_ADMIN_EMAIL,
    password: str = TEST_ADMIN_PASSWORD,
) -> None:
    response = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    assert response.status_code == 200, response.text


async def _reference(client: AsyncClient) -> dict[str, Any]:
    response = await client.get("/api/v1/courses/reference")
    assert response.status_code == 200, response.text
    return response.json()


def _lookup(
    entries: list[dict[str, Any]], key: str = "code"
) -> dict[str, dict[str, Any]]:
    return {entry[key]: entry for entry in entries}


async def _create_course(
    client: AsyncClient,
    reference: dict[str, Any],
    *,
    code: str = "NOM-AC-900",
    legacy_number: int = 8900,
    slots: int = 10,
) -> dict[str, Any]:
    categories = _lookup(reference["categories"])
    ranks = _lookup(reference["ranks"])
    corps = _lookup(reference["corps"])
    officer_types = _lookup(reference["officer_types"])
    prerequisites = _lookup(reference["prerequisite_courses"])
    prerequisite = prerequisites["RC-BCT-01"]
    today = local_today()
    payload = {
        "code": code,
        "legacy_number": legacy_number,
        "title": f"Nomination acceptance course {code}",
        "category_id": categories["SPECIALIST"]["id"],
        "organising_body": "Training and Doctrine Command (TRADOC)",
        "description": "A course created by the Phase 5 acceptance suite.",
        "nomination_open_date": (today - timedelta(days=10)).isoformat(),
        "nomination_close_date": (today + timedelta(days=10)).isoformat(),
        "start_date": (today + timedelta(days=20)).isoformat(),
        "end_date": (today + timedelta(days=110)).isoformat(),
        "slots": slots,
        "eligibility": {
            "eligible_rank_ids": [ranks["CAPT"]["id"]],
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
            "budget_code": "TRADOC/NOM/2027",
            "remarks": "",
        },
        "materials": [],
    }
    response = await client.post("/api/v1/courses", json=payload)
    assert response.status_code == 201, response.text
    course = response.json()
    published = await client.post(f"/api/v1/courses/{course['id']}/publish")
    assert published.status_code == 200, published.text
    return published.json()


async def _create_officer(
    client: AsyncClient,
    reference: dict[str, Any],
    service_number: str,
    last_name: str,
) -> dict[str, Any]:
    ranks = _lookup(reference["ranks"])
    corps = _lookup(reference["corps"])
    officer_types = _lookup(reference["officer_types"])
    payload = {
        "service_number": service_number,
        "intake_number": "NA/DSSC/45",
        "first_name": "Nominee",
        "last_name": last_name,
        "rank_id": ranks["CAPT"]["id"],
        "corps_id": corps["INF"]["id"],
        "officer_type_id": officer_types["REG"]["id"],
        "date_commissioned": "2015-01-01",
        "date_of_last_promotion": "2020-01-01",
    }
    response = await client.post("/api/v1/officers", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def _add_record(
    factory: async_sessionmaker[AsyncSession],
    service_number: str,
    course_code: str = "RC-BCT-01",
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
                remarks="",
            )
        )
        await session.commit()


async def _run(client: AsyncClient, course_id: str) -> dict[str, Any]:
    response = await client.post(f"/api/v1/courses/{course_id}/eligibility/run")
    assert response.status_code == 200, response.text
    return response.json()


async def _prepare(
    client: AsyncClient,
    factory: async_sessionmaker[AsyncSession],
    reference: dict[str, Any],
    *,
    code: str = "NOM-AC-901",
    slots: int = 10,
    recorded: int = 3,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    course = await _create_course(client, reference, code=code, slots=slots)
    officers: list[dict[str, Any]] = []
    for index, (service_number, last_name) in enumerate(OFFICERS):
        officers.append(
            await _create_officer(client, reference, service_number, last_name)
        )
        if index < recorded:
            await _add_record(factory, service_number)
    await _run(client, course["id"])
    return course, officers


def _nomination_payload(
    course_id: str,
    officer_id: str,
    *,
    submit: bool = True,
    justification: str = JUSTIFICATION,
) -> dict[str, Any]:
    return {
        "course_id": course_id,
        "officer_id": officer_id,
        "justification": justification,
        "submit": submit,
    }


async def _create_nomination(
    client: AsyncClient,
    course_id: str,
    officer_id: str,
    *,
    submit: bool = True,
    justification: str = JUSTIFICATION,
) -> dict[str, Any]:
    response = await client.post(
        "/api/v1/nominations",
        json=_nomination_payload(
            course_id,
            officer_id,
            submit=submit,
            justification=justification,
        ),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _action(
    client: AsyncClient,
    nomination_id: str,
    action: str,
    comment: str = "",
) -> Any:
    return await client.post(
        f"/api/v1/nominations/{nomination_id}/{action}",
        json={"comment": comment},
    )


async def _action_ok(
    client: AsyncClient,
    nomination_id: str,
    action: str,
    comment: str = "",
) -> dict[str, Any]:
    response = await _action(client, nomination_id, action, comment)
    assert response.status_code == 200, response.text
    return response.json()


async def _approve_path(client: AsyncClient, nomination_id: str) -> dict[str, Any]:
    await _action_ok(client, nomination_id, "review", REVIEW_COMMENT)
    await _action_ok(client, nomination_id, "recommend", RECOMMEND_COMMENT)
    return await _action_ok(client, nomination_id, "approve", APPROVAL_COMMENT)


def _actions(detail: dict[str, Any]) -> list[str]:
    return [entry["action"] for entry in detail["history"]]


async def test_nomination_picker_refreshes_missing_eligibility_assessments(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course = await _create_course(
        client, reference, code="NOM-AUTO-902", legacy_number=8902
    )
    officer = await _create_officer(
        client, reference, "N/NOM-AUTO-001", "Eze"
    )
    await _add_record(seeded_factory, "N/NOM-AUTO-001")

    before_refresh = await client.get(
        "/api/v1/nominations/eligible-officers",
        params={"course_id": course["id"]},
    )
    assert before_refresh.status_code == 200, before_refresh.text
    assert before_refresh.json()["total"] == 0
    assert before_refresh.json()["nomination_open"] is True

    refreshed = await client.post(
        "/api/v1/nominations/eligible-officers/refresh",
        params={"course_id": course["id"]},
    )
    assert refreshed.status_code == 200, refreshed.text
    assert refreshed.json()["summary"]["eligible"] == 1
    assert refreshed.json()["items"][0]["officer"]["id"] == officer["id"]

    eligible = await client.get(
        "/api/v1/nominations/eligible-officers",
        params={"course_id": course["id"]},
    )
    assert eligible.status_code == 200, eligible.text
    assert eligible.json()["nomination_open"] is True
    assert [item["officer"]["id"] for item in eligible.json()["items"]] == [
        officer["id"]
    ]

    async with seeded_factory() as session:
        stored_course = await session.scalar(
            select(Course).where(Course.code == course["code"])
        )
        assert stored_course is not None
        stored_course.nomination_close_date = local_today() - timedelta(days=1)
        await session.commit()

    closed_window = await client.get(
        "/api/v1/nominations/eligible-officers",
        params={"course_id": course["id"]},
    )
    assert closed_window.status_code == 200, closed_window.text
    assert closed_window.json()["nomination_open"] is False


async def test_pt5_01_eligible_list_submission_and_audit(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)

    eligible = await client.get(
        "/api/v1/nominations/eligible-officers",
        params={"course_id": course["id"]},
    )
    assert eligible.status_code == 200, eligible.text
    eligible_payload = eligible.json()
    assert [
        item["officer"]["service_number"] for item in eligible_payload["items"]
    ] == ["N/NOM-001", "N/NOM-002", "N/NOM-003"]
    assert {item["category"] for item in eligible_payload["items"]} == {
        "eligible"
    }

    draft = await _create_nomination(
        client, course["id"], officers[0]["id"], submit=False
    )
    assert draft["status"] == "draft"
    assert draft["submitted_at"] is None
    assert draft["available_actions"] == ["submitted", "withdrawn"]
    assert _actions(draft) == ["created"]
    assert draft["history"][0]["from_status"] is None
    assert draft["history"][0]["actor"] == "Test Administrator"
    assert draft["eligibility_category"] == "eligible"

    submitted = await _action_ok(client, draft["id"], "submit")
    assert submitted["status"] == "submitted"
    assert submitted["submitted_at"] is not None
    assert submitted["nominated_by"] == "Test Administrator"
    assert _actions(submitted) == ["created", "submitted"]

    remaining = await client.get(
        "/api/v1/nominations/eligible-officers",
        params={"course_id": course["id"]},
    )
    assert [
        item["officer"]["service_number"]
        for item in remaining.json()["items"]
    ] == ["N/NOM-002", "N/NOM-003"]


async def test_pt5_02_duplicate_prevention_and_renomination(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)

    first = await _create_nomination(client, course["id"], officers[0]["id"])
    duplicate = await client.post(
        "/api/v1/nominations",
        json=_nomination_payload(course["id"], officers[0]["id"]),
    )
    assert duplicate.status_code == 409
    assert "active nomination" in duplicate.json()["detail"]

    withdrawn = await _action_ok(client, first["id"], "withdraw")
    assert withdrawn["status"] == "withdrawn"
    assert withdrawn["withdrawn_at"] is not None

    replacement = await _create_nomination(
        client, course["id"], officers[0]["id"]
    )
    assert replacement["status"] == "submitted"
    assert replacement["id"] != first["id"]


async def test_pt5_03_approval_creates_assignment_with_audit(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)

    nomination = await _create_nomination(
        client, course["id"], officers[0]["id"]
    )
    reviewed = await _action_ok(
        client, nomination["id"], "review", REVIEW_COMMENT
    )
    assert reviewed["status"] == "under_review"
    assert reviewed["review_started_at"] is not None

    await _action_ok(client, nomination["id"], "recommend", RECOMMEND_COMMENT)
    approved = await _action_ok(
        client, nomination["id"], "approve", APPROVAL_COMMENT
    )
    assert approved["status"] == "approved"
    assert approved["approved_by"] == "Test Administrator"
    assert approved["decided_at"] is not None
    assert approved["decision_comment"] == APPROVAL_COMMENT
    assert approved["assignment_id"] is not None
    assert _actions(approved) == [
        "created",
        "submitted",
        "review_started",
        "recommended",
        "approved",
    ]
    final_entry = approved["history"][-1]
    assert final_entry["actor"] == "Test Administrator"
    assert "Super Administrator" in final_entry["actor_role"]
    assert final_entry["comment"] == APPROVAL_COMMENT
    assert final_entry["created_at"] is not None

    roster = await client.get(
        "/api/v1/course-assignments", params={"course_id": course["id"]}
    )
    assert roster.status_code == 200, roster.text
    payload = roster.json()
    assert payload["summary"] == {
        "total": 1,
        "assigned": 1,
        "completed": 0,
        "cancelled": 0,
    }
    assert payload["items"][0]["officer"]["service_number"] == "N/NOM-001"
    assert payload["items"][0]["nomination_id"] == nomination["id"]
    assert payload["items"][0]["assigned_by"] == "Test Administrator"

    overview = await client.get("/api/v1/course-assignments/courses")
    assert overview.status_code == 200, overview.text
    assert overview.json()[0]["summary"]["assigned"] == 1


async def test_pt5_04_illegal_transitions_are_rejected(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)

    draft = await _create_nomination(
        client, course["id"], officers[0]["id"], submit=False
    )
    early_review = await _action(client, draft["id"], "review", REVIEW_COMMENT)
    assert early_review.status_code == 409

    submitted = await _create_nomination(
        client, course["id"], officers[1]["id"]
    )
    direct_approval = await _action(
        client, submitted["id"], "approve", APPROVAL_COMMENT
    )
    assert direct_approval.status_code == 409
    early_recommend = await _action(
        client, submitted["id"], "recommend", RECOMMEND_COMMENT
    )
    assert early_recommend.status_code == 409

    approved = await _approve_path(client, submitted["id"])
    reopen = await _action(client, approved["id"], "reject", REJECT_COMMENT)
    assert reopen.status_code == 409


async def test_pt5_05_rejection_requires_comment_and_is_terminal(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)

    nomination = await _create_nomination(
        client, course["id"], officers[0]["id"]
    )
    await _action_ok(client, nomination["id"], "review", REVIEW_COMMENT)

    missing = await _action(client, nomination["id"], "reject", "")
    assert missing.status_code == 422
    short = await _action(client, nomination["id"], "reject", "No")
    assert short.status_code == 422

    rejected = await _action_ok(
        client, nomination["id"], "reject", REJECT_COMMENT
    )
    assert rejected["status"] == "rejected"
    assert rejected["decided_at"] is not None
    assert rejected["decision_comment"] == REJECT_COMMENT
    assert rejected["approved_by"] is None
    assert rejected["assignment_id"] is None
    assert _actions(rejected)[-1] == "rejected"

    roster = await client.get(
        "/api/v1/course-assignments", params={"course_id": course["id"]}
    )
    assert roster.json()["total"] == 0

    after = await _action(client, nomination["id"], "approve", APPROVAL_COMMENT)
    assert after.status_code == 409


async def test_pt5_06_return_for_correction_then_resubmit(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)

    nomination = await _create_nomination(
        client, course["id"], officers[0]["id"]
    )
    await _action_ok(client, nomination["id"], "review", REVIEW_COMMENT)

    short = await _action(client, nomination["id"], "return", "Fix")
    assert short.status_code == 422

    returned = await _action_ok(
        client, nomination["id"], "return", RETURN_COMMENT
    )
    assert returned["status"] == "returned_for_correction"
    assert returned["decision_comment"] == RETURN_COMMENT
    assert "submitted" in returned["available_actions"]
    assert "withdrawn" in returned["available_actions"]

    resubmitted = await _action_ok(client, nomination["id"], "submit")
    assert resubmitted["status"] == "submitted"
    assert _actions(resubmitted) == [
        "created",
        "submitted",
        "review_started",
        "returned",
        "submitted",
    ]
    assert resubmitted["history"][-2]["comment"] == RETURN_COMMENT


async def test_pt5_07_withdrawal_rules(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)

    draft = await _create_nomination(
        client, course["id"], officers[0]["id"], submit=False
    )
    withdrawn_draft = await _action_ok(client, draft["id"], "withdraw")
    assert withdrawn_draft["status"] == "withdrawn"
    assert withdrawn_draft["available_actions"] == []
    review_after = await _action(
        client, draft["id"], "review", REVIEW_COMMENT
    )
    assert review_after.status_code == 409

    submitted = await _create_nomination(
        client, course["id"], officers[1]["id"]
    )
    withdrawn_submitted = await _action_ok(
        client, submitted["id"], "withdraw", "Reassigned to another serial."
    )
    assert withdrawn_submitted["status"] == "withdrawn"
    assert withdrawn_submitted["submitted_at"] is not None
    assert withdrawn_submitted["withdrawn_at"] is not None
    assert withdrawn_submitted["decision_comment"] == (
        "Reassigned to another serial."
    )

    replacement = await _create_nomination(
        client, course["id"], officers[1]["id"]
    )
    assert replacement["status"] == "submitted"


async def test_pt5_08_separation_of_duties_and_authentication(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
    make_user: Callable[..., object],
) -> None:
    anonymous = await client.get("/api/v1/nominations")
    assert anonymous.status_code == 401

    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)

    await make_user(
        email="nominator@ocms.example.com",
        password="Nominator@2026",
        role_code="personnel_admin",
    )
    await make_user(
        email="reviewer@ocms.example.com",
        password="Reviewer@2026",
        role_code="course_admin",
    )
    await make_user(
        email="approver@ocms.example.com",
        password="Approver@2026",
        role_code="approving_authority",
    )

    await _login(client, "nominator@ocms.example.com", "Nominator@2026")
    refreshed = await client.post(
        "/api/v1/nominations/eligible-officers/refresh",
        params={"course_id": course["id"]},
    )
    assert refreshed.status_code == 200, refreshed.text
    nomination = await _create_nomination(
        client, course["id"], officers[0]["id"]
    )
    assert nomination["status"] == "submitted"
    second_nomination = await _create_nomination(
        client, course["id"], officers[1]["id"]
    )
    assert second_nomination["status"] == "submitted"
    forbidden_approval = await _action(
        client, nomination["id"], "approve", APPROVAL_COMMENT
    )
    assert forbidden_approval.status_code == 403

    await _login(client, "reviewer@ocms.example.com", "Reviewer@2026")
    await _action_ok(client, nomination["id"], "review", REVIEW_COMMENT)
    await _action_ok(client, nomination["id"], "recommend", RECOMMEND_COMMENT)
    forbidden_approval = await _action(
        client, nomination["id"], "approve", APPROVAL_COMMENT
    )
    assert forbidden_approval.status_code == 403
    await make_user(
        email="officer.viewer@ocms.example.com",
        password="Officer@2026",
        role_code="officer",
    )
    await _login(client, "officer.viewer@ocms.example.com", "Officer@2026")
    dashboard = await client.get("/api/v1/dashboard/summary")
    assert dashboard.status_code == 200, dashboard.text
    assert dashboard.json()["pending_nominations"] == 2
    assert dashboard.json()["nomination_queue_visible"] is False
    assert dashboard.json()["nomination_queue"] == []

    await _login(client, "reviewer@ocms.example.com", "Reviewer@2026")
    course_admin_nomination = await client.post(
        "/api/v1/nominations",
        json=_nomination_payload(course["id"], officers[2]["id"]),
    )
    assert course_admin_nomination.status_code == 201, course_admin_nomination.text
    assert course_admin_nomination.json()["status"] == "submitted"

    await _login(client, "approver@ocms.example.com", "Approver@2026")
    approved = await _action_ok(
        client, nomination["id"], "approve", APPROVAL_COMMENT
    )
    assert approved["status"] == "approved"
    assert approved["approved_by"] == "Test Officer"
    cannot_create = await client.post(
        "/api/v1/nominations",
        json=_nomination_payload(course["id"], officers[1]["id"]),
    )
    assert cannot_create.status_code == 403


async def test_pt5_09_capacity_limit_blocks_assignment(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(
        client, seeded_factory, reference, slots=1
    )

    first = await _create_nomination(
        client, course["id"], officers[0]["id"]
    )
    await _approve_path(client, first["id"])

    second = await _create_nomination(
        client, course["id"], officers[1]["id"]
    )
    await _action_ok(client, second["id"], "review", REVIEW_COMMENT)
    await _action_ok(client, second["id"], "recommend", RECOMMEND_COMMENT)
    over_capacity = await _action(
        client, second["id"], "approve", APPROVAL_COMMENT
    )
    assert over_capacity.status_code == 409
    assert "capacity" in over_capacity.json()["detail"].lower()

    detail = await client.get(f"/api/v1/nominations/{second['id']}")
    assert detail.json()["status"] == "recommended"

    async with seeded_factory() as session:
        assignments = await session.scalar(
            select(func.count()).select_from(CourseAssignment)
        )
    assert assignments == 1


async def test_pt5_10_register_filters_summary_and_pagination(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(
        client, seeded_factory, reference, recorded=4
    )

    await _create_nomination(
        client, course["id"], officers[0]["id"], submit=False
    )
    await _create_nomination(client, course["id"], officers[1]["id"])

    approved = await _create_nomination(
        client, course["id"], officers[2]["id"]
    )
    await _approve_path(client, approved["id"])

    rejected = await _create_nomination(
        client, course["id"], officers[3]["id"]
    )
    await _action_ok(client, rejected["id"], "review", REVIEW_COMMENT)
    await _action_ok(client, rejected["id"], "reject", REJECT_COMMENT)

    register = await client.get("/api/v1/nominations")
    assert register.status_code == 200, register.text
    payload = register.json()
    assert payload["summary"]["total"] == 4
    assert payload["summary"]["draft"] == 1
    assert payload["summary"]["submitted"] == 1
    assert payload["summary"]["approved"] == 1
    assert payload["summary"]["rejected"] == 1
    assert payload["total"] == 4

    drafts = await client.get(
        "/api/v1/nominations", params={"status": "draft"}
    )
    assert drafts.json()["total"] == 1
    assert drafts.json()["items"][0]["officer"]["service_number"] == "N/NOM-001"
    assert drafts.json()["summary"]["total"] == 4

    search = await client.get(
        "/api/v1/nominations", params={"q": "Balogun"}
    )
    assert search.json()["total"] == 1
    assert search.json()["items"][0]["status"] == "submitted"

    first_page = await client.get(
        "/api/v1/nominations", params={"page_size": 2, "page": 1}
    )
    assert first_page.json()["pages"] == 2
    assert len(first_page.json()["items"]) == 2

    wrong_course = await client.get(
        "/api/v1/nominations",
        params={"course_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert wrong_course.json()["summary"]["total"] == 0
    assert wrong_course.json()["total"] == 0


async def test_pt5_11_assignment_roster_filters(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)

    for officer in officers[:2]:
        nomination = await _create_nomination(
            client, course["id"], officer["id"]
        )
        await _approve_path(client, nomination["id"])

    roster = await client.get(
        "/api/v1/course-assignments", params={"course_id": course["id"]}
    )
    assert roster.status_code == 200, roster.text
    payload = roster.json()
    assert payload["course"]["code"] == course["code"]
    assert payload["total"] == 2
    assert [item["officer"]["service_number"] for item in payload["items"]] == [
        "N/NOM-001",
        "N/NOM-002",
    ]
    assert {item["status"] for item in payload["items"]} == {"assigned"}

    filtered = await client.get(
        "/api/v1/course-assignments",
        params={"course_id": course["id"], "q": "Balogun"},
    )
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["officer"]["full_name"].endswith("Balogun")

    by_status = await client.get(
        "/api/v1/course-assignments",
        params={"course_id": course["id"], "status": "completed"},
    )
    assert by_status.json()["total"] == 0
    assert by_status.json()["summary"]["assigned"] == 2

    overview = await client.get("/api/v1/course-assignments/courses")
    assert overview.json()[0]["course"]["code"] == course["code"]
    assert overview.json()[0]["summary"]["total"] == 2


async def test_pt5_12_eligibility_gating_and_validation(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(
        client, seeded_factory, reference, recorded=2
    )

    ineligible = await client.post(
        "/api/v1/nominations",
        json=_nomination_payload(course["id"], officers[2]["id"]),
    )
    assert ineligible.status_code == 409
    assert "eligible or exception approved" in ineligible.json()["detail"]

    late_officer = await _create_officer(
        client, reference, "N/NOM-099", "Latecomer"
    )
    not_assessed = await client.post(
        "/api/v1/nominations",
        json=_nomination_payload(course["id"], late_officer["id"]),
    )
    assert not_assessed.status_code == 409
    assert "Run the course eligibility assessment" in not_assessed.json()["detail"]

    short_reason = await client.post(
        "/api/v1/nominations",
        json=_nomination_payload(
            course["id"], officers[0]["id"], justification="Too short"
        ),
    )
    assert short_reason.status_code == 422

    draft_course = await _create_course(
        client, reference, code="NOM-AC-950", legacy_number=8950
    )
    draft_course["status"] = "draft"
    async with seeded_factory() as session:
        stored = await session.scalar(
            select(Course).where(Course.code == "NOM-AC-950")
        )
        assert stored is not None
        stored.status = "draft"
        await session.commit()

    closed = await client.post(
        "/api/v1/nominations",
        json=_nomination_payload(draft_course["id"], officers[0]["id"]),
    )
    assert closed.status_code == 422
    assert "Nominations are only accepted" in closed.json()["detail"]

    async with seeded_factory() as session:
        total = await session.scalar(
            select(func.count()).select_from(CourseNomination)
        )
    assert total == 0


async def test_pt5_13_override_injection_bypasses_eligibility(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(
        client, seeded_factory, reference, recorded=1
    )
    ineligible = officers[3]

    blocked = await client.post(
        "/api/v1/nominations",
        json=_nomination_payload(course["id"], ineligible["id"]),
    )
    assert blocked.status_code == 409
    assert "eligible or exception approved" in blocked.json()["detail"]

    too_short = await client.post(
        "/api/v1/nominations/overrides/inject",
        json={
            "course_id": course["id"],
            "officer_id": ineligible["id"],
            "justification": "Too short",
        },
    )
    assert too_short.status_code == 422

    injected = await client.post(
        "/api/v1/nominations/overrides/inject",
        json={
            "course_id": course["id"],
            "officer_id": ineligible["id"],
            "justification": OVERRIDE_INJECT_REASON,
        },
    )
    assert injected.status_code == 201, injected.text
    detail = injected.json()
    assert detail["status"] == "submitted"
    assert detail["submitted_at"] is not None
    assert detail["eligibility_category"] == "exception_approved"
    assert "Manual command override" in detail["eligibility_reason"]
    assert detail["nominated_by"] == "Test Administrator"
    assert detail["assignment_id"] is None
    assert _actions(detail) == ["override_injected"]
    entry = detail["history"][0]
    assert entry["from_status"] is None
    assert entry["to_status"] == "submitted"
    assert entry["comment"] == OVERRIDE_INJECT_REASON
    assert entry["actor"] == "Test Administrator"
    assert "Super Administrator" in entry["actor_role"]

    duplicate = await client.post(
        "/api/v1/nominations/overrides/inject",
        json={
            "course_id": course["id"],
            "officer_id": ineligible["id"],
            "justification": OVERRIDE_INJECT_REASON,
        },
    )
    assert duplicate.status_code == 409
    assert "active nomination" in duplicate.json()["detail"]

    roster = await client.get(
        "/api/v1/course-assignments", params={"course_id": course["id"]}
    )
    assert roster.json()["total"] == 0

    direct = await client.post(
        "/api/v1/nominations/overrides/inject",
        json={
            "course_id": course["id"],
            "officer_id": officers[2]["id"],
            "justification": OVERRIDE_INJECT_REASON,
            "approve": True,
        },
    )
    assert direct.status_code == 201, direct.text
    direct_detail = direct.json()
    assert direct_detail["status"] == "approved"
    assert direct_detail["decided_at"] is not None
    assert direct_detail["approved_by"] == "Test Administrator"
    assert direct_detail["decision_comment"] == OVERRIDE_INJECT_REASON
    assert direct_detail["assignment_id"] is not None
    assert _actions(direct_detail) == ["override_injected"]
    assert direct_detail["history"][0]["to_status"] == "approved"

    roster = await client.get(
        "/api/v1/course-assignments", params={"course_id": course["id"]}
    )
    payload = roster.json()
    assert payload["summary"] == {
        "total": 1,
        "assigned": 1,
        "completed": 0,
        "cancelled": 0,
    }
    assert payload["items"][0]["officer"]["service_number"] == "N/NOM-003"
    assert payload["items"][0]["assigned_by"] == "Test Administrator"


async def test_pt5_14_override_removal_before_course_start(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(
        client, seeded_factory, reference, recorded=1
    )
    nomination = await _create_nomination(
        client, course["id"], officers[0]["id"]
    )
    approved = await _approve_path(client, nomination["id"])
    assert approved["assignment_id"] is not None

    too_short = await client.post(
        "/api/v1/nominations/overrides/remove",
        json={
            "course_id": course["id"],
            "officer_id": officers[0]["id"],
            "justification": "Short",
        },
    )
    assert too_short.status_code == 422

    removed = await client.post(
        "/api/v1/nominations/overrides/remove",
        json={
            "course_id": course["id"],
            "officer_id": officers[0]["id"],
            "justification": OVERRIDE_REMOVE_REASON,
        },
    )
    assert removed.status_code == 200, removed.text
    detail = removed.json()
    assert detail["status"] == "withdrawn"
    assert detail["withdrawn_at"] is not None
    assert detail["decision_comment"] == OVERRIDE_REMOVE_REASON
    assert detail["available_actions"] == []
    assert _actions(detail)[-1] == "override_removed"
    entry = detail["history"][-1]
    assert entry["from_status"] == "approved"
    assert entry["to_status"] == "withdrawn"
    assert entry["comment"] == OVERRIDE_REMOVE_REASON
    assert entry["actor"] == "Test Administrator"

    roster = await client.get(
        "/api/v1/course-assignments", params={"course_id": course["id"]}
    )
    payload = roster.json()
    assert payload["summary"] == {
        "total": 1,
        "assigned": 0,
        "completed": 0,
        "cancelled": 1,
    }
    assert payload["items"][0]["status"] == "cancelled"
    assert "manual command override" in payload["items"][0]["remarks"].lower()

    missing = await client.post(
        "/api/v1/nominations/overrides/remove",
        json={
            "course_id": course["id"],
            "officer_id": officers[0]["id"],
            "justification": OVERRIDE_REMOVE_REASON,
        },
    )
    assert missing.status_code == 404

    reinjected = await client.post(
        "/api/v1/nominations/overrides/inject",
        json={
            "course_id": course["id"],
            "officer_id": officers[0]["id"],
            "justification": OVERRIDE_INJECT_REASON,
            "approve": True,
        },
    )
    assert reinjected.status_code == 201, reinjected.text
    assert reinjected.json()["status"] == "approved"
    assert reinjected.json()["assignment_id"] == approved["assignment_id"]

    roster = await client.get(
        "/api/v1/course-assignments", params={"course_id": course["id"]}
    )
    payload = roster.json()
    assert payload["summary"] == {
        "total": 1,
        "assigned": 1,
        "completed": 0,
        "cancelled": 0,
    }
    assert payload["items"][0]["status"] == "assigned"
    assert "override" in payload["items"][0]["remarks"].lower()


async def test_pt5_15_override_guards_and_permissions(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
    make_user: Callable[..., object],
) -> None:
    anonymous = await client.post(
        "/api/v1/nominations/overrides/inject",
        json={
            "course_id": "00000000-0000-0000-0000-000000000000",
            "officer_id": "00000000-0000-0000-0000-000000000000",
            "justification": OVERRIDE_INJECT_REASON,
        },
    )
    assert anonymous.status_code == 401

    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(
        client, seeded_factory, reference, recorded=1
    )
    async with seeded_factory() as session:
        stored = await session.scalar(
            select(Course).where(Course.code == course["code"])
        )
        assert stored is not None
        stored.nomination_open_date = date(2025, 10, 1)
        stored.nomination_close_date = date(2025, 11, 1)
        stored.start_date = date(2026, 1, 1)
        await session.commit()

    started_inject = await client.post(
        "/api/v1/nominations/overrides/inject",
        json={
            "course_id": course["id"],
            "officer_id": officers[1]["id"],
            "justification": OVERRIDE_INJECT_REASON,
        },
    )
    assert started_inject.status_code == 422
    assert "already started" in started_inject.json()["detail"]

    started_remove = await client.post(
        "/api/v1/nominations/overrides/remove",
        json={
            "course_id": course["id"],
            "officer_id": officers[0]["id"],
            "justification": OVERRIDE_REMOVE_REASON,
        },
    )
    assert started_remove.status_code == 422
    assert "already started" in started_remove.json()["detail"]

    open_course = await _create_course(
        client, reference, code="NOM-AC-960", legacy_number=8960
    )

    await make_user(
        email="personnel.override@ocms.example.com",
        password="Personnel@2026",
        role_code="personnel_admin",
    )
    await _login(client, "personnel.override@ocms.example.com", "Personnel@2026")
    forbidden_inject = await client.post(
        "/api/v1/nominations/overrides/inject",
        json={
            "course_id": open_course["id"],
            "officer_id": officers[1]["id"],
            "justification": OVERRIDE_INJECT_REASON,
        },
    )
    assert forbidden_inject.status_code == 403
    forbidden_remove = await client.post(
        "/api/v1/nominations/overrides/remove",
        json={
            "course_id": open_course["id"],
            "officer_id": officers[1]["id"],
            "justification": OVERRIDE_REMOVE_REASON,
        },
    )
    assert forbidden_remove.status_code == 403

    await make_user(
        email="approver.override@ocms.example.com",
        password="Approver@2026",
        role_code="approving_authority",
    )
    await _login(client, "approver.override@ocms.example.com", "Approver@2026")
    injected = await client.post(
        "/api/v1/nominations/overrides/inject",
        json={
            "course_id": open_course["id"],
            "officer_id": officers[1]["id"],
            "justification": OVERRIDE_INJECT_REASON,
        },
    )
    assert injected.status_code == 201, injected.text
    assert injected.json()["nominated_by"] == "Test Officer"
    assert "Approving Authority" in injected.json()["history"][0]["actor_role"]

    async with seeded_factory() as session:
        stored = await session.scalar(
            select(Course).where(Course.code == "NOM-AC-960")
        )
        assert stored is not None
        stored.status = "archived"
        await session.commit()

    archived = await client.post(
        "/api/v1/nominations/overrides/inject",
        json={
            "course_id": open_course["id"],
            "officer_id": officers[2]["id"],
            "justification": OVERRIDE_INJECT_REASON,
        },
    )
    assert archived.status_code == 422
    assert "Archived" in archived.json()["detail"]
