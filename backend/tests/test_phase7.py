"""Phase 7 acceptance tests: audit logging, analytics, and exports.

Traceability:
PT-7.02 manual nomination overrides and officer promotions write immutable
        system activity entries with actor, target, and justification.
PT-7.03 the audit endpoint is chronological, searchable, filterable, paginated,
        and restricted to ``audit:read`` holders.
PT-7.04 analytical endpoints report active officers by rank and corps and
        per-course completion rates from the live roster.
PT-7.05 audit and report exports produce valid CSV and PDF documents and
        require ``reports:export``.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from httpx import AsyncClient

from tests.conftest import TEST_ADMIN_EMAIL, TEST_ADMIN_PASSWORD

OVERRIDE_JUSTIFICATION = "Command-directed placement for operational readiness."


async def _login(client: AsyncClient, email: str, password: str) -> None:
    response = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    assert response.status_code == 200, response.text


def _lookup(entries: list[dict[str, Any]], key: str = "code") -> dict[str, dict[str, Any]]:
    return {entry[key]: entry for entry in entries}


async def _create_course(client: AsyncClient, code: str = "TEST-AUD-990") -> dict[str, Any]:
    reference = (await client.get("/api/v1/courses/reference")).json()
    categories = _lookup(reference["categories"])
    ranks = _lookup(reference["ranks"])
    corps = _lookup(reference["corps"])
    officer_types = _lookup(reference["officer_types"])
    prerequisite = _lookup(reference["prerequisite_courses"])["RC-BCT-01"]
    today = date.today()
    start = today + timedelta(days=7)
    response = await client.post(
        "/api/v1/courses",
        json={
            "code": code,
            "legacy_number": 990,
            "title": "Audit and reporting course",
            "category_id": categories["SPECIALIST"]["id"],
            "organising_body": "Training and Doctrine Command (TRADOC)",
            "description": "Course used by the Phase 7 acceptance suite.",
            "nomination_open_date": (today - timedelta(days=20)).isoformat(),
            "nomination_close_date": (today - timedelta(days=1)).isoformat(),
            "start_date": start.isoformat(),
            "end_date": (start + timedelta(days=90)).isoformat(),
            "slots": 20,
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
                "budget_code": "TRADOC/AUD/2027",
                "remarks": "",
            },
            "materials": [],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _create_officer(
    client: AsyncClient, service_number: str, *, last_name: str = "Audit"
) -> dict[str, Any]:
    reference = (await client.get("/api/v1/officers/reference")).json()
    ranks = _lookup(reference["ranks"])
    corps = _lookup(reference["corps"])
    officer_types = _lookup(reference["officer_types"])
    response = await client.post(
        "/api/v1/officers",
        json={
            "service_number": service_number,
            "intake_number": "NA/DSSC/46",
            "first_name": "Phase",
            "last_name": last_name,
            "rank_id": ranks["CAPT"]["id"],
            "corps_id": corps["INF"]["id"],
            "officer_type_id": officer_types["REG"]["id"],
            "date_commissioned": "2015-01-01",
            "date_of_last_promotion": "2020-01-01",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _seed_activity(client: AsyncClient) -> dict[str, Any]:
    course = await _create_course(client)
    officer = await _create_officer(client, "N/AUD-001")
    promote_target = await _create_officer(client, "N/AUD-002", last_name="Promoted")

    injected = await client.post(
        "/api/v1/nominations/overrides/inject",
        json={
            "course_id": course["id"],
            "officer_id": officer["id"],
            "justification": OVERRIDE_JUSTIFICATION,
            "approve": False,
        },
    )
    assert injected.status_code == 201, injected.text

    removed = await client.post(
        "/api/v1/nominations/overrides/remove",
        json={
            "course_id": course["id"],
            "officer_id": officer["id"],
            "justification": OVERRIDE_JUSTIFICATION,
        },
    )
    assert removed.status_code == 200, removed.text

    rostered = await client.post(
        "/api/v1/nominations/overrides/inject",
        json={
            "course_id": course["id"],
            "officer_id": officer["id"],
            "justification": OVERRIDE_JUSTIFICATION,
            "approve": True,
        },
    )
    assert rostered.status_code == 201, rostered.text

    ranks = _lookup((await client.get("/api/v1/officers/reference")).json()["ranks"])
    promoted = await client.post(
        f"/api/v1/officers/{promote_target['id']}/promote",
        json={
            "rank_id": ranks["MAJ"]["id"],
            "effective_date": date.today().isoformat(),
            "promotion_type": "substantive",
            "authority": "Army Headquarters",
            "remarks": "Phase 7 promotion audit",
        },
    )
    assert promoted.status_code == 201, promoted.text

    return {
        "course": course,
        "officer": officer,
        "promote_target": promote_target,
        "assignment_id": rostered.json()["assignment_id"],
    }


async def _audit_entries(
    client: AsyncClient, *, action_type: str | None = None
) -> list[dict[str, Any]]:
    params = {"page_size": 100}
    if action_type:
        params["action_type"] = action_type
    response = await client.get("/api/v1/audit-logs", params=params)
    assert response.status_code == 200, response.text
    return response.json()["items"]


async def test_pt7_02_overrides_and_promotions_are_audited(client: AsyncClient) -> None:
    await _login(client, TEST_ADMIN_EMAIL, TEST_ADMIN_PASSWORD)
    seeded = await _seed_activity(client)

    injected = await _audit_entries(client, action_type="nomination.override_injected")
    assert len(injected) == 2
    for entry in injected:
        assert seeded["course"]["code"] in entry["target_entity"]
        assert "Phase Audit" in entry["target_entity"]
        assert OVERRIDE_JUSTIFICATION in entry["description"]
        assert entry["actor_name"] == "Test Administrator"
        assert "Super Administrator" in entry["actor_role"]
        assert entry["user_id"] is not None

    removed = await _audit_entries(client, action_type="nomination.override_removed")
    assert len(removed) == 1
    assert OVERRIDE_JUSTIFICATION in removed[0]["description"]

    promoted = await _audit_entries(client, action_type="officer.promoted")
    assert len(promoted) == 1
    assert "N/AUD-002" in promoted[0]["target_entity"]
    assert "Captain" in promoted[0]["description"]
    assert "Major" in promoted[0]["description"]

    created = await _audit_entries(client, action_type="officer.created")
    assert {item["target_entity"] for item in created} >= {
        "Officer · N/AUD-001 · Phase Audit",
        "Officer · N/AUD-002 · Phase Promoted",
    }

    logins = await _audit_entries(client, action_type="auth.login")
    assert len(logins) == 1
    assert logins[0]["target_entity"] == f"User · {TEST_ADMIN_EMAIL}"


async def test_pt7_03_audit_log_search_filters_and_permissions(
    client: AsyncClient, make_user: Any
) -> None:
    await _login(client, TEST_ADMIN_EMAIL, TEST_ADMIN_PASSWORD)
    seeded = await _seed_activity(client)

    chronological = await client.get(
        "/api/v1/audit-logs", params={"page_size": 100}
    )
    assert chronological.status_code == 200, chronological.text
    body = chronological.json()
    timestamps = [item["timestamp"] for item in body["items"]]
    assert timestamps == sorted(timestamps, reverse=True)
    assert body["total"] >= 7

    searched = await client.get(
        "/api/v1/audit-logs", params={"q": seeded["course"]["code"], "page_size": 100}
    )
    assert searched.status_code == 200, searched.text
    hits = searched.json()["items"]
    assert hits
    assert all(
        seeded["course"]["code"] in item["target_entity"]
        or seeded["course"]["code"] in item["description"]
        for item in hits
    )

    filtered = await client.get(
        "/api/v1/audit-logs",
        params={"action_type": "nomination.override_injected", "page_size": 100},
    )
    assert filtered.status_code == 200, filtered.text
    assert {item["action_type"] for item in filtered.json()["items"]} == {
        "nomination.override_injected"
    }

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    future = await client.get("/api/v1/audit-logs", params={"date_from": tomorrow})
    assert future.status_code == 200, future.text
    assert future.json()["total"] == 0

    paged = await client.get("/api/v1/audit-logs", params={"page": 1, "page_size": 2})
    assert paged.status_code == 200, paged.text
    page_body = paged.json()
    assert page_body["page"] == 1
    assert len(page_body["items"]) == 2
    assert page_body["pages"] == (page_body["total"] + 1) // 2

    catalog = await client.get("/api/v1/audit-logs/action-types")
    assert catalog.status_code == 200, catalog.text
    counts = {item["action_type"]: item["count"] for item in catalog.json()}
    assert counts["nomination.override_injected"] == 2
    assert counts["officer.promoted"] == 1

    await make_user(
        email="approver-phase7@ocms.example.com",
        password="Approver@2026",
        role_code="approving_authority",
    )
    await _login(client, "approver-phase7@ocms.example.com", "Approver@2026")
    forbidden = await client.get("/api/v1/audit-logs")
    assert forbidden.status_code == 403, forbidden.text
    forbidden_export = await client.get(
        "/api/v1/audit-logs/export", params={"format": "csv"}
    )
    assert forbidden_export.status_code == 403, forbidden_export.text


async def test_pt7_04_officer_and_completion_analytics(client: AsyncClient) -> None:
    await _login(client, TEST_ADMIN_EMAIL, TEST_ADMIN_PASSWORD)
    seeded = await _seed_activity(client)

    ranks = await client.get("/api/v1/reports/officers-by-rank")
    assert ranks.status_code == 200, ranks.text
    rank_body = ranks.json()
    assert rank_body["generated_at"]
    rank_rows = _lookup(rank_body["items"], "abbreviation")
    assert rank_rows["Capt"]["officer_count"] >= 1
    assert rank_rows["Maj"]["officer_count"] >= 1
    assert rank_body["total_officers"] == sum(
        item["officer_count"] for item in rank_body["items"]
    )

    corps = await client.get("/api/v1/reports/officers-by-corps")
    assert corps.status_code == 200, corps.text
    corps_body = corps.json()
    infantry = _lookup(corps_body["items"], "code")["INF"]
    assert infantry["officer_count"] >= 2

    completion = await client.get("/api/v1/reports/course-completion")
    assert completion.status_code == 200, completion.text
    completion_body = completion.json()
    row = next(
        item
        for item in completion_body["items"]
        if item["code"] == seeded["course"]["code"]
    )
    assert row["roster_count"] == 1
    assert row["completed_count"] == 0
    assert row["completion_rate"] == 0.0
    summary = completion_body["summary"]
    assert summary["active_officers"] >= 2
    assert summary["roster_count"] >= 1


async def test_pt7_05_csv_and_pdf_exports(client: AsyncClient, make_user: Any) -> None:
    await _login(client, TEST_ADMIN_EMAIL, TEST_ADMIN_PASSWORD)
    seeded = await _seed_activity(client)

    rank_csv = await client.get(
        "/api/v1/reports/officers-by-rank/export", params={"format": "csv"}
    )
    assert rank_csv.status_code == 200, rank_csv.text
    assert rank_csv.headers["content-type"].startswith("text/csv")
    assert "attachment" in rank_csv.headers["content-disposition"]
    assert rank_csv.text.startswith("Rank,Abbreviation,Precedence,Active officers")

    rank_pdf = await client.get(
        "/api/v1/reports/officers-by-rank/export", params={"format": "pdf"}
    )
    assert rank_pdf.status_code == 200, rank_pdf.text
    assert rank_pdf.headers["content-type"] == "application/pdf"
    assert rank_pdf.content.startswith(b"%PDF-1.4")
    assert rank_pdf.content.rstrip().endswith(b"%%EOF")

    completion_csv = await client.get(
        "/api/v1/reports/course-completion/export", params={"format": "csv"}
    )
    assert completion_csv.status_code == 200, completion_csv.text
    assert seeded["course"]["code"] in completion_csv.text

    audit_csv = await client.get(
        "/api/v1/audit-logs/export", params={"format": "csv"}
    )
    assert audit_csv.status_code == 200, audit_csv.text
    assert audit_csv.text.startswith("Timestamp,Action,Actor,Actor role,Target,Description")
    assert "nomination.override_injected" in audit_csv.text

    audit_pdf = await client.get(
        "/api/v1/audit-logs/export", params={"format": "pdf"}
    )
    assert audit_pdf.status_code == 200, audit_pdf.text
    assert audit_pdf.content.startswith(b"%PDF-1.4")
    assert audit_pdf.content.rstrip().endswith(b"%%EOF")

    await make_user(
        email="readonly-phase7@ocms.example.com",
        password="ReadOnly@2026",
        role_code="read_only",
    )
    await _login(client, "readonly-phase7@ocms.example.com", "ReadOnly@2026")
    readable = await client.get("/api/v1/reports/officers-by-rank")
    assert readable.status_code == 200, readable.text
    denied_audit = await client.get(
        "/api/v1/audit-logs/export", params={"format": "csv"}
    )
    assert denied_audit.status_code == 403, denied_audit.text
