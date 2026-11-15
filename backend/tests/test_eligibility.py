"""Phase 4 automated eligibility engine tests (PT-4 series).

Traceability:
PT-4.01 four-category outcomes and reasons, PT-4.02 rank/corps/officer type,
PT-4.03 time-in-rank and service-year thresholds, PT-4.04 prerequisites and
course history, PT-4.05 advisory requirements, PT-4.06 inactive officers are excluded,
PT-4.07 validation and permissions, PT-4.08 exception approval and audit,
PT-4.09 result filtering and pagination, PT-4.10 idempotent persistence,
PT-4.11 date arithmetic, PT-4.12 authentication.
"""

import uuid
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.courses import Course
from app.models.eligibility import (
    CourseEligibilityEvaluation,
    CourseEligibilityException,
    OfficerCourseRecord,
)
from app.models.personnel import Officer
from app.models.user import User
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


async def _reference(client: AsyncClient) -> dict[str, Any]:
    response = await client.get("/api/v1/courses/reference")
    assert response.status_code == 200, response.text
    return response.json()


def _lookup(
    entries: list[dict[str, Any]], key: str = "code"
) -> dict[str, dict[str, Any]]:
    return {entry[key]: entry for entry in entries}


def _course_payload(
    reference: dict[str, Any],
    *,
    code: str = "TEST-ELIG-900",
    legacy_number: int = 900,
    ranks: tuple[str, ...] = ("CAPT",),
    corps: tuple[str, ...] = ("INF",),
    officer_types: tuple[str, ...] = ("REG",),
    min_time_in_rank_months: int = 12,
    min_years_of_service: int = 4,
    additional_requirements: str = "",
    prerequisites: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    categories = _lookup(reference["categories"])
    rank_lookup = _lookup(reference["ranks"])
    corps_lookup = _lookup(reference["corps"])
    type_lookup = _lookup(reference["officer_types"])
    course_lookup = _lookup(reference["prerequisite_courses"])
    if prerequisites is None:
        prerequisite = course_lookup["RC-BCT-01"]
        prerequisites = [
            {
                "prerequisite_course_id": prerequisite["id"],
                "requirement": prerequisite["title"],
                "is_mandatory": True,
                "notes": "",
            }
        ]
    return {
        "code": code,
        "legacy_number": legacy_number,
        "title": f"Eligibility acceptance course {code}",
        "category_id": categories["SPECIALIST"]["id"],
        "organising_body": "Training and Doctrine Command (TRADOC)",
        "description": "A course created by the Phase 4 acceptance suite.",
        "nomination_open_date": "2027-01-05",
        "nomination_close_date": "2027-01-20",
        "start_date": "2027-02-01",
        "end_date": "2027-05-14",
        "slots": 30,
        "eligibility": {
            "eligible_rank_ids": [rank_lookup[entry]["id"] for entry in ranks],
            "eligible_corps_ids": [corps_lookup[entry]["id"] for entry in corps],
            "eligible_officer_type_ids": [
                type_lookup[entry]["id"] for entry in officer_types
            ],
            "min_time_in_rank_months": min_time_in_rank_months,
            "min_years_of_service": min_years_of_service,
            "additional_requirements": additional_requirements,
            "prerequisites": prerequisites,
        },
        "financial": {
            "fee_amount": "10000.00",
            "allowance_amount": "50000.00",
            "currency": "NGN",
            "funding_source": "Nigerian Army Training Vote",
            "budget_code": "TRADOC/ELIG/2027",
            "remarks": "",
        },
        "materials": [],
    }


async def _create_course(
    client: AsyncClient, reference: dict[str, Any], **overrides: Any
) -> dict[str, Any]:
    response = await client.post(
        "/api/v1/courses", json=_course_payload(reference, **overrides)
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _create_officer(
    client: AsyncClient,
    reference: dict[str, Any],
    service_number: str,
    *,
    rank: str = "CAPT",
    corps: str = "INF",
    officer_type: str | None = "REG",
    commissioned: str | None = "2015-01-01",
    promoted: str | None = "2020-01-01",
) -> dict[str, Any]:
    ranks = _lookup(reference["ranks"])
    corps_lookup = _lookup(reference["corps"])
    type_lookup = _lookup(reference["officer_types"])
    payload: dict[str, Any] = {
        "service_number": service_number,
        "intake_number": "NA/DSSC/45",
        "first_name": "Acceptance",
        "last_name": "Officer",
        "rank_id": ranks[rank]["id"],
        "corps_id": corps_lookup[corps]["id"],
        "date_commissioned": commissioned,
        "date_of_last_promotion": promoted,
    }
    if officer_type is not None:
        payload["officer_type_id"] = type_lookup[officer_type]["id"]
    response = await client.post("/api/v1/officers", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def _add_record(
    factory: async_sessionmaker[AsyncSession],
    service_number: str,
    course_code: str,
    *,
    status: str = "completed",
    completion_date: date | None = date(2024, 6, 1),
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
                status=status,
                completion_date=completion_date if status == "completed" else None,
            )
        )
        await session.commit()


async def _run(client: AsyncClient, course_id: str) -> dict[str, Any]:
    response = await client.post(
        f"/api/v1/courses/{course_id}/eligibility/run"
    )
    assert response.status_code == 200, response.text
    return response.json()


def _by_service(result: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["officer"]["service_number"]: item for item in result["items"]}


def _check_statuses(item: dict[str, Any]) -> dict[str, str]:
    return {check["code"]: check["status"] for check in item["checks"]}


async def test_pt4_01_engine_categorises_officers_with_reasons(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course = await _create_course(client, reference)
    await _create_officer(client, reference, "N/ELIG-001")
    await _create_officer(client, reference, "N/ELIG-002", rank="MAJ")
    await _add_record(seeded_factory, "N/ELIG-001", "RC-BCT-01")

    result = await _run(client, course["id"])
    items = _by_service(result)

    eligible = items["N/ELIG-001"]
    assert eligible["category"] == "eligible"
    assert "All eligibility criteria are satisfied" in eligible["decision_reason"]
    assert eligible["evaluated_by"] == "Test Administrator"
    statuses = _check_statuses(eligible)
    assert statuses["rank"] == "pass"
    assert statuses["corps"] == "pass"
    assert statuses["officer_type"] == "pass"
    assert statuses["time_in_rank"] == "pass"
    assert statuses["years_of_service"] == "pass"
    assert statuses["prerequisite:RC-BCT-01"] == "pass"
    assert statuses["course_history"] == "pass"

    rejected = items["N/ELIG-002"]
    assert rejected["category"] == "not_eligible"
    assert "not among the eligible ranks" in rejected["decision_reason"]
    assert _check_statuses(rejected)["rank"] == "fail"

    assert result["summary"] == {
        "total": 2,
        "eligible": 1,
        "not_eligible": 1,
        "pending_verification": 0,
        "exception_approved": 0,
    }
    assert result["last_evaluated_at"] is not None

    async with seeded_factory() as session:
        count = await session.scalar(
            select(func.count()).select_from(CourseEligibilityEvaluation)
        )
    assert count == 2


async def test_pt4_02_rank_corps_and_officer_type_rules(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)
    course = await _create_course(client, reference, legacy_number=901)
    await _create_officer(client, reference, "N/ELIG-010", officer_type=None)
    await _create_officer(client, reference, "N/ELIG-011", officer_type="DSSC")
    await _create_officer(client, reference, "N/ELIG-012", corps="SIG")

    result = await _run(client, course["id"])
    items = _by_service(result)

    missing_type = items["N/ELIG-010"]
    assert missing_type["category"] == "pending_verification"
    assert "Officer type is not recorded" in missing_type["decision_reason"]

    wrong_type = items["N/ELIG-011"]
    assert wrong_type["category"] == "not_eligible"
    assert _check_statuses(wrong_type)["officer_type"] == "fail"

    wrong_corps = items["N/ELIG-012"]
    assert wrong_corps["category"] == "not_eligible"
    assert _check_statuses(wrong_corps)["corps"] == "fail"


async def test_pt4_03_time_in_rank_and_service_years(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course = await _create_course(client, reference, legacy_number=902)
    today = date.today()

    await _create_officer(
        client, reference, "N/ELIG-020", promoted=today.isoformat()
    )
    await _create_officer(
        client,
        reference,
        "N/ELIG-021",
        commissioned=(today - timedelta(days=400)).isoformat(),
        promoted=(today - timedelta(days=400)).isoformat(),
    )
    await _create_officer(
        client, reference, "N/ELIG-022", commissioned=None, promoted=None
    )
    for service_number in ("N/ELIG-020", "N/ELIG-021", "N/ELIG-022"):
        await _add_record(seeded_factory, service_number, "RC-BCT-01")

    result = await _run(client, course["id"])
    items = _by_service(result)

    recent_rank = items["N/ELIG-020"]
    assert recent_rank["category"] == "not_eligible"
    assert _check_statuses(recent_rank)["time_in_rank"] == "fail"
    assert "months in the current rank" in recent_rank["decision_reason"]

    short_service = items["N/ELIG-021"]
    assert short_service["category"] == "not_eligible"
    assert _check_statuses(short_service)["years_of_service"] == "fail"

    missing_dates = items["N/ELIG-022"]
    assert missing_dates["category"] == "pending_verification"
    assert _check_statuses(missing_dates)["time_in_rank"] == "pending"
    assert _check_statuses(missing_dates)["years_of_service"] == "pending"


async def test_pt4_04_prerequisites_and_course_history(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course = await _create_course(client, reference, legacy_number=903)
    for number in ("N/ELIG-030", "N/ELIG-031", "N/ELIG-032", "N/ELIG-033", "N/ELIG-034"):
        await _create_officer(client, reference, number)

    await _add_record(seeded_factory, "N/ELIG-030", "RC-BCT-01", status="in_progress")
    await _add_record(seeded_factory, "N/ELIG-032", "RC-BCT-01", status="failed")
    await _add_record(seeded_factory, "N/ELIG-033", "RC-BCT-01")
    await _add_record(seeded_factory, "N/ELIG-033", course["code"])
    await _add_record(seeded_factory, "N/ELIG-034", "RC-BCT-01")
    await _add_record(seeded_factory, "N/ELIG-034", course["code"], status="in_progress")

    result = await _run(client, course["id"])
    items = _by_service(result)

    in_progress = items["N/ELIG-030"]
    assert in_progress["category"] == "pending_verification"
    assert _check_statuses(in_progress)["prerequisite:RC-BCT-01"] == "pending"

    no_history = items["N/ELIG-031"]
    assert no_history["category"] == "pending_verification"
    assert "No course history is recorded" in no_history["decision_reason"]

    failed = items["N/ELIG-032"]
    assert failed["category"] == "not_eligible"
    assert _check_statuses(failed)["prerequisite:RC-BCT-01"] == "fail"

    completed_target = items["N/ELIG-033"]
    assert completed_target["category"] == "not_eligible"
    assert "already completed this course" in completed_target["decision_reason"]
    assert _check_statuses(completed_target)["course_history"] == "fail"

    on_target = items["N/ELIG-034"]
    assert on_target["category"] == "not_eligible"
    assert "currently on this course" in on_target["decision_reason"]


async def test_pt4_05_manual_and_optional_requirements(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    courses = _lookup(reference["prerequisite_courses"])
    manual_course = await _create_course(
        client,
        reference,
        code="TEST-ELIG-910",
        legacy_number=910,
        prerequisites=[
            {"requirement": "Valid security clearance.", "is_mandatory": True},
            {
                "prerequisite_course_id": courses["RC-BCT-01"]["id"],
                "is_mandatory": False,
                "notes": "Preferred but not required.",
            },
        ],
    )
    additional_course = await _create_course(
        client,
        reference,
        code="TEST-ELIG-911",
        legacy_number=911,
        additional_requirements="Medical fitness category A.",
    )
    open_type_course = await _create_course(
        client,
        reference,
        code="TEST-ELIG-912",
        legacy_number=912,
        officer_types=(),
    )
    await _create_officer(client, reference, "N/ELIG-040")
    await _create_officer(client, reference, "N/ELIG-041")
    await _create_officer(client, reference, "N/ELIG-042", officer_type=None)
    for number in ("N/ELIG-040", "N/ELIG-041", "N/ELIG-042"):
        await _add_record(seeded_factory, number, "RC-BCT-01")

    manual = _by_service(await _run(client, manual_course["id"]))["N/ELIG-040"]
    assert manual["category"] == "eligible"
    assert "Advisory requirement to verify at nomination review" in manual[
        "decision_reason"
    ]
    statuses = _check_statuses(manual)
    assert statuses["prerequisite:requirement"] == "info"
    assert statuses["optional:RC-BCT-01"] == "info"

    additional = _by_service(await _run(client, additional_course["id"]))[
        "N/ELIG-041"
    ]
    assert additional["category"] == "eligible"
    assert _check_statuses(additional)["additional_requirements"] == "info"
    assert "Medical fitness category A." in additional["decision_reason"]

    open_type = _by_service(await _run(client, open_type_course["id"]))[
        "N/ELIG-042"
    ]
    assert open_type["category"] == "eligible"
    assert _check_statuses(open_type)["officer_type"] == "info"


async def test_pt4_06_inactive_officers_are_excluded_from_runs(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course = await _create_course(client, reference, legacy_number=904)
    await _create_officer(client, reference, "N/ELIG-049")
    inactive = await _create_officer(client, reference, "N/ELIG-050")

    first = await _run(client, course["id"])
    assert set(_by_service(first)) == {"N/ELIG-049", "N/ELIG-050"}
    assert first["summary"]["total"] == 2

    response = await client.delete(f"/api/v1/officers/{inactive['id']}")
    assert response.status_code == 204, response.text

    result = await _run(client, course["id"])
    assert set(_by_service(result)) == {"N/ELIG-049"}
    assert result["summary"]["total"] == 1

    async with seeded_factory() as session:
        stale = await session.scalar(
            select(CourseEligibilityEvaluation).where(
                CourseEligibilityEvaluation.officer_id == uuid.UUID(inactive["id"])
            )
        )
    assert stale is None


async def test_pt4_07_run_validation_and_permissions(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
    make_user: Callable[..., object],
) -> None:
    await _login(client)
    reference = await _reference(client)
    archived = await _create_course(
        client, reference, code="TEST-ELIG-920", legacy_number=920
    )
    archived_response = await client.post(
        f"/api/v1/courses/{archived['id']}/archive"
    )
    assert archived_response.status_code == 200, archived_response.text
    response = await client.post(
        f"/api/v1/courses/{archived['id']}/eligibility/run"
    )
    assert response.status_code == 422
    assert "archived" in response.json()["detail"].lower()

    incomplete = await _create_course(
        client, reference, code="TEST-ELIG-921", legacy_number=921
    )
    async with seeded_factory() as session:
        course = await session.scalar(
            select(Course).where(Course.id == uuid.UUID(incomplete["id"]))
        )
        assert course is not None
        for prerequisite in list(course.prerequisites):
            await session.delete(prerequisite)
        await session.commit()
    response = await client.post(
        f"/api/v1/courses/{incomplete['id']}/eligibility/run"
    )
    assert response.status_code == 200, response.text

    response = await client.post(
        "/api/v1/courses/00000000-0000-0000-0000-000000000000/eligibility/run"
    )
    assert response.status_code == 404

    await make_user(
        email="readonly-phase4@example.com",
        password="ReadOnly@2026",
        role_code="read_only",
    )
    await _login(client, "readonly-phase4@example.com", "ReadOnly@2026")
    response = await client.post(
        f"/api/v1/courses/{incomplete['id']}/eligibility/run"
    )
    assert response.status_code == 403
    response = await client.get(
        f"/api/v1/courses/{incomplete['id']}/eligibility/results"
    )
    assert response.status_code == 200


async def test_pt4_08_exception_approval_and_audit(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
    make_user: Callable[..., object],
) -> None:
    await _login(client)
    reference = await _reference(client)
    course = await _create_course(client, reference, legacy_number=905)
    second_course = await _create_course(
        client, reference, code="TEST-ELIG-930", legacy_number=930
    )
    eligible_officer = await _create_officer(client, reference, "N/ELIG-060")
    rejected_officer = await _create_officer(
        client, reference, "N/ELIG-061", rank="MAJ"
    )
    second_rejected = await _create_officer(
        client, reference, "N/ELIG-062", rank="MAJ"
    )
    await _add_record(seeded_factory, "N/ELIG-060", "RC-BCT-01")

    await _run(client, course["id"])

    response = await client.post(
        f"/api/v1/courses/{second_course['id']}/eligibility/exceptions",
        json={"officer_id": rejected_officer["id"], "reason": "Command waiver."},
    )
    assert response.status_code == 409
    assert "Run the eligibility assessment" in response.json()["detail"]

    response = await client.post(
        f"/api/v1/courses/{course['id']}/eligibility/exceptions",
        json={
            "officer_id": eligible_officer["id"],
            "reason": "Officer requires the course despite being eligible already.",
        },
    )
    assert response.status_code == 409
    assert "already eligible" in response.json()["detail"]

    response = await client.post(
        f"/api/v1/courses/{course['id']}/eligibility/exceptions",
        json={"officer_id": rejected_officer["id"], "reason": "Too short"},
    )
    assert response.status_code == 422

    reason = "Approved by GOC as a command waiver for critical staffing."
    response = await client.post(
        f"/api/v1/courses/{course['id']}/eligibility/exceptions",
        json={"officer_id": rejected_officer["id"], "reason": reason},
    )
    assert response.status_code == 201, response.text
    approved = response.json()
    assert approved["category"] == "exception_approved"
    assert approved["exception_reason"] == reason
    assert approved["exception_approved_by"] == "Test Administrator"
    assert "Exception approved by Test Administrator" in approved["decision_reason"]
    assert _check_statuses(approved)["rank"] == "fail"

    response = await client.post(
        f"/api/v1/courses/{course['id']}/eligibility/exceptions",
        json={"officer_id": rejected_officer["id"], "reason": reason},
    )
    assert response.status_code == 409
    assert "already approved" in response.json()["detail"]

    rerun = await _run(client, course["id"])
    assert _by_service(rerun)["N/ELIG-061"]["category"] == "exception_approved"

    await make_user(
        email="authority-phase4@example.com",
        password="Authority@2026",
        role_code="approving_authority",
    )
    await _login(client, "authority-phase4@example.com", "Authority@2026")
    response = await client.post(
        f"/api/v1/courses/{course['id']}/eligibility/run"
    )
    assert response.status_code == 403
    response = await client.post(
        f"/api/v1/courses/{course['id']}/eligibility/exceptions",
        json={
            "officer_id": second_rejected["id"],
            "reason": "Approved by the approving authority after command review.",
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["category"] == "exception_approved"

    await make_user(
        email="readonly-approve@example.com",
        password="ReadOnly@2026",
        role_code="read_only",
    )
    await _login(client, "readonly-approve@example.com", "ReadOnly@2026")
    response = await client.post(
        f"/api/v1/courses/{course['id']}/eligibility/exceptions",
        json={
            "officer_id": second_rejected["id"],
            "reason": "Read-only users must not approve exceptions.",
        },
    )
    assert response.status_code == 403
    response = await client.get(
        f"/api/v1/courses/{course['id']}/eligibility/exceptions"
    )
    assert response.status_code == 200, response.text
    audit = response.json()
    assert len(audit) == 2
    assert {entry["reason"] for entry in audit} >= {
        reason,
        "Approved by the approving authority after command review.",
    }

    async with seeded_factory() as session:
        exceptions = (
            await session.scalars(select(CourseEligibilityException))
        ).all()
        approver = await session.scalar(
            select(User).where(User.email == TEST_ADMIN_EMAIL)
        )
    assert len(exceptions) == 2
    assert any(entry.approved_by_id == approver.id for entry in exceptions)


async def test_pt4_09_result_filtering_and_pagination(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)
    course = await _create_course(client, reference, legacy_number=906)
    await _create_officer(client, reference, "N/ELIG-070")
    await _create_officer(client, reference, "N/ELIG-071", rank="MAJ")
    await _create_officer(
        client, reference, "N/ELIG-072", commissioned=None, promoted=None
    )
    await _run(client, course["id"])

    response = await client.get(
        f"/api/v1/courses/{course['id']}/eligibility/results",
        params={"category": "not_eligible"},
    )
    assert response.status_code == 200, response.text
    filtered = response.json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["officer"]["service_number"] == "N/ELIG-071"
    assert filtered["summary"]["total"] == 3

    response = await client.get(
        f"/api/v1/courses/{course['id']}/eligibility/results",
        params={"q": "N/ELIG-072"},
    )
    assert response.status_code == 200
    assert response.json()["items"][0]["category"] == "pending_verification"

    response = await client.get(
        f"/api/v1/courses/{course['id']}/eligibility/results",
        params={"page_size": 1, "page": 2},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["pages"] == 3
    assert body["page"] == 2
    assert len(body["items"]) == 1


async def test_pt4_10_run_is_idempotent(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course = await _create_course(client, reference, legacy_number=907)
    await _create_officer(client, reference, "N/ELIG-080")

    first = await _run(client, course["id"])
    second = await _run(client, course["id"])

    assert first["items"][0]["id"] == second["items"][0]["id"]
    assert second["summary"]["total"] == 1

    async with seeded_factory() as session:
        count = await session.scalar(
            select(func.count()).select_from(CourseEligibilityEvaluation)
        )
    assert count == 1


def test_pt4_11_date_arithmetic() -> None:
    from app.services.eligibility_engine import months_between, years_between

    assert months_between(date(2024, 1, 31), date(2024, 2, 29)) == 0
    assert months_between(date(2024, 1, 15), date(2025, 2, 15)) == 13
    assert months_between(date(2025, 1, 1), date(2024, 1, 1)) == 0
    assert years_between(date(2020, 1, 1), date(2025, 1, 1)) == 5
    assert years_between(date(2020, 6, 1), date(2025, 5, 31)) == 4


async def test_pt4_12_screening_requires_authentication(
    client: AsyncClient,
) -> None:
    response = await client.post(
        "/api/v1/courses/00000000-0000-0000-0000-000000000000/eligibility/run"
    )
    assert response.status_code == 401
    response = await client.get(
        "/api/v1/courses/00000000-0000-0000-0000-000000000000/eligibility/results"
    )
    assert response.status_code == 401
