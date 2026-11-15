"""Phase 3 course management API tests (PT-3 series).

Traceability:
PT-3.01 create with mandatory criteria, PT-3.02 missing ranks, PT-3.03 missing
corps, PT-3.04 optional prerequisites, PT-3.05 unique code/legacy number,
PT-3.06 reference integrity, PT-3.07 publish, PT-3.08 publish validation,
PT-3.09 archive, PT-3.10 lifecycle, PT-3.11 eligibility replacement,
PT-3.12 financials and materials, PT-3.13 search/filter/pagination,
PT-3.14 legacy seed coverage and idempotency, PT-3.15 reference payload,
PT-3.16 permissions, PT-3.17 authentication, PT-3.18 not found,
PT-3.19 date ordering, PT-3.20 self/archived prerequisites.
"""

from collections.abc import Callable
from typing import Any

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.seed import seed_database
from app.models.courses import (
    COURSE_STATUSES,
    Course,
    CourseCategory,
)
from app.models.personnel import OfficerType
from tests.conftest import TEST_ADMIN_EMAIL, TEST_ADMIN_PASSWORD


async def _login(
    client: AsyncClient,
    email: str = TEST_ADMIN_EMAIL,
    password: str = TEST_ADMIN_PASSWORD,
) -> None:
    response = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text


async def _reference(client: AsyncClient) -> dict[str, Any]:
    response = await client.get("/api/v1/courses/reference")
    assert response.status_code == 200, response.text
    return response.json()


def _lookup(entries: list[dict[str, Any]], key: str = "code") -> dict[str, dict[str, Any]]:
    return {entry[key]: entry for entry in entries}


async def _all_courses(client: AsyncClient) -> list[dict[str, Any]]:
    response = await client.get("/api/v1/courses", params={"page_size": 100})
    assert response.status_code == 200, response.text
    return response.json()["items"]


async def _course_by_code(client: AsyncClient, code: str) -> dict[str, Any]:
    for course in await _all_courses(client):
        if course["code"] == code:
            return course
    raise AssertionError(f"Seeded course {code} was not found.")


