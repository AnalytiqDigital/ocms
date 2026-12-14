"""Phase 2 personnel API tests (PT-2 series).

Each test maps to a traceable Phase 2 acceptance criterion:
PT-2.01 create with initial history, PT-2.02 uniqueness, PT-2.03 reference
integrity, PT-2.04 search/filter, PT-2.05 pagination, PT-2.06 promotions,
PT-2.07 postings, PT-2.08 archival, PT-2.09 permissions, PT-2.10 CSV import,
PT-2.11 CSV header validation, PT-2.12 authentication, PT-2.13 upload format,
PT-2.18 required searchable intake number.
"""

from collections.abc import Callable
from datetime import date, timedelta
from typing import Any
from uuid import UUID

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.eligibility import OfficerCourseRecord
from app.models.personnel import Officer, PostingHistory, PromotionHistory
from tests.conftest import TEST_ADMIN_EMAIL, TEST_ADMIN_PASSWORD

TODAY = date.today()


async def _login(
    client: AsyncClient,
    email: str = TEST_ADMIN_EMAIL,
    password: str = TEST_ADMIN_PASSWORD,
) -> None:
    response = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text


async def _reference(client: AsyncClient) -> dict[str, Any]:
    response = await client.get("/api/v1/officers/reference")
    assert response.status_code == 200, response.text
    return response.json()


def _lookup(entries: list[dict[str, Any]], key: str = "code") -> dict[str, dict[str, Any]]:
    return {entry[key]: entry for entry in entries}


def _payload(
    reference: dict[str, Any],
    *,
    service_number: str = "N/10001",
    intake_number: str = "NA/DSSC/45",
    first_name: str = "Adeyemi",
    last_name: str = "Okafor",
    rank: str = "CAPT",
    corps: str = "INF",
    unit: str = "1DIV",
    email: str = "adeyemi.okafor@army.example.ng",
) -> dict[str, Any]:
    ranks = _lookup(reference["ranks"])
    corps_by_code = _lookup(reference["corps"])
    units = _lookup(reference["units"])
    return {
        "service_number": service_number,
        "intake_number": intake_number,
        "first_name": first_name,
        "middle_name": "Oluwaseun",
        "last_name": last_name,
        "email": email,
        "phone": "+2348030000001",
        "gender": "male",
        "date_of_birth": "1988-04-12",
        "state_of_origin": "Lagos",
        "rank_id": ranks[rank]["id"],
        "corps_id": corps_by_code[corps]["id"],
        "unit_id": units[unit]["id"],
        "current_appointment": "Commanding Officer, Support Battalion",
        "date_commissioned": "2010-09-15",
        "date_of_last_promotion": "2022-01-01",
        "qualifications": [
            {
                "qualification": "BSc",
                "field_of_study": "Computer Science",
                "institution": "Nigerian Defence Academy",
                "year_obtained": 2009,
                "grade": "Second Class Upper",
            }
        ],
    }


