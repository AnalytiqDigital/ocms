"""Phase 6 attendance, feedback, publication, and grade tests (PT-6 series).

Traceability:
PT-6.01 roster provisioning and attendance summary, PT-6.02 completion opens a
timed officer feedback task, PT-6.03 authenticated form and answer validation,
PT-6.04 single-use consumption, PT-6.05 review before publication, PT-6.06
append-only publication audit and remarks, PT-6.07 completion reversal and
feedback revocation,
PT-6.08 verified grade upsert and officer summary, PT-6.09 permissions,
PT-6.10 questionnaire versioning and template validation.
"""

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.core.security import hash_password
from app.main import app
from app.models.assessment import FeedbackRequest
from app.models.personnel import Officer
from app.models.rbac import Role
from app.models.user import User
from tests.conftest import TEST_ADMIN_EMAIL, TEST_ADMIN_PASSWORD
from tests.test_nominations import (
    _approve_path,
    _create_nomination,
    _login,
    _prepare,
    _reference,
)

DEFAULT_ANSWERS = [
    {"question_id": "content_relevance", "rating": 4},
    {"question_id": "instruction_quality", "rating": 5},
    {"question_id": "facilities", "choice": "Good"},
    {"question_id": "most_valuable", "text": "Applying the planning process."},
]


async def _attendance_items(
    client: AsyncClient, course_id: str | None = None
) -> list[dict[str, Any]]:
    params = {"course_id": course_id} if course_id else {}
    response = await client.get("/api/v1/attendance", params=params)
    assert response.status_code == 200, response.text
    return response.json()["items"]


async def _assign(
    client: AsyncClient,
    course: dict[str, Any],
    officer: dict[str, Any],
) -> dict[str, Any]:
    nomination = await _create_nomination(client, course["id"], officer["id"])
    await _approve_path(client, nomination["id"])
    items = await _attendance_items(client, course["id"])
    match = [
        item
        for item in items
        if item["officer"]["service_number"] == officer["service_number"]
    ]
    assert len(match) == 1, items
    return match[0]


async def _patch_attendance(
    client: AsyncClient,
    attendance_id: str,
    **payload: Any,
) -> Any:
    return await client.patch(
        f"/api/v1/attendance/{attendance_id}", json=payload
    )


async def _complete(
    client: AsyncClient, attendance_id: str
) -> dict[str, Any]:
    response = await _patch_attendance(
        client,
        attendance_id,
        attendance_status="present",
        completion_status="completed",
    )
    assert response.status_code == 200, response.text
    return response.json()


def _anonymous() -> AsyncClient:
    return AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    )


@asynccontextmanager
async def _officer_client(
    factory: async_sessionmaker[AsyncSession],
    officer: dict[str, Any],
) -> AsyncIterator[AsyncClient]:
    password = "OfficerFeedback@2026"
    async with factory() as session:
        role = await session.scalar(select(Role).where(Role.code == "officer"))
        record = await session.get(Officer, UUID(officer["id"]))
        assert role is not None and record is not None
        user = None
        if record.user_id is not None:
            user = await session.scalar(
                select(User)
                .where(User.id == record.user_id)
                .options(selectinload(User.roles))
            )
        if user is None:
            user = User(
                email=f"feedback-{officer['id']}@ocms.example.com",
                password_hash=hash_password(password),
                first_name=record.first_name,
                last_name=record.last_name,
                service_number=record.service_number,
                roles=[role],
            )
            session.add(user)
            await session.flush()
            record.user_id = user.id
        else:
            user.password_hash = hash_password(password)
            user.roles = [role]
        await session.commit()

    async with _anonymous() as participant:
        rejected = await participant.post(
            "/api/v1/auth/login",
            json={
                "service_number": officer["service_number"],
                "password": "IncorrectPassword@2026",
            },
        )
        assert rejected.status_code == 401
        login = await participant.post(
            "/api/v1/auth/login",
            json={
                "service_number": officer["service_number"],
                "password": password,
            },
        )
        assert login.status_code == 200, login.text
        yield participant


async def _submit_as_officer(
    factory: async_sessionmaker[AsyncSession],
    officer: dict[str, Any],
    request_id: str,
    answers: list[dict[str, Any]] = DEFAULT_ANSWERS,
) -> Any:
    async with _officer_client(factory, officer) as participant:
        return await participant.post(
            f"/api/v1/feedback/mine/{request_id}",
            json={"answers": answers},
        )


