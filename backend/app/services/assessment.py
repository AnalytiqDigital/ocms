"""Attendance, secure feedback links, administrative review, and course grades."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import case, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.cache import invalidate_officer_eligibility
from app.core.clock import local_today, to_local
from app.models.assessment import (
    CourseAttendance,
    CourseGrade,
    FeedbackPublicationRecord,
    FeedbackQuestionnaireTemplate,
    FeedbackRequest,
    FeedbackResponse,
)
from app.models.courses import Course
from app.models.eligibility import OfficerCourseRecord
from app.models.personnel import Officer
from app.models.user import User
from app.models.workflow import CourseAssignment
from app.schemas.assessment import (
    AttendanceCourseOverview,
    AttendanceListResponse,
    AttendanceRead,
    AttendanceSummary,
    AttendanceUpdate,
    CourseGradeInput,
    CourseGradeListResponse,
    CourseGradeRead,
    FeedbackActionInput,
    FeedbackAnswersUpdateInput,
    FeedbackAnswerRead,
    FeedbackLinkRead,
    FeedbackListResponse,
    FeedbackPublicationRead,
    FeedbackQuestion,
    FeedbackQuestionType,
    FeedbackRemarksInput,
    FeedbackResponseDetail,
    FeedbackResponseRead,
    FeedbackSummary,
    FeedbackTemplateCreate,
    FeedbackTemplateRead,
    GradeSummary,
    PublicFeedbackAnswer,
    PublicFeedbackForm,
    PublicFeedbackQuestion,
    PublicFeedbackReceipt,
    PublicFeedbackSubmission,
    OfficerFeedbackTaskRead,
)
from app.schemas.courses import CourseBrief
from app.schemas.personnel import OfficerSummary
from app.services.courses import CourseNotFound
from app.services.system_settings import get_feedback_defaults

GRADABLE_COMPLETION_STATUSES = frozenset({"completed", "incomplete"})
COMPLETED_GRADES = frozenset({"distinction", "merit", "pass"})
UNDER_REVIEW = "under_review"
PUBLISHED = "published"
SUBMITTED = "submitted"
PENDING = "pending"
REVOKED = "revoked"


class AssessmentError(Exception):
    """Base class for assessment domain errors."""


class AttendanceNotFound(AssessmentError):
    pass


class AssessmentConflict(AssessmentError):
    pass


class AssessmentValidationError(AssessmentError):
    pass


class FeedbackNotFound(AssessmentError):
    pass


class FeedbackTransitionError(AssessmentError):
    pass


class GradeNotFound(AssessmentError):
    pass


class FeedbackLinkNotFound(AssessmentError):
    pass


class FeedbackLinkUnavailable(AssessmentError):
    pass


class FeedbackSubmissionError(AssessmentError):
    pass


@dataclass(frozen=True, slots=True)
class AttendanceFilters:
    course_id: uuid.UUID | None = None
    attendance_status: str | None = None
    completion_status: str | None = None
    q: str | None = None


@dataclass(frozen=True, slots=True)
class FeedbackFilters:
    status: str | None = None
    course_id: uuid.UUID | None = None
    q: str | None = None
    officer_id: uuid.UUID | None = None


@dataclass(frozen=True, slots=True)
class GradeFilters:
    course_id: uuid.UUID | None = None
    officer_id: uuid.UUID | None = None
    grade: str | None = None
    q: str | None = None


def _as_aware(value: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes; normalise before comparing instants."""
    if value is None:
        return None
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _actor_roles(actor: User) -> str:
    return ", ".join(sorted(role.name for role in actor.roles))


def _link_read(request: FeedbackRequest | None) -> FeedbackLinkRead | None:
    if request is None:
        return None
    return FeedbackLinkRead(
        request_id=request.id,
        status=request.status,
        expires_at=request.expires_at,
        used_at=request.used_at,
        url=None,
    )


def attendance_read(row: CourseAttendance) -> AttendanceRead:
    return AttendanceRead(
        id=row.id,
        assignment_id=row.assignment_id,
        course=CourseBrief.model_validate(row.course),
        officer=OfficerSummary.model_validate(row.officer),
        attendance_status=row.attendance_status,
        completion_status=row.completion_status,
        completed_at=row.completed_at,
        recorded_by=(
            row.recorded_by.full_name if row.recorded_by is not None else None
        ),
        recorded_at=row.recorded_at,
        remarks=row.remarks,
        feedback=_link_read(row.feedback_request),
    )


def _attendance_options() -> tuple[object, ...]:
    return (
        selectinload(CourseAttendance.course),
        selectinload(CourseAttendance.officer),
        selectinload(CourseAttendance.recorded_by),
        selectinload(CourseAttendance.feedback_request),
    )


async def get_attendance(
    session: AsyncSession, attendance_id: uuid.UUID
) -> CourseAttendance:
    row = await session.scalar(
        select(CourseAttendance)
        .where(CourseAttendance.id == attendance_id)
        .options(*_attendance_options())
        .execution_options(populate_existing=True)
    )
    if row is None:
        raise AttendanceNotFound("Attendance record not found.")
    return row


async def _load_attendance_for_assignment(
    session: AsyncSession, assignment_id: uuid.UUID
) -> CourseAttendance:
    row = await session.scalar(
        select(CourseAttendance)
        .where(CourseAttendance.assignment_id == assignment_id)
        .options(*_attendance_options())
    )
    if row is None:
        raise AttendanceNotFound("Attendance record not found for this assignment.")
    return row


