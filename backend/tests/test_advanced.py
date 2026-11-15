"""Phase 12 acceptance tests: legacy OCR imports and career gap analysis.

Traceability:
PT-12.01 certificate parsing (course, date, grade, month-year fallback)
PT-12.02 OCR upload creates a draft without touching officer history
PT-12.03 confirmation writes the course record, audits, and clears warnings
PT-12.04 rejection leaves history untouched and records the reason
PT-12.05 duplicate uploads, repeated decisions, and upload guards
PT-12.06 OCR engine unavailable returns 503 with guidance
PT-12.07 gap analysis detects overdue officers and excludes completed,
         inactive, recent, and already-nominated personnel
PT-12.08 progression rulebook validation, auditing, and permissions
PT-12.09 bulk nomination partial success, caps, and audit
"""

from __future__ import annotations

import types
import uuid
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.clock import local_today
from app.models.audit import AuditLog
from app.models.courses import Course
from app.models.eligibility import OfficerCourseRecord
from app.models.personnel import Officer
from app.models.workflow import CourseNomination
from app.services.ocr import (
    OcrResult,
    OcrUnavailable,
    parse_certificate,
)
from tests.conftest import TEST_ADMIN_EMAIL, TEST_ADMIN_PASSWORD

JUSTIFICATION = "Mandatory rank course outstanding for more than 24 months."
CERTIFICATE_TEXT = """NIGERIAN ARMY
CERTIFICATE OF COMPLETION
This is to certify that Captain J. Adeyemi
has completed the Junior Staff Course 25
Date of completion: 14 June 2021
Grade: B"""


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #


async def _login(
    client: AsyncClient,
    email: str = TEST_ADMIN_EMAIL,
    password: str = TEST_ADMIN_PASSWORD,
) -> dict[str, Any]:
    response = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    assert response.status_code == 200, response.text
    return response.json()


async def _reference(client: AsyncClient) -> dict[str, Any]:
    response = await client.get("/api/v1/courses/reference")
    assert response.status_code == 200, response.text
    return response.json()


def _lookup(entries: list[dict[str, Any]], key: str = "code") -> dict[str, dict[str, Any]]:
    return {entry[key]: entry for entry in entries}


async def _create_course(
    client: AsyncClient,
    reference: dict[str, Any],
    *,
    code: str = "GAP-AC-900",
    legacy_number: int = 9900,
    rank_code: str = "CAPT",
    slots: int = 10,
) -> dict[str, Any]:
    categories = _lookup(reference["categories"])
    ranks = _lookup(reference["ranks"])
    corps = _lookup(reference["corps"])
    officer_types = _lookup(reference["officer_types"])
    prerequisite = _lookup(reference["prerequisite_courses"])["RC-BCT-01"]
    today = local_today()
    payload = {
        "code": code,
        "legacy_number": legacy_number,
        "title": f"Gap acceptance course {code}",
        "category_id": categories["SPECIALIST"]["id"],
        "organising_body": "Training and Doctrine Command (TRADOC)",
        "description": "A course created by the Phase 12 acceptance suite.",
        "nomination_open_date": (today - timedelta(days=10)).isoformat(),
        "nomination_close_date": (today + timedelta(days=10)).isoformat(),
        "start_date": (today + timedelta(days=20)).isoformat(),
        "end_date": (today + timedelta(days=110)).isoformat(),
        "slots": slots,
        "eligibility": {
            "eligible_rank_ids": [ranks[rank_code]["id"]],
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
            "budget_code": "TRADOC/GAP/2027",
            "remarks": "",
        },
        "materials": [],
    }
    response = await client.post("/api/v1/courses", json=payload)
    assert response.status_code == 201, response.text
    published = await client.post(f"/api/v1/courses/{response.json()['id']}/publish")
    assert published.status_code == 200, published.text
    return published.json()