async def _get_officer_form(
    factory: async_sessionmaker[AsyncSession],
    officer: dict[str, Any],
    request_id: str,
) -> Any:
    async with _officer_client(factory, officer) as participant:
        return await participant.get(f"/api/v1/feedback/mine/{request_id}")


async def test_pt6_01_roster_provisioning_and_summary(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)
    record = await _assign(client, course, officers[0])

    assert record["attendance_status"] == "pending"
    assert record["completion_status"] == "in_progress"
    assert record["completed_at"] is None
    assert record["feedback"] is None
    assert record["course"]["code"] == course["code"]
    assert record["officer"]["service_number"] == "N/NOM-001"

    overview = await client.get("/api/v1/attendance", params={"course_id": course["id"]})
    assert overview.status_code == 200, overview.text
    payload = overview.json()
    assert payload["course"]["id"] == course["id"]
    assert payload["summary"] == {
        "total": 1,
        "pending": 1,
        "present": 0,
        "absent": 0,
        "excused": 0,
        "in_progress": 1,
        "completed": 0,
        "incomplete": 0,
        "withdrawn": 0,
        "feedback_pending": 0,
        "feedback_submitted": 0,
    }
    assert payload["total"] == 1

    pending = await client.get(
        "/api/v1/attendance",
        params={"course_id": course["id"], "attendance": "pending"},
    )
    assert pending.json()["total"] == 1
    present = await client.get(
        "/api/v1/attendance",
        params={"course_id": course["id"], "attendance": "present"},
    )
    assert present.json()["total"] == 0

    courses = await client.get("/api/v1/attendance/courses")
    assert courses.status_code == 200, courses.text
    assert courses.json()[0]["course"]["id"] == course["id"]
    assert courses.json()[0]["summary"]["total"] == 1


async def test_pt6_02_completion_opens_timed_officer_feedback(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)
    record = await _assign(client, course, officers[0])

    completed = await _complete(client, record["id"])
    assert completed["attendance_status"] == "present"
    assert completed["completion_status"] == "completed"
    assert completed["completed_at"] is not None
    assert completed["recorded_by"] == "Test Administrator"

    cancelled = await client.post(
        f"/api/v1/course-assignments/{record['assignment_id']}/cancel",
        json={
            "justification": "Cannot cancel an assignment after attendance completion."
        },
    )
    assert cancelled.status_code == 409
    assert "completed attendance" in cancelled.json()["detail"]

    history = await client.get(
        f"/api/v1/officers/{record['officer']['id']}/course-history"
    )
    assert history.status_code == 200, history.text
    history_payload = history.json()
    assert history_payload["nominations"][0]["status"] == "approved"
    assert history_payload["attendance"][0]["completion_status"] == "completed"
    assert history_payload["records"][0]["source"] == "attendance"
    assert history_payload["records"][0]["source_attendance_id"] == record["id"]
    assert history_payload["records"][0]["status"] == "completed"

    link = completed["feedback"]
    assert link is not None
    assert link["status"] == "pending"
    assert link["used_at"] is None
    assert link["url"] is None
    request_id = link["request_id"]

    expires_at = datetime.fromisoformat(link["expires_at"])
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    remaining = expires_at - datetime.now(UTC)
    assert timedelta(hours=167) < remaining <= timedelta(hours=168)

    overview = await client.get("/api/v1/attendance/courses")
    assert overview.status_code == 200, overview.text
    assert overview.json()[0]["summary"]["feedback_pending"] == 1
    assert overview.json()[0]["summary"]["feedback_submitted"] == 0

    async with _officer_client(seeded_factory, officers[0]) as participant:
        tasks = await participant.get("/api/v1/feedback/mine")
        assert tasks.status_code == 200, tasks.text
        assert len(tasks.json()) == 1
        assert tasks.json()[0]["request_id"] == request_id
        assert tasks.json()[0]["expired"] is False

        form = await participant.get(f"/api/v1/feedback/mine/{request_id}")
        assert form.status_code == 200, form.text
        payload = form.json()
        assert payload["course_code"] == course["code"]
        assert payload["officer_name"] == "Nominee Adeyemi"
        assert payload["template_title"]
        assert payload["instructions"]
        assert len(payload["questions"]) == 5
        assert "email" not in payload and "phone" not in payload
    assert {question["id"] for question in payload["questions"]} >= {
        "content_relevance",
        "instruction_quality",
        "facilities",
        "most_valuable",
        "improvements",
    }