def _payload(
    reference: dict[str, Any],
    *,
    code: str = "TEST-OPS-100",
    legacy_number: int | None = 100,
    title: str = "Test Operations Course",
    category: str = "SPECIALIST",
    rank: str = "CAPT",
    corps: str = "INF",
    officer_type: str = "REG",
    prerequisite_course: str = "RC-BCT-01",
    nomination_open: str | None = "2027-01-05",
    nomination_close: str | None = "2027-01-20",
    start: str | None = "2027-02-01",
    end: str | None = "2027-05-14",
) -> dict[str, Any]:
    categories = _lookup(reference["categories"])
    ranks = _lookup(reference["ranks"])
    corps_by_code = _lookup(reference["corps"])
    officer_types = _lookup(reference["officer_types"])
    prerequisites = _lookup(reference["prerequisite_courses"])
    return {
        "code": code,
        "legacy_number": legacy_number,
        "title": title,
        "category_id": categories[category]["id"],
        "organising_body": "Training and Doctrine Command (TRADOC)",
        "description": "A course created by the Phase 3 acceptance suite.",
        "nomination_open_date": nomination_open,
        "nomination_close_date": nomination_close,
        "start_date": start,
        "end_date": end,
        "slots": 30,
        "eligibility": {
            "eligible_rank_ids": [ranks[rank]["id"]],
            "eligible_corps_ids": [corps_by_code[corps]["id"]],
            "eligible_officer_type_ids": [officer_types[officer_type]["id"]],
            "min_time_in_rank_months": 12,
            "min_years_of_service": 4,
            "additional_requirements": "Security clearance.",
            "prerequisites": [
                {
                    "prerequisite_course_id": prerequisites[prerequisite_course]["id"],
                    "requirement": prerequisites[prerequisite_course]["title"],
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
            "budget_code": "TRADOC/TEST/2027",
            "remarks": "",
        },
        "materials": [
            {
                "title": "Course Joining Instructions",
                "material_type": "form",
                "reference": "TRADOC/TEST/JI/2027",
                "description": "",
                "is_required": True,
                "display_order": 1,
            }
        ],
    }


async def _create(
    client: AsyncClient, reference: dict[str, Any], **overrides: Any
) -> dict[str, Any]:
    payload = _payload(reference, **overrides)
    response = await client.post("/api/v1/courses", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def test_pt3_01_create_course_with_mandatory_criteria(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)

    course = await _create(client, reference)

    assert course["code"] == "TEST-OPS-100"
    assert course["legacy_number"] == 100
    assert course["status"] == "draft"
    assert course["eligibility_complete"] is True
    assert course["eligibility_gaps"] == []
    assert "published" in course["allowed_transitions"]
    assert [entry["code"] for entry in course["eligibility"]["eligible_ranks"]] == ["CAPT"]
    assert [entry["code"] for entry in course["eligibility"]["eligible_corps"]] == ["INF"]
    assert [entry["code"] for entry in course["eligibility"]["eligible_officer_types"]] == [
        "REG"
    ]
    assert course["eligibility"]["prerequisites"][0]["prerequisite_course"]["code"] == "RC-BCT-01"
    assert float(course["financial"]["fee_amount"]) == 10000.0
    assert course["materials"][0]["material_type"] == "form"


async def test_pt3_02_create_requires_eligible_ranks(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)
    payload = _payload(reference)
    payload["eligibility"]["eligible_rank_ids"] = []

    response = await client.post("/api/v1/courses", json=payload)

    assert response.status_code == 422


async def test_pt3_03_create_requires_eligible_corps(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)
    payload = _payload(reference)
    payload["eligibility"]["eligible_corps_ids"] = []

    response = await client.post("/api/v1/courses", json=payload)

    assert response.status_code == 422


async def test_pt3_04_create_allows_no_prerequisites(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)
    payload = _payload(reference)
    payload["eligibility"]["prerequisites"] = []

    response = await client.post("/api/v1/courses", json=payload)

    assert response.status_code == 201, response.text
    assert response.json()["eligibility"]["prerequisites"] == []


async def test_pt3_05_course_code_and_legacy_number_are_unique(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)
    await _create(client, reference)

    duplicate_code = await client.post(
        "/api/v1/courses", json=_payload(reference, legacy_number=101, title="Other Course")
    )
    assert duplicate_code.status_code == 409
    assert "code" in duplicate_code.json()["detail"].lower()

    duplicate_legacy = await client.post(
        "/api/v1/courses",
        json=_payload(reference, code="TEST-OPS-101", title="Other Course"),
    )
    assert duplicate_legacy.status_code == 409
    assert "legacy" in duplicate_legacy.json()["detail"].lower()


async def test_pt3_06_unknown_references_are_rejected(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)
    unknown = "00000000-0000-0000-0000-000000000000"

    unknown_rank = _payload(reference)
    unknown_rank["eligibility"]["eligible_rank_ids"] = [unknown]
    rank_response = await client.post("/api/v1/courses", json=unknown_rank)
    assert rank_response.status_code == 422
    assert "ranks" in rank_response.json()["detail"].lower()

    unknown_corps = _payload(reference)
    unknown_corps["eligibility"]["eligible_corps_ids"] = [unknown]
    corps_response = await client.post("/api/v1/courses", json=unknown_corps)
    assert corps_response.status_code == 422
    assert "corps" in corps_response.json()["detail"].lower()

    unknown_type = _payload(reference)
    unknown_type["eligibility"]["eligible_officer_type_ids"] = [unknown]
    type_response = await client.post("/api/v1/courses", json=unknown_type)
    assert type_response.status_code == 422
    assert "officer types" in type_response.json()["detail"].lower()

    unknown_prerequisite = _payload(reference)
    unknown_prerequisite["eligibility"]["prerequisites"][0]["prerequisite_course_id"] = unknown
    prerequisite_response = await client.post("/api/v1/courses", json=unknown_prerequisite)
    assert prerequisite_response.status_code == 422
    assert "prerequisite" in prerequisite_response.json()["detail"].lower()


async def test_pt3_07_publish_draft_course(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)
    created = await _create(client, reference)

    response = await client.post(f"/api/v1/courses/{created['id']}/publish")

    assert response.status_code == 200, response.text
    published = response.json()
    assert published["status"] == "published"
    assert published["published_at"] is not None
    assert "open_for_nomination" in published["allowed_transitions"]


async def test_pt3_08_publish_blocks_incomplete_configuration(client: AsyncClient) -> None:
    await _login(client)

    incomplete = await _course_by_code(client, "CBRN-13")
    response = await client.post(f"/api/v1/courses/{incomplete['id']}/publish")

    assert response.status_code == 422
    detail = response.json()["detail"].lower()
    assert "start date" in detail
    assert "slots" in detail
    assert "financial record" in detail


async def test_pt3_09_archive_course(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)
    created = await _create(client, reference)
    await client.post(f"/api/v1/courses/{created['id']}/publish")

    response = await client.post(f"/api/v1/courses/{created['id']}/archive")

    assert response.status_code == 200, response.text
    archived = response.json()
    assert archived["status"] == "archived"
    assert archived["archived_at"] is not None
    assert archived["allowed_transitions"] == []

    republish = await client.post(f"/api/v1/courses/{created['id']}/publish")
    assert republish.status_code == 422
    assert "archived" in republish.json()["detail"].lower()


async def test_pt3_10_lifecycle_transitions_are_enforced(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)
    created = await _create(client, reference)
    course_id = created["id"]

    invalid = await client.patch(
        f"/api/v1/courses/{course_id}/status", json={"status": "on_course"}
    )
    assert invalid.status_code == 422
    assert "cannot move" in invalid.json()["detail"].lower()

    await client.post(f"/api/v1/courses/{course_id}/publish")
    sequence = [
        "open_for_nomination",
        "nomination_closed",
        "awaiting_attendance",
        "on_course",
        "completed",
        "archived",
    ]
    for target in sequence:
        response = await client.patch(
            f"/api/v1/courses/{course_id}/status", json={"status": target}
        )
        assert response.status_code == 200, response.text
        assert response.json()["status"] == target


async def test_pt3_11_replace_eligibility_configuration(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)
    created = await _create(client, reference)
    ranks = _lookup(reference["ranks"])
    corps = _lookup(reference["corps"])
    officer_types = _lookup(reference["officer_types"])

    missing_ranks = await client.put(
        f"/api/v1/courses/{created['id']}/eligibility",
        json={
            "eligible_rank_ids": [],
            "eligible_corps_ids": [corps["SIG"]["id"]],
            "prerequisites": [{"requirement": "Unit nomination"}],
        },
    )
    assert missing_ranks.status_code == 422

    response = await client.put(
        f"/api/v1/courses/{created['id']}/eligibility",
        json={
            "eligible_rank_ids": [ranks["MAJ"]["id"], ranks["LTCOL"]["id"]],
            "eligible_corps_ids": [corps["SIG"]["id"], corps["INT"]["id"]],
            "eligible_officer_type_ids": [officer_types["DSSC"]["id"]],
            "min_time_in_rank_months": 24,
            "min_years_of_service": 9,
            "additional_requirements": "Top secret clearance.",
            "prerequisites": [{"requirement": "Signals advanced course"}],
        },
    )

    assert response.status_code == 200, response.text
    eligibility = response.json()["eligibility"]
    assert {entry["code"] for entry in eligibility["eligible_ranks"]} == {"MAJ", "LTCOL"}
    assert {entry["code"] for entry in eligibility["eligible_corps"]} == {"SIG", "INT"}
    assert [entry["code"] for entry in eligibility["eligible_officer_types"]] == ["DSSC"]
    assert eligibility["min_time_in_rank_months"] == 24
    assert eligibility["min_years_of_service"] == 9
    assert eligibility["prerequisites"][0]["prerequisite_course"] is None
    assert eligibility["prerequisites"][0]["requirement"] == "Signals advanced course"


async def test_pt3_12_financials_and_materials_persist(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)
    created = await _create(client, reference)

    update = await client.patch(
        f"/api/v1/courses/{created['id']}",
        json={
            "financial": {
                "fee_amount": "12500.50",
                "allowance_amount": "62000.00",
                "currency": "NGN",
                "funding_source": "Defence Headquarters Training Budget",
                "budget_code": "DHQ/TEST/2027",
                "remarks": "Revised allocation.",
            },
            "materials": [
                {
                    "title": "Updated Syllabus",
                    "material_type": "syllabus",
                    "reference": "TRADOC/TEST/SYL/2027",
                    "description": "",
                    "is_required": True,
                    "display_order": 1,
                },
                {
                    "title": "Assessment Form",
                    "material_type": "form",
                    "reference": "TRADOC/TEST/AF/2027",
                    "description": "",
                    "is_required": True,
                    "display_order": 2,
                },
            ],
        },
    )

    assert update.status_code == 200, update.text
    updated = update.json()
    assert float(updated["financial"]["fee_amount"]) == 12500.50
    assert updated["financial"]["funding_source"] == "Defence Headquarters Training Budget"
    assert [entry["title"] for entry in updated["materials"]] == [
        "Updated Syllabus",
        "Assessment Form",
    ]

    detail = await client.get(f"/api/v1/courses/{created['id']}")
    assert detail.status_code == 200
    assert len(detail.json()["materials"]) == 2


async def test_pt3_13_search_filters_and_pagination(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)
    categories = _lookup(reference["categories"])

    listing = await client.get("/api/v1/courses", params={"page_size": 100})
    assert listing.status_code == 200
    assert listing.json()["total"] == 14

    drafts = await client.get(
        "/api/v1/courses", params={"status": "draft", "page_size": 100}
    )
    assert {item["code"] for item in drafts.json()["items"]} == {"PT-INST-12", "CBRN-13"}

    cyber = await client.get(
        "/api/v1/courses",
        params={"category_id": categories["CYBER"]["id"], "page_size": 100},
    )
    assert [item["code"] for item in cyber.json()["items"]] == ["CYB-OPS-14"]

    search = await client.get("/api/v1/courses", params={"q": "Signals"})
    assert [item["code"] for item in search.json()["items"]] == ["SIG-ACC-09"]

    first = await client.get("/api/v1/courses", params={"page": 1, "page_size": 5})
    second = await client.get("/api/v1/courses", params={"page": 2, "page_size": 5})
    assert first.json()["pages"] == 3
    assert len(first.json()["items"]) == 5
    assert len(second.json()["items"]) == 5

    unknown_status = await client.get("/api/v1/courses", params={"status": "not-a-status"})
    assert unknown_status.status_code == 422


async def test_pt3_14_legacy_seed_covers_full_lifecycle_and_is_idempotent(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _login(client)
    courses = await _all_courses(client)

    assert len(courses) == 14
    assert {course["status"] for course in courses} == set(COURSE_STATUSES)
    assert {course["legacy_number"] for course in courses} == set(range(1, 15))
    assert all(course["eligibility_complete"] for course in courses)
    assert all(course["eligibility"]["prerequisites"] for course in courses)

    async with seeded_factory() as session:
        summary = await seed_database(
            session,
            admin_email=TEST_ADMIN_EMAIL,
            admin_password=TEST_ADMIN_PASSWORD,
        )
        course_count = await session.scalar(select(func.count()).select_from(Course))
        category_count = await session.scalar(
            select(func.count()).select_from(CourseCategory)
        )
        officer_type_count = await session.scalar(
            select(func.count()).select_from(OfficerType)
        )

    assert summary.courses_created == 0
    assert course_count == 14
    assert category_count == 8
    assert officer_type_count == 6


async def test_pt3_15_reference_payload(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)

    assert len(reference["statuses"]) == 11
    assert set(reference["statuses"]) == set(COURSE_STATUSES)
    assert len(reference["categories"]) == 8
    assert len(reference["officer_types"]) == 6
    assert {"REG", "REC", "DSSC", "SSC", "TERR", "CONV"} == {
        entry["code"] for entry in reference["officer_types"]
    }
    assert reference["ranks"]
    assert reference["corps"]
    assert len(reference["prerequisite_courses"]) == 13


async def test_pt3_16_permissions_are_enforced(
    client: AsyncClient,
    make_user: Callable[..., object],
) -> None:
    await _login(client)
    reference = await _reference(client)
    seeded = await _course_by_code(client, "CBRN-13")

    await make_user(
        email="course-admin@ocms.example.com",
        password="CourseAdmin@2026",
        role_code="course_admin",
    )
    await _login(client, "course-admin@ocms.example.com", "CourseAdmin@2026")
    created = await client.post("/api/v1/courses", json=_payload(reference))
    assert created.status_code == 201

    await make_user(
        email="auditor@ocms.example.com",
        password="Auditor@2026",
        role_code="read_only",
    )
    await _login(client, "auditor@ocms.example.com", "Auditor@2026")
    listing = await client.get("/api/v1/courses")
    assert listing.status_code == 200
    blocked_create = await client.post(
        "/api/v1/courses",
        json=_payload(reference, code="TEST-OPS-102", legacy_number=102),
    )
    assert blocked_create.status_code == 403
    blocked_eligibility = await client.put(
        f"/api/v1/courses/{seeded['id']}/eligibility",
        json={
            "eligible_rank_ids": [reference["ranks"][0]["id"]],
            "eligible_corps_ids": [reference["corps"][0]["id"]],
            "prerequisites": [{"requirement": "Blocked"}],
        },
    )
    assert blocked_eligibility.status_code == 403

    await make_user(
        email="personnel-admin@ocms.example.com",
        password="PersonnelAdmin@2026",
        role_code="personnel_admin",
    )
    await _login(client, "personnel-admin@ocms.example.com", "PersonnelAdmin@2026")
    personnel_listing = await client.get("/api/v1/courses")
    assert personnel_listing.status_code == 200
    personnel_create = await client.post(
        "/api/v1/courses",
        json=_payload(reference, code="TEST-OPS-103", legacy_number=103),
    )
    assert personnel_create.status_code == 403


async def test_pt3_17_courses_require_authentication(client: AsyncClient) -> None:
    response = await client.get("/api/v1/courses")

    assert response.status_code == 401


async def test_pt3_18_unknown_course_returns_not_found(client: AsyncClient) -> None:
    await _login(client)

    response = await client.get(
        "/api/v1/courses/00000000-0000-0000-0000-000000000000"
    )

    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


async def test_pt3_19_course_dates_must_be_ordered(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)

    response = await client.post(
        "/api/v1/courses",
        json=_payload(
            reference,
            nomination_open="2027-03-01",
            nomination_close="2027-02-01",
        ),
    )

    assert response.status_code == 422


async def test_pt3_20_self_and_archived_prerequisites_are_rejected(
    client: AsyncClient,
) -> None:
    await _login(client)
    reference = await _reference(client)
    created = await _create(client, reference)
    archived = await _course_by_code(client, "CYB-OPS-14")

    own_prerequisite = await client.put(
        f"/api/v1/courses/{created['id']}/eligibility",
        json={
            "eligible_rank_ids": [reference["ranks"][0]["id"]],
            "eligible_corps_ids": [reference["corps"][0]["id"]],
            "prerequisites": [{"prerequisite_course_id": created["id"]}],
        },
    )
    assert own_prerequisite.status_code == 422
    assert "own prerequisite" in own_prerequisite.json()["detail"].lower()

    archived_payload = _payload(
        reference, code="TEST-OPS-104", legacy_number=104
    )
    archived_payload["eligibility"]["prerequisites"][0]["prerequisite_course_id"] = archived["id"]
    archived_response = await client.post("/api/v1/courses", json=archived_payload)
    assert archived_response.status_code == 422
    assert "archived" in archived_response.json()["detail"].lower()


async def test_pt3_21_officer_types_attach_to_personnel(client: AsyncClient) -> None:
    await _login(client)
    reference = await client.get("/api/v1/officers/reference")
    assert reference.status_code == 200, reference.text
    personnel_reference = reference.json()
    officer_types = _lookup(personnel_reference["officer_types"])
    ranks = _lookup(personnel_reference["ranks"])
    corps = _lookup(personnel_reference["corps"])
    assert {"REG", "REC", "DSSC", "SSC", "TERR", "CONV"} <= set(officer_types)

    response = await client.post(
        "/api/v1/officers",
        json={
            "service_number": "N/90001",
            "intake_number": "NA/DSSC/45",
            "first_name": "Legacy",
            "last_name": "Officer",
            "rank_id": ranks["CAPT"]["id"],
            "corps_id": corps["INF"]["id"],
            "officer_type_id": officer_types["DSSC"]["id"],
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["officer_type"]["code"] == "DSSC"

    csv_content = (
        "service_number,intake_number,first_name,last_name,rank,corps,officer_type\n"
        "N/90002,NA/DSSC/45,Imported,Officer,Captain,INF,Regular Combatant\n"
    )
    imported = await client.post(
        "/api/v1/officers/import",
        files={"file": ("officers.csv", csv_content.encode(), "text/csv")},
    )
    assert imported.status_code == 200, imported.text
    assert imported.json()["created"] == 1

    listing = await client.get("/api/v1/officers", params={"q": "N/90002"})
    summary = listing.json()["items"][0]
    assert summary["officer_type"]["code"] == "REG"


async def test_pt3_22_replace_eligibility_keeps_existing_prerequisite(
    client: AsyncClient,
) -> None:
    await _login(client)
    reference = await _reference(client)
    created = await _create(client, reference)
    eligibility = created["eligibility"]

    response = await client.put(
        f"/api/v1/courses/{created['id']}/eligibility",
        json={
            "eligible_rank_ids": [
                rank["id"] for rank in eligibility["eligible_ranks"]
            ],
            "eligible_corps_ids": [
                corps["id"] for corps in eligibility["eligible_corps"]
            ],
            "eligible_officer_type_ids": [],
            "min_time_in_rank_months": 18,
            "min_years_of_service": 4,
            "additional_requirements": "Updated clearance.",
            "prerequisites": [
                {"prerequisite_course_id": entry["prerequisite_course"]["id"]}
                for entry in eligibility["prerequisites"]
            ],
        },
    )

    assert response.status_code == 200, response.text
    updated = response.json()["eligibility"]
    assert updated["min_time_in_rank_months"] == 18
    assert updated["eligible_officer_types"] == []
    assert updated["prerequisites"][0]["prerequisite_course"]["code"] == "RC-BCT-01"
