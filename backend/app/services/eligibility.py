"""Run, persist, and report automated course eligibility assessments."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import case, delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.cache import invalidate_course_eligibility
from app.models.courses import Course
from app.models.eligibility import (
    CourseEligibilityEvaluation,
    CourseEligibilityException,
    OfficerCourseRecord,
)
from app.models.personnel import Officer
from app.models.user import User
from app.schemas.courses import CourseBrief
from app.schemas.eligibility import (
    CourseEligibilityEvaluationRead,
    CourseEligibilityExceptionCreate,
    CourseEligibilityExceptionRead,
    CourseEligibilityResultsResponse,
    EligibilityCategory,
    EligibilityCheckRead,
    EligibilitySummary,
)
from app.schemas.personnel import OfficerSummary
from app.services.audit import log_activity
from app.services.courses import CourseConflict, CourseValidationError
from app.services.eligibility_engine import EXCEPTION_APPROVED, evaluate_officer
from app.services.officers import OfficerNotFound


def _ensure_evaluable(course: Course) -> None:
    if course.status == "archived":
        raise CourseValidationError("Archived courses cannot be assessed.")
    rule = course.eligibility
    if rule is None or not rule.ranks or not rule.corps:
        raise CourseValidationError(
            "Complete the course eligibility rules before running an assessment."
        )


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def _load_officers(session: AsyncSession) -> list[Officer]:
    rows = await session.scalars(
        select(Officer)
        .where(Officer.is_active.is_(True))
        .order_by(Officer.last_name, Officer.first_name)
    )
    return list(rows)


async def _load_officer(session: AsyncSession, officer_id: uuid.UUID) -> Officer:
    officer = await session.scalar(
        select(Officer)
        .where(Officer.id == officer_id)
        .execution_options(populate_existing=True)
    )
    if officer is None:
        raise OfficerNotFound("Officer record not found.")
    return officer


async def _records_by_officer(
    session: AsyncSession, officer_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[OfficerCourseRecord]]:
    if not officer_ids:
        return {}
    rows = await session.scalars(
        select(OfficerCourseRecord).where(
            OfficerCourseRecord.officer_id.in_(officer_ids)
        )
    )
    grouped: dict[uuid.UUID, list[OfficerCourseRecord]] = {}
    for record in rows:
        grouped.setdefault(record.officer_id, []).append(record)
    return grouped


async def _latest_exceptions(
    session: AsyncSession, course_id: uuid.UUID, officer_ids: list[uuid.UUID]
) -> dict[uuid.UUID, CourseEligibilityException]:
    if not officer_ids:
        return {}
    rows = await session.scalars(
        select(CourseEligibilityException)
        .where(
            CourseEligibilityException.course_id == course_id,
            CourseEligibilityException.officer_id.in_(officer_ids),
        )
        .options(selectinload(CourseEligibilityException.approved_by))
        .order_by(
            CourseEligibilityException.created_at.desc(),
            CourseEligibilityException.id.desc(),
        )
    )
    latest: dict[uuid.UUID, CourseEligibilityException] = {}
    for row in rows:
        latest.setdefault(row.officer_id, row)
    return latest


async def _latest_exception(
    session: AsyncSession, course_id: uuid.UUID, officer_id: uuid.UUID
) -> CourseEligibilityException | None:
    return await session.scalar(
        select(CourseEligibilityException)
        .where(
            CourseEligibilityException.course_id == course_id,
            CourseEligibilityException.officer_id == officer_id,
        )
        .options(selectinload(CourseEligibilityException.approved_by))
        .order_by(
            CourseEligibilityException.created_at.desc(),
            CourseEligibilityException.id.desc(),
        )
        .limit(1)
    )


def apply_decision(
    row: CourseEligibilityEvaluation,
    decision,
    *,
    actor: User,
    now: datetime,
    exception: CourseEligibilityException | None,
) -> None:
    applied = exception if decision.category == EXCEPTION_APPROVED else None
    row.category = decision.category
    row.decision_reason = decision.reason
    row.checks = decision.checks_payload
    row.exception_reason = decision.exception_reason
    row.exception_approved_by = (
        applied.approved_by.full_name
        if applied is not None and applied.approved_by is not None
        else None
    )
    row.exception_approved_at = (
        (applied.created_at or now) if applied is not None else None
    )
    row.evaluated_at = now
    row.evaluated_by_id = actor.id


async def refresh_evaluation(
    session: AsyncSession,
    course: Course,
    officer: Officer,
    *,
    actor: User,
    now: datetime,
) -> CourseEligibilityEvaluation | None:
    """Recompute a stored screening result from current rules and officer data.

    Stored rows are snapshots. A nomination must not rely on a snapshot taken
    before a rule edit, a promotion, or a newly recorded course, so the
    decision is recomputed and updated in place when it has drifted.
    """
    row = await session.scalar(
        select(CourseEligibilityEvaluation).where(
            CourseEligibilityEvaluation.course_id == course.id,
            CourseEligibilityEvaluation.officer_id == officer.id,
        )
    )
    if row is None:
        return None

    records = (await _records_by_officer(session, [officer.id])).get(
        officer.id, []
    )
    exception = await _latest_exception(session, course.id, officer.id)
    decision = evaluate_officer(
        course,
        officer,
        records,
        exception,
        approver_name=(
            exception.approved_by.full_name
            if exception is not None and exception.approved_by is not None
            else None
        ),
    )
    if (
        row.category != decision.category
        or row.decision_reason != decision.reason
        or row.checks != decision.checks_payload
    ):
        apply_decision(
            row, decision, actor=actor, now=now, exception=exception
        )
    return row


async def run_course_eligibility(
    session: AsyncSession,
    course: Course,
    *,
    actor: User,
    page: int = 1,
    page_size: int = 20,
) -> CourseEligibilityResultsResponse:
    """Assess every active officer and return one bounded result page.

    Only active officers can be nominated, so inactive records are neither
    evaluated nor kept in the summary. The full roster is still written in one
    transaction; the response is paged so a large command does not stream tens
    of thousands of rows back to the dashboard.
    """
    _ensure_evaluable(course)

    officers = await _load_officers(session)
    officer_ids = [officer.id for officer in officers]
    records = await _records_by_officer(session, officer_ids)
    exceptions = await _latest_exceptions(session, course.id, officer_ids)
    existing = {
        row.officer_id: row
        for row in (
            await session.scalars(
                select(CourseEligibilityEvaluation).where(
                    CourseEligibilityEvaluation.course_id == course.id
                )
            )
        ).all()
    }

    await session.execute(
        delete(CourseEligibilityEvaluation)
        .where(
            CourseEligibilityEvaluation.course_id == course.id,
            CourseEligibilityEvaluation.officer_id.not_in(officer_ids),
        )
        .execution_options(synchronize_session=False)
    )

    now = datetime.now(UTC)
    for officer in officers:
        exception = exceptions.get(officer.id)
        decision = evaluate_officer(
            course,
            officer,
            records.get(officer.id, []),
            exception,
            approver_name=(
                exception.approved_by.full_name
                if exception is not None and exception.approved_by is not None
                else None
            ),
        )
        row = existing.get(officer.id)
        if row is None:
            row = CourseEligibilityEvaluation(
                course_id=course.id, officer_id=officer.id
            )
            session.add(row)
        apply_decision(
            row, decision, actor=actor, now=now, exception=exception
        )

    await session.commit()
    await invalidate_course_eligibility(course.id)
    return await get_eligibility_results(
        session, course, page=page, page_size=page_size
    )


async def get_eligibility_results(
    session: AsyncSession,
    course: Course,
    *,
    category: str | None = None,
    q: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> CourseEligibilityResultsResponse:
    counts_rows = (
        await session.execute(
            select(
                CourseEligibilityEvaluation.category,
                func.count(),
            )
            .where(CourseEligibilityEvaluation.course_id == course.id)
            .group_by(CourseEligibilityEvaluation.category)
        )
    ).all()
    counts = {key: value for key, value in counts_rows}
    summary = EligibilitySummary(
        total=sum(counts.values()),
        eligible=counts.get(EligibilityCategory.ELIGIBLE.value, 0),
        not_eligible=counts.get(EligibilityCategory.NOT_ELIGIBLE.value, 0),
        pending_verification=counts.get(
            EligibilityCategory.PENDING_VERIFICATION.value, 0
        ),
        exception_approved=counts.get(
            EligibilityCategory.EXCEPTION_APPROVED.value, 0
        ),
    )

    statement = (
        select(CourseEligibilityEvaluation)
        .join(CourseEligibilityEvaluation.officer)
        .where(CourseEligibilityEvaluation.course_id == course.id)
        .options(
            selectinload(CourseEligibilityEvaluation.officer),
            selectinload(CourseEligibilityEvaluation.evaluated_by),
        )
    )
    if category:
        statement = statement.where(
            CourseEligibilityEvaluation.category == category
        )
    if q:
        for term in q.split():
            pattern = f"%{_escape_like(term)}%"
            statement = statement.where(
                or_(
                    Officer.service_number.ilike(pattern, escape="\\"),
                    Officer.first_name.ilike(pattern, escape="\\"),
                    Officer.middle_name.ilike(pattern, escape="\\"),
                    Officer.last_name.ilike(pattern, escape="\\"),
                )
            )

    category_order = case(
        (
            CourseEligibilityEvaluation.category
            == EligibilityCategory.EXCEPTION_APPROVED.value,
            0,
        ),
        (
            CourseEligibilityEvaluation.category
            == EligibilityCategory.ELIGIBLE.value,
            1,
        ),
        (
            CourseEligibilityEvaluation.category
            == EligibilityCategory.PENDING_VERIFICATION.value,
            2,
        ),
        (
            CourseEligibilityEvaluation.category
            == EligibilityCategory.NOT_ELIGIBLE.value,
            3,
        ),
        else_=4,
    )
    statement = statement.order_by(
        category_order, Officer.last_name, Officer.first_name
    )

    total = await session.scalar(
        select(func.count()).select_from(statement.order_by(None).subquery())
    )
    total = total or 0
    rows = (
        await session.scalars(
            statement.offset((page - 1) * page_size).limit(page_size)
        )
    ).all()
    pages = (total + page_size - 1) // page_size if total else 0
    last_evaluated_at = await session.scalar(
        select(func.max(CourseEligibilityEvaluation.evaluated_at)).where(
            CourseEligibilityEvaluation.course_id == course.id
        )
    )

    return CourseEligibilityResultsResponse(
        course=CourseBrief.model_validate(course),
        summary=summary,
        items=[evaluation_read(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
        last_evaluated_at=last_evaluated_at,
    )


def evaluation_read(
    row: CourseEligibilityEvaluation,
) -> CourseEligibilityEvaluationRead:
    return CourseEligibilityEvaluationRead(
        id=row.id,
        officer=OfficerSummary.model_validate(row.officer),
        category=EligibilityCategory(row.category),
        decision_reason=row.decision_reason,
        exception_reason=row.exception_reason,
        exception_approved_by=row.exception_approved_by,
        exception_approved_at=row.exception_approved_at,
        checks=[
            EligibilityCheckRead.model_validate(check)
            for check in (row.checks or [])
        ],
        evaluated_at=row.evaluated_at,
        evaluated_by=(
            row.evaluated_by.full_name
            if row.evaluated_by is not None
            else None
        ),
    )


async def _reload_evaluation(
    session: AsyncSession, evaluation_id: uuid.UUID
) -> CourseEligibilityEvaluation:
    row = await session.scalar(
        select(CourseEligibilityEvaluation)
        .where(CourseEligibilityEvaluation.id == evaluation_id)
        .options(
            selectinload(CourseEligibilityEvaluation.officer),
            selectinload(CourseEligibilityEvaluation.evaluated_by),
        )
        .execution_options(populate_existing=True)
    )
    assert row is not None
    return row


async def approve_eligibility_exception(
    session: AsyncSession,
    course: Course,
    payload: CourseEligibilityExceptionCreate,
    *,
    actor: User,
) -> CourseEligibilityEvaluationRead:
    if course.status == "archived":
        raise CourseValidationError("Archived courses cannot be assessed.")

    officer = await _load_officer(session, payload.officer_id)
    evaluation = await session.scalar(
        select(CourseEligibilityEvaluation).where(
            CourseEligibilityEvaluation.course_id == course.id,
            CourseEligibilityEvaluation.officer_id == officer.id,
        )
    )
    if evaluation is None:
        raise CourseConflict(
            "Run the eligibility assessment before approving an exception."
        )
    if evaluation.category == EligibilityCategory.ELIGIBLE.value:
        raise CourseConflict(
            "The officer is already eligible; an exception is not required."
        )
    if evaluation.category == EligibilityCategory.EXCEPTION_APPROVED.value:
        raise CourseConflict("An exception is already approved for this officer.")

    now = datetime.now(UTC)
    exception = CourseEligibilityException(
        course_id=course.id,
        officer_id=officer.id,
        reason=payload.reason,
        approved_by_id=actor.id,
    )
    session.add(exception)
    await session.flush()

    records = (
        await _records_by_officer(session, [officer.id])
    ).get(officer.id, [])
    decision = evaluate_officer(
        course,
        officer,
        records,
        exception,
        approver_name=actor.full_name,
    )
    apply_decision(
        evaluation, decision, actor=actor, now=now, exception=exception
    )
    log_activity(
        session,
        actor=actor,
        action_type="eligibility.exception_approved",
        target_entity=f"Eligibility · {course.code} · {officer.full_name}",
        description=(
            f"{actor.full_name} approved an eligibility exception for "
            f"{officer.full_name} on {course.code}. Reason: {payload.reason}"
        ),
    )
    await session.commit()
    await invalidate_course_eligibility(course.id)

    refreshed = await _reload_evaluation(session, evaluation.id)
    return evaluation_read(refreshed)


async def list_eligibility_exceptions(
    session: AsyncSession, course: Course
) -> list[CourseEligibilityExceptionRead]:
    rows = await session.scalars(
        select(CourseEligibilityException)
        .where(CourseEligibilityException.course_id == course.id)
        .options(
            selectinload(CourseEligibilityException.officer),
            selectinload(CourseEligibilityException.approved_by),
        )
        .order_by(CourseEligibilityException.created_at.desc())
    )
    return [
        CourseEligibilityExceptionRead(
            id=row.id,
            course_id=row.course_id,
            officer_id=row.officer_id,
            officer_name=row.officer.full_name,
            reason=row.reason,
            approved_by=(
                row.approved_by.full_name
                if row.approved_by is not None
                else None
            ),
            created_at=row.created_at,
        )
        for row in rows
    ]


async def current_exception(
    session: AsyncSession, course_id: uuid.UUID, officer_id: uuid.UUID
) -> CourseEligibilityException | None:
    return await _latest_exception(session, course_id, officer_id)