async def test_pt6_03_authenticated_form_validation_and_single_use(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)
    record = await _assign(client, course, officers[0])
    completed = await _complete(client, record["id"])
    request_id = completed["feedback"]["request_id"]

    async with _officer_client(seeded_factory, officers[0]) as participant:
        missing = await participant.post(
            f"/api/v1/feedback/mine/{request_id}",
            json={"answers": DEFAULT_ANSWERS[:2]},
        )
        assert missing.status_code == 422
        assert "required" in missing.json()["detail"].lower()

        unknown = await participant.post(
            f"/api/v1/feedback/mine/{request_id}",
            json={
                "answers": DEFAULT_ANSWERS
                + [{"question_id": "unknown_question", "text": "x"}]
            },
        )
        assert unknown.status_code == 422
        assert "not part of this questionnaire" in unknown.json()["detail"]

        out_of_range = await participant.post(
            f"/api/v1/feedback/mine/{request_id}",
            json={
                "answers": [dict(DEFAULT_ANSWERS[0], rating=9)]
                + DEFAULT_ANSWERS[1:]
            },
        )
        assert out_of_range.status_code == 422
        assert "between" in out_of_range.json()["detail"]

        duplicate = await participant.post(
            f"/api/v1/feedback/mine/{request_id}",
            json={
                "answers": DEFAULT_ANSWERS
                + [{"question_id": "content_relevance", "rating": 2}]
            },
        )
        assert duplicate.status_code == 422

        submitted = await participant.post(
            f"/api/v1/feedback/mine/{request_id}",
            json={"answers": DEFAULT_ANSWERS},
        )
        assert submitted.status_code == 201, submitted.text
        assert "administrative review" in submitted.json()["message"]

        reused_form = await participant.get(
            f"/api/v1/feedback/mine/{request_id}"
        )
        assert reused_form.status_code == 410
        reused_post = await participant.post(
            f"/api/v1/feedback/mine/{request_id}",
            json={"answers": DEFAULT_ANSWERS},
        )
        assert reused_post.status_code == 410

    async with _anonymous() as anon:
        anonymous_submit = await anon.post(
            f"/api/v1/feedback/mine/{request_id}",
            json={"answers": DEFAULT_ANSWERS},
        )
        old_public_route = await anon.get(
            f"/api/v1/public/feedback/{uuid4()}"
        )
    assert anonymous_submit.status_code == 401
    assert old_public_route.status_code == 404

    overview = await client.get("/api/v1/attendance/courses")
    assert overview.status_code == 200, overview.text
    assert overview.json()[0]["summary"]["feedback_pending"] == 0
    assert overview.json()[0]["summary"]["feedback_submitted"] == 1

    refreshed = await client.get("/api/v1/attendance", params={"course_id": course["id"]})
    summary = refreshed.json()["summary"]
    assert summary["completed"] == 1
    assert summary["feedback_submitted"] == 1
    assert summary["feedback_pending"] == 0


async def test_officer_feedback_is_unavailable_after_deadline(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)
    record = await _assign(client, course, officers[0])
    completed = await _complete(client, record["id"])
    request_id = completed["feedback"]["request_id"]

    async with seeded_factory() as session:
        request = await session.get(FeedbackRequest, UUID(request_id))
        assert request is not None
        request.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        await session.commit()

    async with _officer_client(seeded_factory, officers[0]) as participant:
        tasks = await participant.get("/api/v1/feedback/mine")
        assert tasks.status_code == 200, tasks.text
        assert tasks.json()[0]["expired"] is True
        form = await participant.get(f"/api/v1/feedback/mine/{request_id}")
        assert form.status_code == 410
        assert "submission period has expired" in form.json()["detail"]
        submission = await participant.post(
            f"/api/v1/feedback/mine/{request_id}",
            json={"answers": DEFAULT_ANSWERS},
        )
        assert submission.status_code == 410