async def _create(
    client: AsyncClient, reference: dict[str, Any], **overrides: Any
) -> dict[str, Any]:
    payload = _payload(reference, **overrides)
    response = await client.post("/api/v1/officers", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def test_pt2_01_create_officer_with_initial_history(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)

    officer = await _create(client, reference)

    assert officer["service_number"] == "N/10001"
    assert officer["intake_number"] == "NA/DSSC/45"
    assert officer["full_name"] == "Adeyemi Oluwaseun Okafor"
    assert officer["rank"]["code"] == "CAPT"
    assert officer["corps"]["code"] == "INF"
    assert officer["unit"]["code"] == "1DIV"
    assert officer["is_active"] is True
    assert len(officer["rank_history"]) == 1
    assert officer["rank_history"][0]["rank"]["code"] == "CAPT"
    assert officer["rank_history"][0]["effective_date"] == "2010-09-15"
    assert len(officer["posting_history"]) == 1
    assert officer["posting_history"][0]["unit"]["code"] == "1DIV"
    assert officer["posting_history"][0]["end_date"] is None
    assert len(officer["qualifications"]) == 1
    assert officer["qualifications"][0]["year_obtained"] == 2009


async def test_onboarding_records_prior_courses_eligible_for_corps(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _login(client)
    reference = await _reference(client)
    corps_id = _lookup(reference["corps"])["INF"]["id"]
    response = await client.get(
        "/api/v1/courses", params={"page": 1, "page_size": 100}
    )
    assert response.status_code == 200, response.text
    course = next(
        item
        for item in response.json()["items"]
        if any(
            eligible_corps["id"] == corps_id
            for eligible_corps in item["eligibility"]["eligible_corps"]
        )
    )

    payload = _payload(
        reference,
        service_number="N/81001",
        email="prior.course@army.example.ng",
    )
    payload["prior_completed_courses"] = [
        {
            "course_id": course["id"],
            "completion_date": "2020-06-30",
            "grade": "Pass",
        }
    ]
    created = await client.post("/api/v1/officers", json=payload)
    assert created.status_code == 201, created.text

    async with seeded_factory() as session:
        record = await session.scalar(
            select(OfficerCourseRecord).where(
                OfficerCourseRecord.officer_id == UUID(created.json()["id"]),
                OfficerCourseRecord.course_id == UUID(course["id"]),
            )
        )

    assert record is not None
    assert record.status == "completed"
    assert record.source == "onboarding"
    assert record.completion_date == date(2020, 6, 30)
    assert record.grade == "Pass"


async def test_onboarding_rejects_prior_courses_for_another_corps(
    client: AsyncClient,
) -> None:
    await _login(client)
    reference = await _reference(client)
    corps_id = _lookup(reference["corps"])["INF"]["id"]
    response = await client.get(
        "/api/v1/courses", params={"page": 1, "page_size": 100}
    )
    assert response.status_code == 200, response.text
    course = next(
        item
        for item in response.json()["items"]
        if not any(
            eligible_corps["id"] == corps_id
            for eligible_corps in item["eligibility"]["eligible_corps"]
        )
    )

    payload = _payload(
        reference,
        service_number="N/81002",
        email="wrong.corps.course@army.example.ng",
    )
    payload["prior_completed_courses"] = [
        {
            "course_id": course["id"],
            "completion_date": "2020-06-30",
        }
    ]
    created = await client.post("/api/v1/officers", json=payload)

    assert created.status_code == 422
    assert "eligible for the selected corps" in created.json()["detail"].lower()


async def test_pt2_02_duplicate_service_number_is_rejected(
    client: AsyncClient,
) -> None:
    await _login(client)
    reference = await _reference(client)
    await _create(client, reference)

    duplicate = await client.post(
        "/api/v1/officers", json=_payload(reference, email="other@example.ng")
    )

    assert duplicate.status_code == 409
    assert "service number" in duplicate.json()["detail"].lower()


async def test_pt2_03_unknown_reference_is_rejected(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)
    payload = _payload(reference)
    payload["rank_id"] = "00000000-0000-0000-0000-000000000000"

    response = await client.post("/api/v1/officers", json=payload)

    assert response.status_code == 422
    assert "rank" in response.json()["detail"].lower()


async def test_pt2_04_search_and_filters(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)
    await _create(client, reference)
    await _create(
        client,
        reference,
        service_number="N/10002",
        first_name="Chinedu",
        last_name="Eze",
        rank="MAJ",
        corps="SIG",
        unit="2DIV",
        email="chinedu.eze@army.example.ng",
    )
    await _create(
        client,
        reference,
        service_number="N/10003",
        first_name="Fatima",
        last_name="Bello",
        rank="LTCOL",
        corps="MED",
        unit="3DIV",
        email="fatima.bello@army.example.ng",
    )

    by_number = await client.get("/api/v1/officers", params={"q": "10002"})
    assert by_number.status_code == 200
    assert [item["service_number"] for item in by_number.json()["items"]] == ["N/10002"]

    by_name = await client.get("/api/v1/officers", params={"q": "fatima"})
    assert [item["service_number"] for item in by_name.json()["items"]] == ["N/10003"]

    by_full_name = await client.get("/api/v1/officers", params={"q": "Adeyemi Okafor"})
    assert [item["service_number"] for item in by_full_name.json()["items"]] == ["N/10001"]

    ranks = _lookup(reference["ranks"])
    by_rank = await client.get("/api/v1/officers", params={"rank_id": ranks["MAJ"]["id"]})
    assert [item["service_number"] for item in by_rank.json()["items"]] == ["N/10002"]

    corps = _lookup(reference["corps"])
    by_corps = await client.get("/api/v1/officers", params={"corps_id": corps["MED"]["id"]})
    assert [item["service_number"] for item in by_corps.json()["items"]] == ["N/10003"]

    units = _lookup(reference["units"])
    by_unit = await client.get("/api/v1/officers", params={"unit_id": units["2DIV"]["id"]})
    assert [item["service_number"] for item in by_unit.json()["items"]] == ["N/10002"]

    archived = await client.delete(f"/api/v1/officers/{by_number.json()['items'][0]['id']}")
    assert archived.status_code == 204
    active_only = await client.get("/api/v1/officers", params={"is_active": "true"})
    assert active_only.json()["total"] == 2
    archived_only = await client.get("/api/v1/officers", params={"is_active": "false"})
    assert [item["service_number"] for item in archived_only.json()["items"]] == ["N/10002"]


async def test_pt2_05_pagination_metadata(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)
    for index in range(3):
        await _create(
            client,
            reference,
            service_number=f"N/3000{index}",
            email=f"paginate{index}@army.example.ng",
        )

    first = await client.get("/api/v1/officers", params={"page": 1, "page_size": 2})
    second = await client.get("/api/v1/officers", params={"page": 2, "page_size": 2})

    assert first.json()["total"] == 3
    assert first.json()["pages"] == 2
    assert len(first.json()["items"]) == 2
    assert len(second.json()["items"]) == 1


async def test_pt2_06_rank_change_preserves_career_history(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _login(client)
    reference = await _reference(client)
    created = await _create(client, reference)
    ranks = _lookup(reference["ranks"])

    response = await client.patch(
        f"/api/v1/officers/{created['id']}",
        json={
            "rank_id": ranks["MAJ"]["id"],
            "effective_date": "2024-03-01",
            "promotion_type": "substantive",
            "promotion_authority": "Army Council",
        },
    )

    assert response.status_code == 200, response.text
    officer = response.json()
    assert officer["rank"]["code"] == "MAJ"
    assert officer["date_of_last_promotion"] == "2024-03-01"
    assert [entry["rank"]["code"] for entry in officer["rank_history"]] == [
        "MAJ",
        "CAPT",
    ]
    assert len(officer["promotion_history"]) == 1
    promotion = officer["promotion_history"][0]
    assert promotion["from_rank"]["code"] == "CAPT"
    assert promotion["to_rank"]["code"] == "MAJ"
    assert promotion["authority"] == "Army Council"

    async with seeded_factory() as session:
        assert await session.scalar(select(func.count()).select_from(Officer)) == 1
        assert await session.scalar(select(func.count()).select_from(PromotionHistory)) == 1
        stored = await session.scalar(select(Officer))
        assert stored is not None
        assert stored.full_name == "Adeyemi Oluwaseun Okafor"


async def test_pt2_07_posting_change_closes_previous_record(
    client: AsyncClient,
) -> None:
    await _login(client)
    reference = await _reference(client)
    created = await _create(client, reference)
    units = _lookup(reference["units"])

    response = await client.patch(
        f"/api/v1/officers/{created['id']}",
        json={
            "unit_id": units["2DIV"]["id"],
            "current_appointment": "Staff Officer, Operations",
            "effective_date": "2025-06-01",
        },
    )

    assert response.status_code == 200, response.text
    officer = response.json()
    assert officer["unit"]["code"] == "2DIV"
    assert officer["current_appointment"] == "Staff Officer, Operations"
    assert len(officer["posting_history"]) == 2
    current, previous = officer["posting_history"]
    assert previous["unit"]["code"] == "1DIV"
    assert previous["appointment"] == "Commanding Officer, Support Battalion"
    assert previous["end_date"] == "2025-06-01"
    assert current["unit"]["code"] == "2DIV"
    assert current["end_date"] is None

    unchanged = await client.patch(
        f"/api/v1/officers/{created['id']}",
        json={"first_name": "Adeyemi"},
    )
    assert len(unchanged.json()["posting_history"]) == 2


async def test_pt2_08_archive_keeps_record_and_history(client: AsyncClient) -> None:
    await _login(client)
    reference = await _reference(client)
    created = await _create(client, reference)

    deleted = await client.delete(f"/api/v1/officers/{created['id']}")
    assert deleted.status_code == 204

    detail = await client.get(f"/api/v1/officers/{created['id']}")
    assert detail.status_code == 200
    officer = detail.json()
    assert officer["is_active"] is False
    assert officer["deactivated_at"] is not None
    assert len(officer["rank_history"]) == 1
    assert len(officer["posting_history"]) == 1
    assert officer["posting_history"][0]["end_date"] == TODAY.isoformat()


async def test_pt2_09_read_only_can_read_but_not_write(
    client: AsyncClient,
    make_user: Callable[..., object],
) -> None:
    await _login(client)
    reference = await _reference(client)
    await _create(client, reference)

    await make_user(
        email="auditor@ocms.example.com",
        password="Auditor@2026",
        role_code="read_only",
    )
    await _login(client, "auditor@ocms.example.com", "Auditor@2026")

    listing = await client.get("/api/v1/officers")
    assert listing.status_code == 200
    assert listing.json()["total"] == 1

    create = await client.post(
        "/api/v1/officers",
        json=_payload(reference, service_number="N/40001", email="blocked@example.ng"),
    )
    assert create.status_code == 403
    upload = await client.post(
        "/api/v1/officers/import",
        files={"file": ("officers.csv", b"service_number,first_name\n", "text/csv")},
    )
    assert upload.status_code == 403

    await make_user(
        email="plain-officer@ocms.example.com",
        password="Officer@2026",
        role_code="officer",
    )
    await _login(client, "plain-officer@ocms.example.com", "Officer@2026")
    forbidden = await client.get("/api/v1/officers")
    assert forbidden.status_code == 403


async def test_pt2_10_csv_import_reports_valid_and_invalid_rows(
    client: AsyncClient,
) -> None:
    await _login(client)
    reference = await _reference(client)
    units = _lookup(reference["units"])
    await _create(client, reference)
    csv_content = (
        "service_number,intake_number,first_name,middle_name,last_name,rank,corps,unit,"
        "current_appointment,email,gender,date_of_birth,state_of_origin,"
        "date_commissioned\n"
        "N/20001,NA/DSSC/45,Chinedu,,Eze,Captain,INF,1 Division,Staff Officer,"
        "chinedu.eze@army.example.ng,male,1990-02-02,Enugu,2012-09-15\n"
        "N/10001,NA/DSSC/44,Duplicate,Row,Okafor,Major,Infantry,2 Division,,"
        "duplicate@army.example.ng,female,1991-01-01,Kano,2013-09-15\n"
        "N/20003,NA/DSSC/45,Bad,Rank,Officer,Admiral,INF,1 Division,,"
        "bad.rank@army.example.ng,male,1990-01-01,Oyo,2011-09-15\n"
    )

    response = await client.post(
        "/api/v1/officers/import",
        files={"file": ("officers.csv", csv_content.encode(), "text/csv")},
    )

    assert response.status_code == 200, response.text
    result = response.json()
    assert result["total_rows"] == 3
    assert result["created"] == 1
    assert result["failed"] == 2
    assert {error["row"] for error in result["errors"]} == {3, 4}

    imported = await client.get("/api/v1/officers", params={"q": "N/20001"})
    assert imported.json()["total"] == 1
    officer = imported.json()["items"][0]
    assert officer["rank"]["code"] == "CAPT"
    assert officer["intake_number"] == "NA/DSSC/45"
    assert officer["unit"]["id"] == units["1DIV"]["id"]

    detail = await client.get(f"/api/v1/officers/{officer['id']}")
    assert len(detail.json()["rank_history"]) == 1
    assert detail.json()["posting_history"][0]["unit"]["code"] == "1DIV"


async def test_pt2_11_csv_requires_mandatory_headers(client: AsyncClient) -> None:
    await _login(client)

    response = await client.post(
        "/api/v1/officers/import",
        files={"file": ("officers.csv", b"service_number,first_name\nN/1,Test\n", "text/csv")},
    )

    assert response.status_code == 422
    assert "required columns" in response.json()["detail"].lower()


async def test_pt2_12_personnel_requires_authentication(client: AsyncClient) -> None:
    response = await client.get("/api/v1/officers")

    assert response.status_code == 401


async def test_pt2_13_import_rejects_non_csv_uploads(client: AsyncClient) -> None:
    await _login(client)

    response = await client.post(
        "/api/v1/officers/import",
        files={"file": ("officers.txt", b"service_number\n", "text/plain")},
    )

    assert response.status_code == 415


async def test_pt2_14_unknown_officer_returns_not_found(client: AsyncClient) -> None:
    await _login(client)

    response = await client.get("/api/v1/officers/00000000-0000-0000-0000-000000000000")

    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


async def test_pt2_15_template_download(client: AsyncClient) -> None:
    await _login(client)

    response = await client.get("/api/v1/officers/import/template")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "service_number" in response.text
    assert "rank" in response.text


async def test_pt2_16_effective_date_cannot_precede_commission(
    client: AsyncClient,
) -> None:
    await _login(client)
    reference = await _reference(client)
    created = await _create(client, reference)
    ranks = _lookup(reference["ranks"])

    response = await client.patch(
        f"/api/v1/officers/{created['id']}",
        json={
            "rank_id": ranks["MAJ"]["id"],
            "effective_date": (TODAY - timedelta(days=365 * 20)).isoformat(),
        },
    )

    assert response.status_code == 422
    assert "commissioning" in response.json()["detail"].lower()


async def test_pt2_17_posting_history_rows_are_persisted(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _login(client)
    reference = await _reference(client)
    created = await _create(client, reference)
    units = _lookup(reference["units"])
    await client.patch(
        f"/api/v1/officers/{created['id']}",
        json={"unit_id": units["2DIV"]["id"], "effective_date": "2025-06-01"},
    )

    async with seeded_factory() as session:
        rows = (
            await session.scalars(select(PostingHistory).order_by(PostingHistory.start_date))
        ).all()
    assert len(rows) == 2
    assert rows[0].end_date == date(2025, 6, 1)
    assert rows[1].end_date is None


async def test_pt2_18_intake_number_is_required_and_searchable(
    client: AsyncClient,
) -> None:
    await _login(client)
    reference = await _reference(client)

    missing = _payload(reference)
    del missing["intake_number"]
    rejected = await client.post("/api/v1/officers", json=missing)
    assert rejected.status_code == 422
    assert any(
        "intake_number" in str(entry.get("loc", ""))
        for entry in rejected.json()["detail"]
    )

    created = await _create(client, reference, intake_number="na/dssc/46")
    assert created["intake_number"] == "NA/DSSC/46"

    search = await client.get("/api/v1/officers", params={"q": "DSSC/46"})
    assert search.status_code == 200
    assert search.json()["total"] == 1
    assert search.json()["items"][0]["id"] == created["id"]