def _attendance_summary(counts: dict[str, int]) -> AttendanceSummary:
    return AttendanceSummary(
        total=counts.get("total", 0),
        pending=counts.get("pending", 0),
        present=counts.get("present", 0),
        absent=counts.get("absent", 0),
        excused=counts.get("excused", 0),
        in_progress=counts.get("in_progress", 0),
        completed=counts.get("completed", 0),
        incomplete=counts.get("incomplete", 0),
        withdrawn=counts.get("withdrawn", 0),
        feedback_pending=counts.get("feedback_pending", 0),
        feedback_submitted=counts.get("feedback_submitted", 0),
    )


async def _attendance_counts(
    session: AsyncSession, course_id: uuid.UUID | None
) -> dict[str, int]:
    counts: dict[str, int] = {}

    attendance_statement = select(
        CourseAttendance.attendance_status, func.count()
    ).group_by(CourseAttendance.attendance_status)
    completion_statement = select(
        CourseAttendance.completion_status, func.count()
    ).group_by(CourseAttendance.completion_status)
    feedback_statement = (
        select(FeedbackRequest.status, func.count())
        .join(CourseAttendance, FeedbackRequest.attendance_id == CourseAttendance.id)
        .group_by(FeedbackRequest.status)
    )
    if course_id is not None:
        attendance_statement = attendance_statement.where(
            CourseAttendance.course_id == course_id
        )
        completion_statement = completion_statement.where(
            CourseAttendance.course_id == course_id
        )
        feedback_statement = feedback_statement.where(
            CourseAttendance.course_id == course_id
        )

    for status, count in (await session.execute(attendance_statement)).all():
        counts[status] = count
        counts["total"] = counts.get("total", 0) + count
    for status, count in (await session.execute(completion_statement)).all():
        counts[status] = counts.get(status, 0) + count
    for status, count in (await session.execute(feedback_statement)).all():
        if status == PENDING:
            counts["feedback_pending"] = count
        elif status == SUBMITTED:
            counts["feedback_submitted"] = count
    return counts