async def test_pt6_04_review_before_publication(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)
    record = await _assign(client, course, officers[0])
    completed = await _complete(client, record["id"])
    request_id = completed["feedback"]["request_id"]
    submitted = await _submit_as_officer(
        seeded_factory, officers[0], request_id
    )
    assert submitted.status_code == 201, submitted.text

    queue = await client.get(
        "/api/v1/feedback", params={"course_id": course["id"]}
    )
    assert queue.status_code == 200, queue.text
    payload = queue.json()
    assert payload["summary"] == {
        "total": 1,
        "submitted": 1,
        "under_review": 0,
        "published": 0,
    }
    item = payload["items"][0]
    assert item["status"] == "submitted"
    assert item["officer"]["service_number"] == "N/NOM-001"
    assert item["published_at"] is None
    assert item["reviewed_by"] is None

    response_id = item["id"]
    premature = await client.post(
        f"/api/v1/feedback/{response_id}/publish", json={"comment": "Looks fine."}
    )
    assert premature.status_code == 409
    assert "must be reviewed" in premature.json()["detail"]

    detail = await client.get(f"/api/v1/feedback/{response_id}")
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert len(body["answers"]) == 5
    assert body["history"] == []
    answer = next(
        entry for entry in body["answers"] if entry["question_id"] == "facilities"
    )
    assert answer["value"] == "Good"
    assert answer["type"] == "choice"


async def test_pt6_05_publication_workflow_and_audit(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)
    record = await _assign(client, course, officers[0])
    completed = await _complete(client, record["id"])
    request_id = completed["feedback"]["request_id"]
    submitted = await _submit_as_officer(
        seeded_factory, officers[0], request_id
    )
    assert submitted.status_code == 201, submitted.text

    queue = await client.get("/api/v1/feedback", params={"course_id": course["id"]})
    response_id = queue.json()["items"][0]["id"]

    reviewed = await client.post(
        f"/api/v1/feedback/{response_id}/review",
        json={"comment": "Checked for completeness."},
    )
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["status"] == "under_review"
    assert reviewed.json()["reviewed_by"] == "Test Administrator"
    assert [entry["action"] for entry in reviewed.json()["history"]] == [
        "review_started"
    ]

    remarks = await client.patch(
        f"/api/v1/feedback/{response_id}/remarks",
        json={"internal_remarks": "Follow up on the facilities comment."},
    )
    assert remarks.status_code == 200, remarks.text
    assert (
        remarks.json()["internal_remarks"]
        == "Follow up on the facilities comment."
    )
    assert [entry["action"] for entry in remarks.json()["history"]] == [
        "review_started",
        "remarks_updated",
    ]

    edited = await client.patch(
        f"/api/v1/feedback/{response_id}/answers",
        json={
            "answers": [
                dict(DEFAULT_ANSWERS[0], rating=3),
                *DEFAULT_ANSWERS[1:],
            ],
            "comment": "Corrected the rating during administrative review.",
        },
    )
    assert edited.status_code == 200, edited.text
    edited_body = edited.json()
    rating = next(
        answer
        for answer in edited_body["answers"]
        if answer["question_id"] == "content_relevance"
    )
    assert rating["value"] == 3
    assert [entry["action"] for entry in edited_body["history"]] == [
        "review_started",
        "remarks_updated",
        "answers_edited",
    ]
    assert (
        edited_body["history"][-1]["comment"]
        == "Corrected the rating during administrative review."
    )

    published = await client.post(
        f"/api/v1/feedback/{response_id}/publish",
        json={"comment": "Approved for the course report."},
    )
    assert published.status_code == 200, published.text
    body = published.json()
    assert body["status"] == "published"
    assert body["published_by"] == "Test Administrator"
    assert body["published_at"] is not None
    assert [entry["action"] for entry in body["history"]] == [
        "review_started",
        "remarks_updated",
        "answers_edited",
        "published",
    ]
    final = body["history"][-1]
    assert final["actor"] == "Test Administrator"
    assert "Super Administrator" in final["actor_role"]
    assert final["comment"] == "Approved for the course report."

    repeat = await client.post(
        f"/api/v1/feedback/{response_id}/publish", json={"comment": "Again."}
    )
    assert repeat.status_code == 409

    summary = await client.get(
        "/api/v1/feedback", params={"course_id": course["id"]}
    )
    assert summary.json()["summary"] == {
        "total": 1,
        "submitted": 0,
        "under_review": 0,
        "published": 1,
    }
    filtered = await client.get("/api/v1/feedback", params={"status": "published"})
    assert filtered.json()["total"] == 1