async def _create_officer(
    client: AsyncClient,
    reference: dict[str, Any],
    *,
    service_number: str,
    last_name: str,
    intake_number: str = "NA/GAP/45",
    rank_code: str = "CAPT",
    promotion_date: str | None = None,
) -> dict[str, Any]:
    ranks = _lookup(reference["ranks"])
    corps = _lookup(reference["corps"])
    officer_types = _lookup(reference["officer_types"])
    payload = {
        "service_number": service_number,
        "intake_number": intake_number,
        "first_name": "Gap",
        "last_name": last_name,
        "rank_id": ranks[rank_code]["id"],
        "corps_id": corps["INF"]["id"],
        "officer_type_id": officer_types["REG"]["id"],
        "date_commissioned": "2010-01-01",
        "date_of_last_promotion": promotion_date or "2020-01-01",
    }
    response = await client.post("/api/v1/officers", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _months_ago(months: int) -> str:
    return (local_today() - timedelta(days=31 * months)).isoformat()


async def _add_course_record(
    factory: async_sessionmaker[AsyncSession],
    service_number: str,
    course_code: str = "RC-BCT-01",
) -> None:
    async with factory() as session:
        officer = await session.scalar(
            select(Officer).where(Officer.service_number == service_number)
        )
        course = await session.scalar(select(Course).where(Course.code == course_code))
        assert officer is not None and course is not None
        session.add(
            OfficerCourseRecord(
                officer_id=officer.id,
                course_id=course.id,
                status="completed",
                completion_date=date(2019, 6, 1),
                remarks="",
            )
        )
        await session.commit()


async def _replace_rules(
    client: AsyncClient, rules: list[dict[str, Any]]
) -> dict[str, Any]:
    response = await client.put("/api/v1/gaps/rules", json={"rules": rules})
    assert response.status_code == 200, response.text
    return response.json()


async def _upload_certificate(
    client: AsyncClient,
    officer_id: str,
    *,
    filename: str = "certificate.png",
    content_type: str = "image/png",
    content: bytes = b"\x89PNG\r\n\x1a\nlegacy",
):
    return await client.post(
        f"/api/v1/legacy-documents/officers/{officer_id}",
        files={"file": (filename, content, content_type)},
    )


def _fake_ocr(text: str = CERTIFICATE_TEXT) -> Callable[..., OcrResult]:
    def _extract(content: bytes, *, content_type: str) -> OcrResult:
        assert content and content_type.startswith("image/")
        return OcrResult(text=text, engine="tesseract", confidence=87.5)

    return _extract


# --------------------------------------------------------------------------- #
# PT-12.01 certificate parsing
# --------------------------------------------------------------------------- #


def test_pt12_01_parse_certificate_matches_catalogue_course() -> None:
    courses = [
        types.SimpleNamespace(
            id=uuid.UUID("11111111-1111-1111-1111-111111111111"),
            code="JSC-06",
            title="Junior Staff Course",
        ),
        types.SimpleNamespace(
            id=uuid.UUID("22222222-2222-2222-2222-222222222222"),
            code="SSC-07",
            title="Senior Staff Course",
        ),
    ]
    parsed = parse_certificate(CERTIFICATE_TEXT, courses)

    assert parsed.matched_course_code == "JSC-06"
    assert parsed.matched_course_id == uuid.UUID("11111111-1111-1111-1111-111111111111")
    assert parsed.completion_date == date(2021, 6, 14)
    assert parsed.grade == "B"
    assert parsed.match_confidence >= 0.9
    assert parsed.warnings == ()


def test_pt12_01_parse_certificate_flags_partial_date_and_unknown_course() -> None:
    parsed = parse_certificate("ADVANCED SIGNALS COURSE\nAwarded in March 2019", [])

    assert parsed.matched_course_id is None
    assert parsed.completion_date == date(2019, 3, 1)
    assert any("month and year" in warning for warning in parsed.warnings)
    assert any("No course" in warning for warning in parsed.warnings)


# --------------------------------------------------------------------------- #
# PT-12.02 / 12.03 / 12.04 upload, confirm, reject
# --------------------------------------------------------------------------- #


async def test_pt12_02_upload_creates_draft_without_touching_history(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _login(client)
    reference = await _reference(client)
    officer = await _create_officer(
        client, reference, service_number="NA/GAP/900", last_name="Draft"
    )
    monkeypatch.setattr("app.services.legacy.extract_text", _fake_ocr())

    response = await _upload_certificate(client, officer["id"])

    assert response.status_code == 201, response.text
    document = response.json()
    assert document["status"] == "pending_review"
    assert document["matched_course"]["code"] == "JSC-06"
    assert document["parsed_completion_date"] == "2021-06-14"
    assert document["parsed_grade"] == "B"
    assert document["draft_warnings"] == []
    assert document["confirmed_record_id"] is None
    assert document["raw_text"].startswith("NIGERIAN ARMY")

    async with seeded_factory() as session:
        records = (
            await session.scalars(
                select(OfficerCourseRecord).where(
                    OfficerCourseRecord.officer_id == uuid.UUID(officer["id"])
                )
            )
        ).all()
    assert records == []


async def test_pt12_03_confirm_writes_history_and_audits(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _login(client)
    reference = await _reference(client)
    officer = await _create_officer(
        client, reference, service_number="NA/GAP/901", last_name="Confirm"
    )
    monkeypatch.setattr("app.services.legacy.extract_text", _fake_ocr())
    uploaded = (await _upload_certificate(client, officer["id"])).json()

    response = await client.post(
        f"/api/v1/legacy-documents/{uploaded['id']}/confirm",
        json={
            "completion_date": "2021-06-14",
            "grade": "A",
            "remarks": "Verified against the original certificate.",
            "review_notes": "Seen and verified.",
        },
    )

    assert response.status_code == 200, response.text
    confirmed = response.json()
    assert confirmed["status"] == "confirmed"
    assert confirmed["parsed_grade"] == "A"
    assert confirmed["confirmed_record_id"] is not None

    async with seeded_factory() as session:
        record = await session.get(
            OfficerCourseRecord, uuid.UUID(confirmed["confirmed_record_id"])
        )
        actions = set(
            (
                await session.scalars(
                    select(AuditLog.action_type).where(
                        AuditLog.action_type.in_(
                            [
                                "officer.legacy_document_uploaded",
                                "officer.legacy_document_confirmed",
                            ]
                        )
                    )
                )
            ).all()
        )
    assert record is not None
    assert record.status == "completed"
    assert record.completion_date == date(2021, 6, 14)
    assert record.grade == "A"
    assert actions == {
        "officer.legacy_document_uploaded",
        "officer.legacy_document_confirmed",
    }


async def test_pt12_04_reject_preserves_history(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _login(client)
    reference = await _reference(client)
    officer = await _create_officer(
        client, reference, service_number="NA/GAP/902", last_name="Reject"
    )
    monkeypatch.setattr("app.services.legacy.extract_text", _fake_ocr())
    uploaded = (await _upload_certificate(client, officer["id"])).json()

    response = await client.post(
        f"/api/v1/legacy-documents/{uploaded['id']}/reject",
        json={"review_notes": "Illegible scan; request a certified copy."},
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "rejected"

    async with seeded_factory() as session:
        records = (
            await session.scalars(
                select(OfficerCourseRecord).where(
                    OfficerCourseRecord.officer_id == uuid.UUID(officer["id"])
                )
            )
        ).all()
        rejected = await session.scalar(
            select(AuditLog).where(
                AuditLog.action_type == "officer.legacy_document_rejected"
            )
        )
    assert records == []
    assert rejected is not None


# --------------------------------------------------------------------------- #
# PT-12.05 / 12.06 upload guards and OCR availability
# --------------------------------------------------------------------------- #


async def test_pt12_05_upload_guards_and_duplicate_detection(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _login(client)
    reference = await _reference(client)
    officer = await _create_officer(
        client, reference, service_number="NA/GAP/903", last_name="Guard"
    )
    monkeypatch.setattr("app.services.legacy.extract_text", _fake_ocr())

    wrong_extension = await _upload_certificate(
        client, officer["id"], filename="certificate.pdf", content_type="application/pdf"
    )
    assert wrong_extension.status_code == 415

    wrong_type = await _upload_certificate(
        client, officer["id"], content_type="application/pdf"
    )
    assert wrong_type.status_code == 415

    first = await _upload_certificate(client, officer["id"])
    assert first.status_code == 201, first.text

    duplicate = await _upload_certificate(client, officer["id"])
    assert duplicate.status_code == 409

    confirm = await client.post(
        f"/api/v1/legacy-documents/{first.json()['id']}/confirm",
        json={"completion_date": "2021-06-14"},
    )
    assert confirm.status_code == 200, confirm.text

    repeated = await client.post(
        f"/api/v1/legacy-documents/{first.json()['id']}/confirm",
        json={"completion_date": "2021-06-14"},
    )
    assert repeated.status_code == 409


async def test_pt12_05_oversized_upload_is_rejected(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _login(client)
    reference = await _reference(client)
    officer = await _create_officer(
        client, reference, service_number="NA/GAP/904", last_name="Large"
    )
    monkeypatch.setattr("app.services.legacy.extract_text", _fake_ocr())
    monkeypatch.setattr(
        "app.api.v1.legacy.get_settings",
        lambda: types.SimpleNamespace(ocr_max_upload_bytes=8, ocr_max_upload_mb=1),
    )

    response = await _upload_certificate(client, officer["id"], content=b"x" * 32)

    assert response.status_code == 413


async def test_pt12_06_ocr_unavailable_returns_503(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _login(client)
    reference = await _reference(client)
    officer = await _create_officer(
        client, reference, service_number="NA/GAP/905", last_name="Unavailable"
    )

    def _unavailable(content: bytes, *, content_type: str) -> OcrResult:
        raise OcrUnavailable("Tesseract OCR is not installed or not on PATH.")

    monkeypatch.setattr("app.services.legacy.extract_text", _unavailable)

    response = await _upload_certificate(client, officer["id"])

    assert response.status_code == 503
    assert "Tesseract" in response.json()["detail"]


# --------------------------------------------------------------------------- #
# PT-12.07 gap analysis
# --------------------------------------------------------------------------- #


async def _gap_scenario(
    client: AsyncClient,
    factory: async_sessionmaker[AsyncSession],
    reference: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    course = await _create_course(
        client, reference, code="GAP-AC-901", legacy_number=9901
    )
    ranks = _lookup(reference["ranks"])
    await _replace_rules(
        client,
        [
            {
                "rank_id": ranks["CAPT"]["id"],
                "course_id": course["id"],
                "max_time_in_rank_months": 12,
                "title": "Junior Staff Course before substantive Major",
                "rationale": "Mandatory within 12 months of promotion.",
            }
        ],
    )

    officers = {
        "overdue": await _create_officer(
            client,
            reference,
            service_number="NA/GAP/001",
            last_name="Overdue",
            promotion_date=_months_ago(26),
        ),
        "completed": await _create_officer(
            client,
            reference,
            service_number="NA/GAP/002",
            last_name="Completed",
            promotion_date=_months_ago(26),
        ),
        "recent": await _create_officer(
            client,
            reference,
            service_number="NA/GAP/003",
            last_name="Recent",
            promotion_date=_months_ago(2),
            intake_number="NA/GAP/46",
        ),
        "inactive": await _create_officer(
            client,
            reference,
            service_number="NA/GAP/004",
            last_name="Inactive",
            promotion_date=_months_ago(26),
        ),
        "nominated": await _create_officer(
            client,
            reference,
            service_number="NA/GAP/005",
            last_name="Nominated",
            promotion_date=_months_ago(26),
            intake_number="NA/GAP/47",
        ),
    }
    async with factory() as session:
        completed_officer = await session.scalar(
            select(Officer).where(Officer.service_number == "NA/GAP/002")
        )
        nominated_officer = await session.scalar(
            select(Officer).where(Officer.service_number == "NA/GAP/005")
        )
        assert completed_officer is not None and nominated_officer is not None
        session.add(
            OfficerCourseRecord(
                officer_id=completed_officer.id,
                course_id=uuid.UUID(course["id"]),
                status="completed",
                completion_date=date(2022, 3, 1),
                remarks="",
            )
        )
        session.add(
            CourseNomination(
                course_id=uuid.UUID(course["id"]),
                officer_id=nominated_officer.id,
                status="submitted",
                justification=JUSTIFICATION,
                eligibility_category="eligible",
                eligibility_reason="Eligible for the course.",
            )
        )
        await session.commit()

    archived = await client.delete(f"/api/v1/officers/{officers['inactive']['id']}")
    assert archived.status_code == 204, archived.text
    return course, officers


async def test_pt12_07_gap_analysis_detects_only_overdue_officers(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _gap_scenario(client, seeded_factory, reference)

    response = await client.get("/api/v1/gaps/analysis")

    assert response.status_code == 200, response.text
    payload = response.json()
    service_numbers = [item["officer"]["service_number"] for item in payload["items"]]
    assert service_numbers == ["NA/GAP/001"]
    assert payload["total"] == 1
    assert payload["overdue_officers"] == 1
    item = payload["items"][0]
    assert item["course"]["code"] == course["code"]
    assert item["months_in_rank"] >= 12
    assert item["months_overdue"] >= 12
    assert item["cohort_label"] == "Captain · Intake NA/GAP/45"
    assert payload["by_rank"][0]["rank_title"] == "Captain"
    assert payload["by_rank"][0]["officers"] == 1
    assert payload["by_course"][0]["course_code"] == course["code"]
    assert payload["cohorts"][0]["intake_number"] == "NA/GAP/45"

    filtered = await client.get(
        "/api/v1/gaps/analysis", params={"q": "NA/GAP/002"}
    )
    assert filtered.json()["items"] == []

    too_overdue = await client.get(
        "/api/v1/gaps/analysis", params={"min_months_overdue": 100}
    )
    assert too_overdue.json()["items"] == []

    by_rank = await client.get(
        "/api/v1/gaps/analysis",
        params={"rank_id": reference["ranks"][0]["id"]},
    )
    assert by_rank.status_code == 200
    assert all(
        item["officer"]["rank"]["code"] != "CAPT"
        for item in by_rank.json()["items"]
    )
    assert officers["overdue"]["id"] not in [
        item["officer"]["id"] for item in by_rank.json()["items"]
    ]


# --------------------------------------------------------------------------- #
# PT-12.08 rulebook validation and permissions
# --------------------------------------------------------------------------- #


async def test_pt12_08_rulebook_validation_and_permissions(
    client: AsyncClient,
    make_user: Callable[..., Any],
) -> None:
    await _login(client)
    reference = await _reference(client)
    course = await _create_course(
        client, reference, code="GAP-AC-902", legacy_number=9902
    )
    ranks = _lookup(reference["ranks"])
    rule = {
        "rank_id": ranks["CAPT"]["id"],
        "course_id": course["id"],
        "max_time_in_rank_months": 24,
        "title": "Staff course before promotion",
        "rationale": "Command policy.",
    }
    await _replace_rules(client, [rule])

    listing = await client.get("/api/v1/gaps/rules")
    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["rank_code"] == "CAPT"
    assert listing.json()["items"][0]["course_code"] == course["code"]

    duplicate = await client.put(
        "/api/v1/gaps/rules", json={"rules": [rule, rule]}
    )
    assert duplicate.status_code == 422

    unknown_rank = await client.put(
        "/api/v1/gaps/rules",
        json={"rules": [{**rule, "rank_id": str(uuid.uuid4())}]},
    )
    assert unknown_rank.status_code == 422

    bad_window = await client.put(
        "/api/v1/gaps/rules",
        json={"rules": [{**rule, "max_time_in_rank_months": 0}]},
    )
    assert bad_window.status_code == 422

    await make_user(
        email="gap.reader@ocms.example.com", password="ReaderPass@2026", role_code="read_only"
    )
    await client.post("/api/v1/auth/logout")
    await _login(client, "gap.reader@ocms.example.com", "ReaderPass@2026")
    assert (await client.get("/api/v1/gaps/analysis")).status_code == 200
    denied = await client.put("/api/v1/gaps/rules", json={"rules": []})
    assert denied.status_code == 403


async def test_pt12_08_officer_role_cannot_bulk_nominate(
    client: AsyncClient,
    make_user: Callable[..., Any],
) -> None:
    await _login(client)
    reference = await _reference(client)
    course = await _create_course(
        client, reference, code="GAP-AC-903", legacy_number=9903
    )
    await make_user(
        email="gap.officer@ocms.example.com", password="OfficerPass@2026", role_code="officer"
    )
    await client.post("/api/v1/auth/logout")
    await _login(client, "gap.officer@ocms.example.com", "OfficerPass@2026")

    response = await client.post(
        "/api/v1/gaps/nominate",
        json={
            "course_id": course["id"],
            "officer_ids": [str(uuid.uuid4())],
            "justification": JUSTIFICATION,
        },
    )
    assert response.status_code == 403


# --------------------------------------------------------------------------- #
# PT-12.09 bulk nomination
# --------------------------------------------------------------------------- #


async def test_pt12_09_bulk_nomination_partial_success_and_audit(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _login(client)
    reference = await _reference(client)
    course = await _create_course(
        client, reference, code="GAP-AC-904", legacy_number=9904
    )
    first = await _create_officer(
        client, reference, service_number="NA/GAP/010", last_name="First"
    )
    second = await _create_officer(
        client, reference, service_number="NA/GAP/011", last_name="Second"
    )
    archived = await _create_officer(
        client, reference, service_number="NA/GAP/012", last_name="Archived"
    )
    await _add_course_record(seeded_factory, "NA/GAP/010")
    await _add_course_record(seeded_factory, "NA/GAP/011")
    await _add_course_record(seeded_factory, "NA/GAP/012")
    run = await client.post(f"/api/v1/courses/{course['id']}/eligibility/run")
    assert run.status_code == 200, run.text
    assert (await client.delete(f"/api/v1/officers/{archived['id']}")).status_code == 204

    response = await client.post(
        "/api/v1/gaps/nominate",
        json={
            "course_id": course["id"],
            "officer_ids": [first["id"], second["id"], archived["id"]],
            "justification": JUSTIFICATION,
            "submit": False,
        },
    )

    assert response.status_code == 201, response.text
    result = response.json()
    assert result["requested"] == 3
    assert result["nominated"] == 2
    assert result["failed"] == 1
    outcomes = {item["officer_id"]: item for item in result["results"]}
    assert outcomes[first["id"]]["nominated"] is True
    assert outcomes[second["id"]]["nominated"] is True
    assert outcomes[archived["id"]]["nominated"] is False
    assert "Inactive" in outcomes[archived["id"]]["reason"]

    async with seeded_factory() as session:
        nominations = (
            await session.scalars(
                select(CourseNomination).where(
                    CourseNomination.course_id == uuid.UUID(course["id"])
                )
            )
        ).all()
        bulk_audit = await session.scalar(
            select(AuditLog).where(AuditLog.action_type == "nomination.bulk_created")
        )
    assert len(nominations) == 2
    assert bulk_audit is not None

    duplicate = await client.post(
        "/api/v1/gaps/nominate",
        json={
            "course_id": course["id"],
            "officer_ids": [first["id"], first["id"]],
            "justification": JUSTIFICATION,
        },
    )
    assert duplicate.status_code == 422

    oversized = await client.post(
        "/api/v1/gaps/nominate",
        json={
            "course_id": course["id"],
            "officer_ids": [str(uuid.uuid4()) for _ in range(101)],
            "justification": JUSTIFICATION,
        },
    )
    assert oversized.status_code == 422