async def list_attendance(
    session: AsyncSession,
    filters: AttendanceFilters,
    *,
    page: int,
    page_size: int,
) -> AttendanceListResponse:
    course: Course | None = None
    if filters.course_id is not None:
        course = await session.get(Course, filters.course_id)
        if course is None:
            raise CourseNotFound("Course record not found.")

    counts = await _attendance_counts(session, filters.course_id)

    statement = (
        select(CourseAttendance)
        .join(Officer, CourseAttendance.officer_id == Officer.id)
        .join(Course, CourseAttendance.course_id == Course.id)
        .options(*_attendance_options())
    )
    if filters.course_id is not None:
        statement = statement.where(
            CourseAttendance.course_id == filters.course_id
        )
    if filters.attendance_status:
        statement = statement.where(
            CourseAttendance.attendance_status == filters.attendance_status
        )
    if filters.completion_status:
        statement = statement.where(
            CourseAttendance.completion_status == filters.completion_status
        )
    if filters.q:
        for term in filters.q.split():
            pattern = f"%{_escape_like(term)}%"
            statement = statement.where(
                or_(
                    Officer.service_number.ilike(pattern, escape="\\"),
                    Officer.first_name.ilike(pattern, escape="\\"),
                    Officer.middle_name.ilike(pattern, escape="\\"),
                    Officer.last_name.ilike(pattern, escape="\\"),
                    Course.code.ilike(pattern, escape="\\"),
                    Course.title.ilike(pattern, escape="\\"),
                )
            )
    statement = statement.order_by(
        CourseAttendance.completion_status,
        Course.code,
        Officer.last_name,
        Officer.first_name,
    )

    total = await session.scalar(
        select(func.count())
        .select_from(statement.order_by(None).subquery())
    )
    total = total or 0
    rows = (
        await session.scalars(
            statement.offset((page - 1) * page_size).limit(page_size)
        )
    ).all()
    pages = (total + page_size - 1) // page_size if total else 0

    return AttendanceListResponse(
        course=CourseBrief.model_validate(course) if course is not None else None,
        summary=_attendance_summary(counts),
        items=[attendance_read(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


async def _next_publication_sequence(
    session: AsyncSession, response_id: uuid.UUID
) -> int:
    current = await session.scalar(
        select(func.max(FeedbackPublicationRecord.sequence)).where(
            FeedbackPublicationRecord.response_id == response_id
        )
    )
    return (current or 0) + 1


async def _append_publication(
    session: AsyncSession,
    response: FeedbackResponse,
    *,
    action: str,
    actor: User,
    comment: str,
) -> None:
    session.add(
        FeedbackPublicationRecord(
            response_id=response.id,
            sequence=await _next_publication_sequence(session, response.id),
            action=action,
            actor_id=actor.id,
            actor_name=actor.full_name,
            actor_role=_actor_roles(actor),
            comment=comment,
        )
    )
    await session.flush()


async def _ensure_active_template(
    session: AsyncSession,
    course: Course,
    *,
    actor: User | None,
    now: datetime,
) -> FeedbackQuestionnaireTemplate:
    template = await session.scalar(
        select(FeedbackQuestionnaireTemplate)
        .where(
            FeedbackQuestionnaireTemplate.course_id == course.id,
            FeedbackQuestionnaireTemplate.status == "active",
        )
        .order_by(FeedbackQuestionnaireTemplate.version.desc())
        .limit(1)
    )
    if template is not None:
        return template

    highest = await session.scalar(
        select(func.max(FeedbackQuestionnaireTemplate.version)).where(
            FeedbackQuestionnaireTemplate.course_id == course.id
        )
    )
    feedback_settings = await get_feedback_defaults(session)
    template = FeedbackQuestionnaireTemplate(
        course_id=course.id,
        created_by_id=actor.id if actor is not None else None,
        version=(highest or 0) + 1,
        title=f"Course feedback - {course.code}",
        instructions=(
            feedback_settings.instructions
        ),
        questions=[dict(question) for question in feedback_settings.questions],
        status="active",
        published_at=now,
    )
    session.add(template)
    try:
        async with session.begin_nested():
            await session.flush()
    except IntegrityError as exc:
        template = await session.scalar(
            select(FeedbackQuestionnaireTemplate).where(
                FeedbackQuestionnaireTemplate.course_id == course.id,
                FeedbackQuestionnaireTemplate.status == "active",
            )
        )
        if template is None:
            raise AssessmentConflict(
                "A feedback questionnaire could not be provisioned for this course."
            ) from exc
    return template


async def _issue_feedback_request(
    session: AsyncSession,
    attendance: CourseAttendance,
    *,
    actor: User | None,
    now: datetime,
    force_new_token: bool = False,
) -> FeedbackRequest:
    course = attendance.course or await session.get(Course, attendance.course_id)
    assert course is not None
    template = await _ensure_active_template(session, course, actor=actor, now=now)
    feedback_settings = await get_feedback_defaults(session)

    request = attendance.feedback_request
    if request is None:
        request = FeedbackRequest(
            attendance_id=attendance.id,
            course_id=attendance.course_id,
            officer_id=attendance.officer_id,
            template_id=template.id,
            token=uuid.uuid4(),
            status=PENDING,
            expires_at=now + timedelta(hours=feedback_settings.link_expire_hours),
        )
        session.add(request)
        await session.flush()
        return request

    if request.status == SUBMITTED:
        raise AssessmentConflict(
            "This officer has already submitted feedback for the course."
        )

    expires_at = _as_aware(request.expires_at)
    if force_new_token or request.status == REVOKED or expires_at is None or expires_at <= now:
        request.token = uuid.uuid4()
        request.expires_at = now + timedelta(hours=feedback_settings.link_expire_hours)
        request.status = PENDING
        request.used_at = None
        await session.flush()
    return request


async def update_attendance(
    session: AsyncSession,
    attendance_id: uuid.UUID,
    payload: AttendanceUpdate,
    *,
    actor: User,
) -> AttendanceRead:
    row = await get_attendance(session, attendance_id)
    if row.assignment.status == "cancelled":
        raise AssessmentConflict(
            "Attendance cannot be recorded for a cancelled course assignment."
        )
    if (
        payload.completion_status is not None
        and payload.completion_status.value != row.completion_status
    ):
        existing_grade = await session.scalar(
            select(CourseGrade).where(
                CourseGrade.assignment_id == row.assignment_id
            )
        )
        if existing_grade is not None:
            raise AssessmentConflict(
                "Attendance completion cannot be changed after a course grade "
                "has been verified."
            )

    now = datetime.now(UTC)
    changed = False
    eligibility_changed = False

    if payload.attendance_status is not None:
        row.attendance_status = payload.attendance_status.value
        row.recorded_by_id = actor.id
        row.recorded_at = now
        changed = True

    if payload.completion_status is not None:
        target = payload.completion_status.value
        if target != row.completion_status:
            if target == "completed":
                row.completed_at = now
                await _issue_feedback_request(session, row, actor=actor, now=now)
            elif row.completion_status == "completed":
                if (
                    row.feedback_request is not None
                    and row.feedback_request.status == SUBMITTED
                ):
                    raise AssessmentConflict(
                        "Feedback has already been submitted; the completion "
                        "record can no longer be reversed."
                    )
                if (
                    row.feedback_request is not None
                    and row.feedback_request.status == PENDING
                ):
                    row.feedback_request.status = REVOKED
                row.completed_at = None
            row.completion_status = target
            changed = True
            eligibility_changed = True

    if payload.remarks is not None:
        row.remarks = payload.remarks
        changed = True

    if not changed:
        return attendance_read(row)

    if (
        payload.attendance_status is not None
        or payload.completion_status is not None
    ):
        row.recorded_by_id = actor.id
        row.recorded_at = now

    if eligibility_changed:
        await sync_course_record_from_attendance(session, row)

    await session.commit()
    if eligibility_changed:
        await invalidate_officer_eligibility()
    refreshed = await get_attendance(session, attendance_id)
    return attendance_read(refreshed)


async def reissue_feedback_link(
    session: AsyncSession,
    attendance_id: uuid.UUID,
    *,
    actor: User,
) -> FeedbackLinkRead:
    row = await get_attendance(session, attendance_id)
    if row.completion_status != "completed":
        raise AssessmentValidationError(
            "A feedback link can only be issued after the assignment is completed."
        )
    request = await _issue_feedback_request(
        session,
        row,
        actor=actor,
        now=datetime.now(UTC),
        force_new_token=True,
    )
    await session.commit()
    return _link_read(request) or FeedbackLinkRead(
        request_id=request.id,
        status=request.status,
        expires_at=request.expires_at,
        used_at=request.used_at,
        url=None,
    )


async def attendance_courses(
    session: AsyncSession,
) -> list[AttendanceCourseOverview]:
    rows = (
        await session.execute(
            select(
                CourseAttendance.course_id,
                CourseAttendance.attendance_status,
                CourseAttendance.completion_status,
                func.count(),
            ).group_by(
                CourseAttendance.course_id,
                CourseAttendance.attendance_status,
                CourseAttendance.completion_status,
            )
        )
    ).all()
    if not rows:
        return []

    counts: dict[uuid.UUID, dict[str, int]] = {}
    for course_id, attendance_status, completion_status, count in rows:
        bucket = counts.setdefault(course_id, {})
        bucket[attendance_status] = bucket.get(attendance_status, 0) + count
        bucket[completion_status] = bucket.get(completion_status, 0) + count
        bucket["total"] = bucket.get("total", 0) + count

    feedback_rows = (
        await session.execute(
            select(FeedbackRequest.course_id, FeedbackRequest.status, func.count())
            .group_by(FeedbackRequest.course_id, FeedbackRequest.status)
        )
    ).all()
    for course_id, feedback_status, count in feedback_rows:
        bucket = counts.setdefault(course_id, {})
        if feedback_status == PENDING:
            bucket["feedback_pending"] = bucket.get("feedback_pending", 0) + count
        elif feedback_status == SUBMITTED:
            bucket["feedback_submitted"] = (
                bucket.get("feedback_submitted", 0) + count
            )

    courses = (
        await session.scalars(
            select(Course)
            .where(Course.id.in_(counts.keys()))
            .order_by(Course.code)
        )
    ).all()

    return [
        AttendanceCourseOverview(
            course=CourseBrief.model_validate(course),
            summary=_attendance_summary(counts[course.id]),
        )
        for course in courses
    ]


def _template_read(template: FeedbackQuestionnaireTemplate) -> FeedbackTemplateRead:
    return FeedbackTemplateRead(
        id=template.id,
        course=CourseBrief.model_validate(template.course),
        version=template.version,
        title=template.title,
        instructions=template.instructions,
        questions=[
            FeedbackQuestion.model_validate(question)
            for question in template.questions
        ],
        status=template.status,
        published_at=template.published_at,
        created_by=(
            template.created_by.full_name if template.created_by is not None else None
        ),
        created_at=template.created_at,
    )


async def list_templates(
    session: AsyncSession, course_id: uuid.UUID
) -> list[FeedbackTemplateRead]:
    rows = (
        await session.scalars(
            select(FeedbackQuestionnaireTemplate)
            .where(FeedbackQuestionnaireTemplate.course_id == course_id)
            .options(
                selectinload(FeedbackQuestionnaireTemplate.course),
                selectinload(FeedbackQuestionnaireTemplate.created_by),
            )
            .order_by(FeedbackQuestionnaireTemplate.version.desc())
        )
    ).all()
    return [_template_read(row) for row in rows]


async def create_template(
    session: AsyncSession, payload: FeedbackTemplateCreate, *, actor: User
) -> FeedbackTemplateRead:
    course = await session.get(Course, payload.course_id)
    if course is None:
        raise CourseNotFound("Course record not found.")

    current = (
        await session.scalars(
            select(FeedbackQuestionnaireTemplate).where(
                FeedbackQuestionnaireTemplate.course_id == course.id,
                FeedbackQuestionnaireTemplate.status == "active",
            )
        )
    ).all()
    highest = await session.scalar(
        select(func.max(FeedbackQuestionnaireTemplate.version)).where(
            FeedbackQuestionnaireTemplate.course_id == course.id
        )
    )
    template = FeedbackQuestionnaireTemplate(
        course_id=course.id,
        created_by_id=actor.id,
        version=(highest or 0) + 1,
        title=payload.title,
        instructions=payload.instructions,
        questions=[
            question.model_dump(mode="json") for question in payload.questions
        ],
        status="active",
        published_at=datetime.now(UTC),
    )
    for previous in current:
        previous.status = "archived"
    session.add(template)
    await session.commit()
    refreshed = await session.scalar(
        select(FeedbackQuestionnaireTemplate)
        .where(FeedbackQuestionnaireTemplate.id == template.id)
        .options(
            selectinload(FeedbackQuestionnaireTemplate.course),
            selectinload(FeedbackQuestionnaireTemplate.created_by),
        )
    )
    assert refreshed is not None
    return _template_read(refreshed)


def _response_read(row: FeedbackResponse) -> FeedbackResponseRead:
    return FeedbackResponseRead(
        id=row.id,
        course=CourseBrief.model_validate(row.course),
        officer=OfficerSummary.model_validate(row.officer),
        status=row.status,
        template_title=row.template.title if row.template is not None else "",
        submitted_at=row.submitted_at,
        reviewed_by=row.reviewed_by.full_name if row.reviewed_by else None,
        reviewed_at=row.reviewed_at,
        published_by=row.published_by.full_name if row.published_by else None,
        published_at=row.published_at,
        internal_remarks=row.internal_remarks,
    )


def _publication_read(row: FeedbackPublicationRecord) -> FeedbackPublicationRead:
    return FeedbackPublicationRead(
        id=row.id,
        action=row.action,
        actor=row.actor_name,
        actor_role=row.actor_role,
        comment=row.comment,
        created_at=row.created_at,
    )


def feedback_response_detail(row: FeedbackResponse) -> FeedbackResponseDetail:
    base = _response_read(row)
    answers_by_question = {
        str(answer.get("question_id", "")): answer for answer in row.answers
    }
    questions_by_id = {
        str(question.get("id", "")): question for question in row.template.questions
    }
    return FeedbackResponseDetail(
        **base.model_dump(),
        answers=[
            FeedbackAnswerRead(
                question_id=question_id,
                prompt=str(question.get("prompt", "")),
                type=FeedbackQuestionType(str(question.get("type", "text"))),
                value=answers_by_question.get(question_id, {}).get("value"),
                required=bool(question.get("required", False)),
                scale_min=int(question.get("scale_min", 1) or 1),
                scale_max=int(question.get("scale_max", 5) or 5),
                options=[str(option) for option in question.get("options", [])],
            )
            for question_id, question in questions_by_id.items()
        ],
        history=[_publication_read(entry) for entry in row.publication_records],
    )


def _response_options() -> tuple[object, ...]:
    return (
        selectinload(FeedbackResponse.course),
        selectinload(FeedbackResponse.officer),
        selectinload(FeedbackResponse.template),
        selectinload(FeedbackResponse.reviewed_by),
        selectinload(FeedbackResponse.published_by),
        selectinload(FeedbackResponse.publication_records).selectinload(
            FeedbackPublicationRecord.actor
        ),
    )


async def get_feedback_response(
    session: AsyncSession, response_id: uuid.UUID
) -> FeedbackResponse:
    row = await session.scalar(
        select(FeedbackResponse)
        .where(FeedbackResponse.id == response_id)
        .options(*_response_options())
        .execution_options(populate_existing=True)
    )
    if row is None:
        raise FeedbackNotFound("Feedback submission not found.")
    return row


def _feedback_summary(counts: dict[str, int]) -> FeedbackSummary:
    return FeedbackSummary(
        total=sum(counts.values()),
        submitted=counts.get(SUBMITTED, 0),
        under_review=counts.get(UNDER_REVIEW, 0),
        published=counts.get(PUBLISHED, 0),
    )


async def list_feedback(
    session: AsyncSession,
    filters: FeedbackFilters,
    *,
    page: int,
    page_size: int,
) -> FeedbackListResponse:
    count_statement = select(
        FeedbackResponse.status, func.count()
    ).group_by(FeedbackResponse.status)
    statement = (
        select(FeedbackResponse)
        .join(Officer, FeedbackResponse.officer_id == Officer.id)
        .join(Course, FeedbackResponse.course_id == Course.id)
        .options(*_response_options())
    )
    if filters.course_id is not None:
        count_statement = count_statement.where(
            FeedbackResponse.course_id == filters.course_id
        )
        statement = statement.where(
            FeedbackResponse.course_id == filters.course_id
        )
    if filters.officer_id is not None:
        count_statement = count_statement.where(
            FeedbackResponse.officer_id == filters.officer_id
        )
        statement = statement.where(
            FeedbackResponse.officer_id == filters.officer_id
        )
    if filters.status:
        statement = statement.where(FeedbackResponse.status == filters.status)
    if filters.q:
        for term in filters.q.split():
            pattern = f"%{_escape_like(term)}%"
            statement = statement.where(
                or_(
                    Officer.service_number.ilike(pattern, escape="\\"),
                    Officer.first_name.ilike(pattern, escape="\\"),
                    Officer.middle_name.ilike(pattern, escape="\\"),
                    Officer.last_name.ilike(pattern, escape="\\"),
                    Course.code.ilike(pattern, escape="\\"),
                    Course.title.ilike(pattern, escape="\\"),
                )
            )

    counts = {
        status: count
        for status, count in (await session.execute(count_statement)).all()
    }
    status_order = case(
        (FeedbackResponse.status == SUBMITTED, 0),
        (FeedbackResponse.status == UNDER_REVIEW, 1),
        else_=2,
    )
    statement = statement.order_by(
        status_order, FeedbackResponse.submitted_at.desc(), FeedbackResponse.id
    )

    total = await session.scalar(
        select(func.count())
        .select_from(statement.order_by(None).subquery())
    )
    total = total or 0
    rows = (
        await session.scalars(
            statement.offset((page - 1) * page_size).limit(page_size)
        )
    ).all()
    pages = (total + page_size - 1) // page_size if total else 0

    return FeedbackListResponse(
        items=[_response_read(row) for row in rows],
        summary=_feedback_summary(counts),
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


async def start_feedback_review(
    session: AsyncSession,
    response_id: uuid.UUID,
    payload: FeedbackActionInput,
    *,
    actor: User,
) -> FeedbackResponseDetail:
    row = await get_feedback_response(session, response_id)
    if row.status != SUBMITTED:
        raise FeedbackTransitionError(
            "Only newly submitted feedback can enter review."
        )
    now = datetime.now(UTC)
    row.status = UNDER_REVIEW
    row.reviewed_by_id = actor.id
    row.reviewed_at = now
    await _append_publication(
        session,
        row,
        action="review_started",
        actor=actor,
        comment=payload.comment,
    )
    await session.commit()
    refreshed = await get_feedback_response(session, response_id)
    return feedback_response_detail(refreshed)


async def update_feedback_remarks(
    session: AsyncSession,
    response_id: uuid.UUID,
    payload: FeedbackRemarksInput,
    *,
    actor: User,
) -> FeedbackResponseDetail:
    row = await get_feedback_response(session, response_id)
    if row.status != UNDER_REVIEW:
        raise FeedbackTransitionError(
            "Internal remarks can only be added while feedback is under review."
        )
    if not payload.internal_remarks:
        raise AssessmentValidationError("Internal remarks cannot be empty.")
    row.internal_remarks = payload.internal_remarks
    row.reviewed_by_id = actor.id
    await _append_publication(
        session,
        row,
        action="remarks_updated",
        actor=actor,
        comment=payload.internal_remarks,
    )
    await session.commit()
    refreshed = await get_feedback_response(session, response_id)
    return feedback_response_detail(refreshed)


async def update_feedback_answers(
    session: AsyncSession,
    response_id: uuid.UUID,
    payload: FeedbackAnswersUpdateInput,
    *,
    actor: User,
) -> FeedbackResponseDetail:
    row = await get_feedback_response(session, response_id)
    if row.status != UNDER_REVIEW:
        raise FeedbackTransitionError(
            "Feedback answers can only be edited while the submission is under review."
        )

    updated_answers = _validate_answers(row.template.questions, payload.answers)
    current_values = {
        str(answer.get("question_id", "")): answer.get("value")
        for answer in row.answers
    }
    updated_values = {
        str(answer.get("question_id", "")): answer.get("value")
        for answer in updated_answers
    }
    if current_values == updated_values:
        raise AssessmentValidationError("Change at least one answer before saving.")

    now = datetime.now(UTC)
    row.answers = updated_answers
    row.reviewed_by_id = actor.id
    row.reviewed_at = now
    await _append_publication(
        session,
        row,
        action="answers_edited",
        actor=actor,
        comment=payload.comment,
    )
    await session.commit()
    refreshed = await get_feedback_response(session, response_id)
    return feedback_response_detail(refreshed)


async def publish_feedback(
    session: AsyncSession,
    response_id: uuid.UUID,
    payload: FeedbackActionInput,
    *,
    actor: User,
) -> FeedbackResponseDetail:
    row = await get_feedback_response(session, response_id)
    if row.status == SUBMITTED:
        raise FeedbackTransitionError(
            "Feedback must be reviewed before it can be published."
        )
    if row.status == PUBLISHED:
        raise FeedbackTransitionError("This feedback has already been published.")
    now = datetime.now(UTC)
    row.status = PUBLISHED
    row.published_by_id = actor.id
    row.published_at = now
    await _append_publication(
        session,
        row,
        action="published",
        actor=actor,
        comment=payload.comment,
    )
    await session.commit()
    refreshed = await get_feedback_response(session, response_id)
    return feedback_response_detail(refreshed)


async def _request_by_id(
    session: AsyncSession,
    request_id: uuid.UUID,
    officer_id: uuid.UUID,
) -> FeedbackRequest:
    request = await session.scalar(
        select(FeedbackRequest)
        .where(
            FeedbackRequest.id == request_id,
            FeedbackRequest.officer_id == officer_id,
        )
        .options(
            selectinload(FeedbackRequest.course),
            selectinload(FeedbackRequest.officer),
            selectinload(FeedbackRequest.template),
            selectinload(FeedbackRequest.attendance),
            selectinload(FeedbackRequest.response),
        )
        .execution_options(populate_existing=True)
    )
    if request is None:
        raise FeedbackLinkNotFound("Feedback request not found.")
    return request


def _guard_feedback_request(request: FeedbackRequest) -> None:
    if request.status == SUBMITTED or request.used_at is not None:
        raise FeedbackLinkUnavailable(
            "Feedback for this course has already been submitted."
        )
    if request.status == REVOKED:
        raise FeedbackLinkUnavailable("This feedback request has been revoked.")
    expires_at = _as_aware(request.expires_at)
    if expires_at is not None and expires_at <= datetime.now(UTC):
        raise FeedbackLinkUnavailable("The feedback submission period has expired.")


def _public_question(question: dict[str, object]) -> PublicFeedbackQuestion:
    return PublicFeedbackQuestion.model_validate(question)


def _feedback_form(request: FeedbackRequest) -> PublicFeedbackForm:
    template = request.template
    return PublicFeedbackForm(
        course_code=request.course.code,
        course_title=request.course.title,
        officer_name=request.officer.full_name,
        template_title=template.title,
        instructions=template.instructions,
        questions=[
            _public_question(question) for question in template.questions
        ],
        expires_at=request.expires_at,
    )


async def list_officer_feedback(
    session: AsyncSession, officer_id: uuid.UUID
) -> list[OfficerFeedbackTaskRead]:
    requests = (
        await session.scalars(
            select(FeedbackRequest)
            .where(FeedbackRequest.officer_id == officer_id)
            .options(
                selectinload(FeedbackRequest.course),
                selectinload(FeedbackRequest.template),
                selectinload(FeedbackRequest.response),
            )
            .order_by(FeedbackRequest.created_at.desc())
        )
    ).all()
    now = datetime.now(UTC)
    return [
        OfficerFeedbackTaskRead(
            request_id=request.id,
            course=CourseBrief.model_validate(request.course),
            template_title=request.template.title,
            status=request.status,
            expires_at=request.expires_at,
            submitted_at=request.response.submitted_at
            if request.response is not None
            else None,
            expired=(
                request.status == PENDING
                and (_as_aware(request.expires_at) or now) <= now
            ),
        )
        for request in requests
    ]


async def get_officer_feedback_form(
    session: AsyncSession,
    request_id: uuid.UUID,
    officer_id: uuid.UUID,
) -> PublicFeedbackForm:
    request = await _request_by_id(session, request_id, officer_id)
    _guard_feedback_request(request)
    return _feedback_form(request)


def _validate_answers(
    questions: list[dict[str, object]],
    answers: list[PublicFeedbackAnswer],
) -> list[dict[str, object]]:
    catalog = {str(question["id"]): question for question in questions}
    seen: set[str] = set()
    stored: list[dict[str, object]] = []
    for answer in answers:
        question = catalog.get(answer.question_id)
        if question is None:
            raise FeedbackSubmissionError(
                f"Question '{answer.question_id}' is not part of this questionnaire."
            )
        if answer.question_id in seen:
            raise FeedbackSubmissionError(
                "Each question may only be answered once."
            )
        seen.add(answer.question_id)
        question_type = str(question["type"])
        required = bool(question.get("required"))
        if question_type == "rating":
            if answer.rating is None:
                if required:
                    raise FeedbackSubmissionError(
                        f"A rating is required for '{question['prompt']}'."
                    )
                value: object = None
            else:
                low = int(question.get("scale_min", 1) or 1)
                high = int(question.get("scale_max", 5) or 5)
                if not low <= answer.rating <= high:
                    raise FeedbackSubmissionError(
                        f"The rating for '{question['prompt']}' must be between "
                        f"{low} and {high}."
                    )
                value = answer.rating
        elif question_type == "choice":
            options = [str(option) for option in question.get("options", [])]
            if not answer.choice and required:
                raise FeedbackSubmissionError(
                    f"Select one of the listed options for '{question['prompt']}'."
                )
            if answer.choice and answer.choice not in options:
                raise FeedbackSubmissionError(
                    f"Select one of the listed options for '{question['prompt']}'."
                )
            value = answer.choice or None
        else:
            text = (answer.text or "").strip()
            if required and not text:
                raise FeedbackSubmissionError(
                    f"A response is required for '{question['prompt']}'."
                )
            value = text or None
        stored.append(
            {
                "question_id": question["id"],
                "prompt": question["prompt"],
                "type": question_type,
                "value": value,
            }
        )

    missing = [
        str(question["id"])
        for question in questions
        if question.get("required") and str(question["id"]) not in seen
    ]
    if missing:
        raise FeedbackSubmissionError(
            "Answer all required questions before submitting."
        )
    return stored


async def submit_officer_feedback(
    session: AsyncSession,
    request_id: uuid.UUID,
    officer_id: uuid.UUID,
    payload: PublicFeedbackSubmission,
) -> PublicFeedbackReceipt:
    request = await _request_by_id(session, request_id, officer_id)
    _guard_feedback_request(request)

    stored = _validate_answers(request.template.questions, payload.answers)
    now = datetime.now(UTC)
    response = FeedbackResponse(
        request_id=request.id,
        course_id=request.course_id,
        officer_id=request.officer_id,
        template_id=request.template_id,
        answers=stored,
        status=SUBMITTED,
        submitted_at=now,
        internal_remarks="",
    )
    session.add(response)
    request.status = SUBMITTED
    request.used_at = now
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise AssessmentConflict(
            "Feedback for this course has already been submitted."
        ) from exc
    return PublicFeedbackReceipt(
        message="Your feedback has been submitted for administrative review.",
        submitted_at=now,
    )


def _grade_read(row: CourseGrade) -> CourseGradeRead:
    return CourseGradeRead(
        id=row.id,
        assignment_id=row.assignment_id,
        course=CourseBrief.model_validate(row.course),
        officer=OfficerSummary.model_validate(row.officer),
        grade=row.grade,
        score=row.score,
        remarks=row.remarks,
        verified_by=row.verified_by.full_name if row.verified_by else None,
        verified_at=row.verified_at,
        updated_at=row.updated_at,
    )


def _grade_summary(counts: dict[str, int]) -> GradeSummary:
    return GradeSummary(
        total=sum(counts.values()),
        distinction=counts.get("distinction", 0),
        merit=counts.get("merit", 0),
        pass_count=counts.get("pass", 0),
        fail=counts.get("fail", 0),
        incomplete=counts.get("incomplete", 0),
    )


async def list_grades(
    session: AsyncSession,
    filters: GradeFilters,
    *,
    page: int,
    page_size: int,
) -> CourseGradeListResponse:
    count_statement = select(
        CourseGrade.grade, func.count()
    ).group_by(CourseGrade.grade)
    statement = (
        select(CourseGrade)
        .join(Officer, CourseGrade.officer_id == Officer.id)
        .join(Course, CourseGrade.course_id == Course.id)
        .options(
            selectinload(CourseGrade.course),
            selectinload(CourseGrade.officer),
            selectinload(CourseGrade.verified_by),
        )
    )
    if filters.course_id is not None:
        count_statement = count_statement.where(
            CourseGrade.course_id == filters.course_id
        )
        statement = statement.where(CourseGrade.course_id == filters.course_id)
    if filters.officer_id is not None:
        count_statement = count_statement.where(
            CourseGrade.officer_id == filters.officer_id
        )
        statement = statement.where(CourseGrade.officer_id == filters.officer_id)
    if filters.grade:
        statement = statement.where(CourseGrade.grade == filters.grade)
    if filters.q:
        for term in filters.q.split():
            pattern = f"%{_escape_like(term)}%"
            statement = statement.where(
                or_(
                    Officer.service_number.ilike(pattern, escape="\\"),
                    Officer.first_name.ilike(pattern, escape="\\"),
                    Officer.middle_name.ilike(pattern, escape="\\"),
                    Officer.last_name.ilike(pattern, escape="\\"),
                    Course.code.ilike(pattern, escape="\\"),
                    Course.title.ilike(pattern, escape="\\"),
                )
            )

    counts = {
        grade: count
        for grade, count in (await session.execute(count_statement)).all()
    }
    statement = statement.order_by(
        CourseGrade.verified_at.desc(),
        Course.code,
        Officer.last_name,
        Officer.first_name,
    )

    total = await session.scalar(
        select(func.count())
        .select_from(statement.order_by(None).subquery())
    )
    total = total or 0
    rows = (
        await session.scalars(
            statement.offset((page - 1) * page_size).limit(page_size)
        )
    ).all()
    pages = (total + page_size - 1) // page_size if total else 0

    return CourseGradeListResponse(
        items=[_grade_read(row) for row in rows],
        summary=_grade_summary(counts),
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


async def sync_course_record_from_attendance(
    session: AsyncSession,
    attendance: CourseAttendance,
    *,
    grade: str | None = None,
) -> None:
    """Keep the eligibility history aligned with attendance and verified grade.

    Eligibility prerequisite and duplicate-course checks read this table, so a
    completed attendance without a record would leave the engine blind. A
    verified grade takes precedence over attendance completion.
    """
    existing_grade = None
    if grade is None:
        existing_grade = await session.scalar(
            select(CourseGrade).where(
                CourseGrade.assignment_id == attendance.assignment_id
            )
        )
    effective_grade = grade or (
        existing_grade.grade if existing_grade is not None else None
    )
    if effective_grade is not None:
        completed = effective_grade in COMPLETED_GRADES
        status = "completed" if completed else "failed"
    else:
        status = {
            "completed": "completed",
            "in_progress": "in_progress",
            "incomplete": "failed",
            "withdrawn": "withdrawn",
        }[attendance.completion_status]
        completed = status == "completed"

    completed_at = _as_aware(attendance.completed_at)
    completion_date = None
    if completed:
        completion_date = (
            to_local(completed_at).date()
            if completed_at is not None
            else local_today()
        )

    record = await session.scalar(
        select(OfficerCourseRecord)
        .where(OfficerCourseRecord.source_attendance_id == attendance.id)
        .order_by(
            OfficerCourseRecord.created_at.desc(), OfficerCourseRecord.id.desc()
        )
        .limit(1)
    )

    if record is None:
        session.add(
            OfficerCourseRecord(
                officer_id=attendance.officer_id,
                course_id=attendance.course_id,
                source="attendance",
                source_attendance_id=attendance.id,
                status=status,
                completion_date=completion_date,
                grade=effective_grade,
                remarks=(
                    "Recorded from verified course grade."
                    if effective_grade is not None
                    else "Recorded from attendance completion."
                ),
            )
        )
        return

    record.status = status
    record.completion_date = completion_date
    record.grade = effective_grade
    record.remarks = (
        "Recorded from verified course grade."
        if effective_grade is not None
        else "Recorded from attendance completion."
    )


async def upsert_grade(
    session: AsyncSession,
    assignment_id: uuid.UUID,
    payload: CourseGradeInput,
    *,
    actor: User,
) -> CourseGradeRead:
    assignment = await session.scalar(
        select(CourseAssignment).where(CourseAssignment.id == assignment_id)
    )
    if assignment is None:
        raise GradeNotFound("Course assignment not found.")

    attendance = await _load_attendance_for_assignment(session, assignment_id)
    if attendance.completion_status not in GRADABLE_COMPLETION_STATUSES:
        raise AssessmentValidationError(
            "Mark the assignment completed or incomplete before recording a grade."
        )
    if assignment.status == "cancelled":
        raise AssessmentValidationError(
            "A cancelled assignment cannot receive a course grade."
        )

    now = datetime.now(UTC)
    row = await session.scalar(
        select(CourseGrade).where(CourseGrade.assignment_id == assignment_id)
    )
    if row is None:
        row = CourseGrade(
            assignment_id=assignment.id,
            course_id=assignment.course_id,
            officer_id=assignment.officer_id,
            verified_by_id=actor.id,
            grade=payload.grade.value,
            score=payload.score,
            remarks=payload.remarks,
            verified_at=now,
        )
        session.add(row)
    else:
        row.grade = payload.grade.value
        row.score = payload.score
        row.remarks = payload.remarks
        row.verified_by_id = actor.id
        row.verified_at = now

    await sync_course_record_from_attendance(
        session,
        attendance,
        grade=payload.grade.value,
    )
    assignment.status = "completed"
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise AssessmentConflict(
            "A grade already exists for this officer on this course."
        ) from exc
    await invalidate_officer_eligibility()

    refreshed = await session.scalar(
        select(CourseGrade)
        .where(CourseGrade.assignment_id == assignment_id)
        .options(
            selectinload(CourseGrade.course),
            selectinload(CourseGrade.officer),
            selectinload(CourseGrade.verified_by),
        )
    )
    assert refreshed is not None
    return _grade_read(refreshed)