async def test_pt6_06_completion_reversal_revokes_feedback_task(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)
    record = await _assign(client, course, officers[0])
    completed = await _complete(client, record["id"])
    request_id = completed["feedback"]["request_id"]

    reversed_record = await _patch_attendance(
        client, record["id"], completion_status="incomplete"
    )
    assert reversed_record.status_code == 200, reversed_record.text
    assert reversed_record.json()["completion_status"] == "incomplete"
    assert reversed_record.json()["completed_at"] is None
    assert reversed_record.json()["feedback"]["status"] == "revoked"

    async with _officer_client(seeded_factory, officers[0]) as participant:
        revoked = await participant.get(f"/api/v1/feedback/mine/{request_id}")
    assert revoked.status_code == 410
    assert "revoked" in revoked.json()["detail"]

    recommitted = await _patch_attendance(
        client, record["id"], completion_status="completed"
    )
    assert recommitted.status_code == 200, recommitted.text
    new_link = recommitted.json()["feedback"]
    assert new_link["status"] == "pending"
    assert new_link["url"] is None
    assert new_link["request_id"] == request_id

    submitted = await _submit_as_officer(
        seeded_factory, officers[0], request_id
    )
    assert submitted.status_code == 201, submitted.text
    blocked = await _patch_attendance(
        client, record["id"], completion_status="in_progress"
    )
    assert blocked.status_code == 409
    assert "already been submitted" in blocked.json()["detail"]

    async with _officer_client(seeded_factory, officers[0]) as participant:
        still_submitted = await participant.get(
            f"/api/v1/feedback/mine/{request_id}"
        )
    assert still_submitted.status_code == 410


async def test_pt6_07_verified_grades_and_officer_filter(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)
    record = await _assign(client, course, officers[0])

    too_early = await client.put(
        f"/api/v1/course-grades/{record['assignment_id']}",
        json={"grade": "distinction", "score": "92.50", "remarks": "Outstanding"},
    )
    assert too_early.status_code == 422
    assert "completed or incomplete" in too_early.json()["detail"]

    await _complete(client, record["id"])
    first = await client.put(
        f"/api/v1/course-grades/{record['assignment_id']}",
        json={"grade": "distinction", "score": "92.50", "remarks": "Outstanding"},
    )
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["grade"] == "distinction"
    assert Decimal(str(body["score"])) == Decimal("92.50")
    assert body["verified_by"] == "Test Administrator"
    assert body["officer"]["service_number"] == "N/NOM-001"

    amended = await client.put(
        f"/api/v1/course-grades/{record['assignment_id']}",
        json={"grade": "merit", "score": 84, "remarks": "Moderated score"},
    )
    assert amended.status_code == 200, amended.text
    assert amended.json()["id"] == body["id"]
    assert amended.json()["grade"] == "merit"
    assert Decimal(str(amended.json()["score"])) == Decimal("84")

    history = await client.get(
        f"/api/v1/officers/{record['officer']['id']}/course-history"
    )
    assert history.status_code == 200, history.text
    course_record = history.json()["records"][0]
    assert course_record["grade"] == "merit"
    assert course_record["status"] == "completed"
    assert course_record["source_attendance_id"] == record["id"]

    locked_attendance = await _patch_attendance(
        client, record["id"], completion_status="incomplete"
    )
    assert locked_attendance.status_code == 409
    assert "course grade has been verified" in locked_attendance.json()["detail"]

    officer_grades = await client.get(
        "/api/v1/course-grades",
        params={"officer_id": record["officer"]["id"]},
    )
    assert officer_grades.status_code == 200, officer_grades.text
    payload = officer_grades.json()
    assert payload["total"] == 1
    assert payload["summary"] == {
        "total": 1,
        "distinction": 0,
        "merit": 1,
        "pass": 0,
        "fail": 0,
        "incomplete": 0,
    }
    assert payload["items"][0]["course"]["code"] == course["code"]

    other_officer = await client.get(
        "/api/v1/course-grades",
        params={"officer_id": officers[1]["id"]},
    )
    assert other_officer.json()["total"] == 0

    by_grade = await client.get("/api/v1/course-grades", params={"grade": "merit"})
    assert by_grade.json()["total"] == 1
    no_match = await client.get("/api/v1/course-grades", params={"grade": "fail"})
    assert no_match.json()["total"] == 0


async def test_pt6_08_feedback_task_reissue_refreshes_deadline(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)
    record = await _assign(client, course, officers[0])
    completed = await _complete(client, record["id"])
    original_request_id = completed["feedback"]["request_id"]
    original_expiry = datetime.fromisoformat(completed["feedback"]["expires_at"])
    if original_expiry.tzinfo is None:
        original_expiry = original_expiry.replace(tzinfo=UTC)

    reissued = await client.post(f"/api/v1/attendance/{record['id']}/feedback-link")
    assert reissued.status_code == 200, reissued.text
    assert reissued.json()["status"] == "pending"
    assert reissued.json()["url"] is None
    assert reissued.json()["request_id"] == original_request_id
    refreshed_expiry = datetime.fromisoformat(reissued.json()["expires_at"])
    if refreshed_expiry.tzinfo is None:
        refreshed_expiry = refreshed_expiry.replace(tzinfo=UTC)
    assert refreshed_expiry >= original_expiry

    form = await _get_officer_form(
        seeded_factory, officers[0], original_request_id
    )
    assert form.status_code == 200, form.text
    submitted = await _submit_as_officer(
        seeded_factory, officers[0], original_request_id
    )
    assert submitted.status_code == 201, submitted.text
    blocked = await client.post(
        f"/api/v1/attendance/{record['id']}/feedback-link"
    )
    assert blocked.status_code == 409
    assert "already submitted" in blocked.json()["detail"]

    pending_record = await _assign(client, course, officers[1])
    not_complete = await client.post(
        f"/api/v1/attendance/{pending_record['id']}/feedback-link"
    )
    assert not_complete.status_code == 422


async def test_pt6_09_assessment_permissions(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
    make_user: Callable[..., object],
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)
    record = await _assign(client, course, officers[0])
    completed = await _complete(client, record["id"])
    request_id = completed["feedback"]["request_id"]
    submitted = await _submit_as_officer(
        seeded_factory, officers[0], request_id
    )
    assert submitted.status_code == 201, submitted.text
    queue = await client.get("/api/v1/feedback", params={"course_id": course["id"]})
    response_id = queue.json()["items"][0]["id"]

    password = "Trainer@2026x"
    await make_user(email="trainer@ocms.example.com", password=password, role_code="trainer")
    await _login(client, "trainer@ocms.example.com", password)

    readable = await client.get("/api/v1/attendance", params={"course_id": course["id"]})
    assert readable.status_code == 200
    reviewed = await client.post(
        f"/api/v1/feedback/{response_id}/review", json={"comment": "Trainer review."}
    )
    assert reviewed.status_code == 200, reviewed.text
    trainer_publish_denied = await client.post(
        f"/api/v1/feedback/{response_id}/publish",
        json={"comment": "Trainer cannot publish."},
    )
    assert trainer_publish_denied.status_code == 403
    assert "System Administrator" in trainer_publish_denied.json()["detail"]
    trainer_edit_denied = await client.patch(
        f"/api/v1/feedback/{response_id}/answers",
        json={
            "answers": DEFAULT_ANSWERS,
            "comment": "Trainer should not edit participant answers.",
        },
    )
    assert trainer_edit_denied.status_code == 403
    grade_denied = await client.put(
        f"/api/v1/course-grades/{record['assignment_id']}",
        json={"grade": "pass", "remarks": "Trainer entry"},
    )
    assert grade_denied.status_code == 403

    async with _officer_client(seeded_factory, officers[1]) as participant:
        assert (await participant.get("/api/v1/attendance")).status_code == 200
        assert (await participant.get("/api/v1/feedback")).json()["total"] == 0
        assert (await participant.get("/api/v1/feedback/mine")).json() == []
        not_owners_task = await participant.get(
            f"/api/v1/feedback/mine/{request_id}"
        )
        assert not_owners_task.status_code == 404
        hidden_submission = await participant.get(
            f"/api/v1/feedback/{response_id}"
        )
        assert hidden_submission.status_code == 404
        assert (
            await _patch_attendance(
                participant, record["id"], attendance_status="absent"
            )
        ).status_code == 403
        assert (
            await participant.post(
                f"/api/v1/feedback/{response_id}/publish",
                json={"comment": "No."},
            )
        ).status_code == 403

    audit_password = "Audit@2026xxx"
    await make_user(
        email="audit@ocms.example.com", password=audit_password, role_code="read_only"
    )
    await _login(client, "audit@ocms.example.com", audit_password)
    assert (await client.get("/api/v1/course-grades")).status_code == 200
    assert (
        await client.post(
            f"/api/v1/feedback/{response_id}/review", json={"comment": "Audit."}
        )
    ).status_code == 403
    assert (
        await client.put(
            f"/api/v1/course-grades/{record['assignment_id']}",
            json={"grade": "fail"},
        )
    ).status_code == 403

    await _login(client, TEST_ADMIN_EMAIL, TEST_ADMIN_PASSWORD)
    assert (await client.get("/api/v1/feedback")).status_code == 200


async def test_pt6_10_template_versioning_and_validation(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)

    invalid_choice = await client.post(
        "/api/v1/feedback/templates",
        json={
            "course_id": course["id"],
            "title": "Broken instrument",
            "instructions": "",
            "questions": [
                {
                    "id": "single_choice",
                    "prompt": "Pick the only option available to you.",
                    "type": "choice",
                    "options": ["Only"],
                }
            ],
        },
    )
    assert invalid_choice.status_code == 422

    duplicate_ids = await client.post(
        "/api/v1/feedback/templates",
        json={
            "course_id": course["id"],
            "title": "Duplicate instrument",
            "instructions": "",
            "questions": [
                {"id": "same_id", "prompt": "First version of the question.", "type": "text"},
                {"id": "same_id", "prompt": "Second version of the question.", "type": "text"},
            ],
        },
    )
    assert duplicate_ids.status_code == 422

    custom_questions = [
        {
            "id": "content_relevance",
            "prompt": "The course content was relevant to my current duties.",
            "type": "rating",
            "required": True,
            "scale_min": 1,
            "scale_max": 5,
        },
        {
            "id": "instruction_quality",
            "prompt": "Instructors communicated the material clearly and effectively.",
            "type": "rating",
            "required": True,
            "scale_min": 1,
            "scale_max": 5,
        },
        {
            "id": "facilities",
            "prompt": "How would you rate the training facilities and logistics?",
            "type": "choice",
            "required": True,
            "options": ["Excellent", "Good", "Fair", "Poor"],
        },
        {
            "id": "most_valuable",
            "prompt": "Which part of the course will you apply first in your unit?",
            "type": "text",
            "required": True,
        },
        {
            "id": "improvements",
            "prompt": "What should the school improve before the next iteration?",
            "type": "text",
            "required": False,
        },
    ]
    first = await client.post(
        "/api/v1/feedback/templates",
        json={
            "course_id": course["id"],
            "title": "Pilot instrument v1",
            "instructions": "First published instrument.",
            "questions": custom_questions,
        },
    )
    assert first.status_code == 201, first.text
    assert first.json()["version"] == 1
    assert first.json()["status"] == "active"

    record_one = await _assign(client, course, officers[0])
    completed_one = await _complete(client, record_one["id"])
    async with _officer_client(
        seeded_factory, officers[0]
    ) as participant:
        form_one = await participant.get(
            f"/api/v1/feedback/mine/{completed_one['feedback']['request_id']}"
        )
    assert form_one.status_code == 200, form_one.text
    assert form_one.json()["template_title"] == "Pilot instrument v1"

    second = await client.post(
        "/api/v1/feedback/templates",
        json={
            "course_id": course["id"],
            "title": "Pilot instrument v2",
            "instructions": "Revised instrument.",
            "questions": custom_questions,
        },
    )
    assert second.status_code == 201, second.text
    assert second.json()["version"] == 2

    versions = await client.get(
        "/api/v1/feedback/templates", params={"course_id": course["id"]}
    )
    assert versions.status_code == 200, versions.text
    assert [(entry["version"], entry["status"]) for entry in versions.json()] == [
        (2, "active"),
        (1, "archived"),
    ]

    record_two = await _assign(client, course, officers[1])
    completed_two = await _complete(client, record_two["id"])
    async with _officer_client(
        seeded_factory, officers[1]
    ) as participant:
        form_two = await participant.get(
            f"/api/v1/feedback/mine/{completed_two['feedback']['request_id']}"
        )
    assert form_two.status_code == 200, form_two.text
    assert form_two.json()["template_title"] == "Pilot instrument v2"
