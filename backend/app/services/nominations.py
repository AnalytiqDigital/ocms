"""Nomination workflow, audit trail, review queues, and assignment creation."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime

from sqlalchemy import case, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.cache import invalidate_course_eligibility
from app.core.clock import local_today
from app.core.permissions import PermissionCode, RoleCode
from app.models.assessment import CourseAttendance
from app.models.courses import Course
from app.models.eligibility import CourseEligibilityEvaluation
from app.models.personnel import Officer
from app.models.user import User
from app.models.workflow import (
    ACTIVE_NOMINATION_STATUSES,
    CourseAssignment,
    CourseNomination,
    NominationApprovalHistory,
)
from app.schemas.courses import CourseBrief
from app.schemas.eligibility import EligibilityCategory
from app.schemas.personnel import OfficerSummary
from app.schemas.workflow import (
    EligibleOfficerListResponse,
    NominationAction,
    NominationCreate,
    NominationDetail,
    NominationHistoryRead,
    NominationListResponse,
    NominationOverrideInjection,
    NominationOverrideRemoval,
    NominationRead,
    NominationStatus,
    NominationSummary,
)
from app.services.audit import log_activity
from app.services.courses import get_course
from app.services.eligibility import evaluation_read, refresh_evaluation
from app.services.officers import OfficerNotFound

NOMINATION_OPEN_COURSE_STATUSES = frozenset(
    {"published", "upcoming", "open_for_nomination"}
)
ELIGIBLE_CATEGORIES = frozenset(
    {EligibilityCategory.ELIGIBLE.value, EligibilityCategory.EXCEPTION_APPROVED.value}
)
MIN_DECISION_COMMENT = 10
OVERRIDE_BLOCKED_COURSE_STATUSES = frozenset({"archived", "completed", "cancelled"})
STAFF_NOMINATION_PERMISSIONS = (
    PermissionCode.NOMINATIONS_CREATE.value,
    PermissionCode.NOMINATIONS_REVIEW.value,
    PermissionCode.NOMINATIONS_APPROVE.value,
)


class NominationError(Exception):
    """Base class for nomination domain errors."""


class NominationNotFound(NominationError):
    pass


class NominationConflict(NominationError):
    pass


class NominationValidationError(NominationError):
    pass


class NominationTransitionError(NominationError):
    pass


class NominationPermissionError(NominationError):
    pass


ACTION_TARGETS: dict[str, str] = {
    NominationAction.SUBMITTED.value: NominationStatus.SUBMITTED.value,
    NominationAction.REVIEW_STARTED.value: NominationStatus.UNDER_REVIEW.value,
    NominationAction.RECOMMENDED.value: NominationStatus.RECOMMENDED.value,
    NominationAction.APPROVED.value: NominationStatus.APPROVED.value,
    NominationAction.REJECTED.value: NominationStatus.REJECTED.value,
    NominationAction.RETURNED.value: NominationStatus.RETURNED_FOR_CORRECTION.value,
    NominationAction.WITHDRAWN.value: NominationStatus.WITHDRAWN.value,
}

ACTION_ALLOWED_FROM: dict[str, frozenset[str]] = {
    NominationAction.SUBMITTED.value: frozenset(
        {NominationStatus.DRAFT.value, NominationStatus.RETURNED_FOR_CORRECTION.value}
    ),
    NominationAction.REVIEW_STARTED.value: frozenset(
        {NominationStatus.SUBMITTED.value}
    ),
    NominationAction.RECOMMENDED.value: frozenset(
        {NominationStatus.UNDER_REVIEW.value}
    ),
    NominationAction.APPROVED.value: frozenset({NominationStatus.RECOMMENDED.value}),
    NominationAction.REJECTED.value: frozenset(
        {NominationStatus.UNDER_REVIEW.value, NominationStatus.RECOMMENDED.value}
    ),
    NominationAction.RETURNED.value: frozenset(
        {
            NominationStatus.SUBMITTED.value,
            NominationStatus.UNDER_REVIEW.value,
            NominationStatus.RECOMMENDED.value,
        }
    ),
    NominationAction.WITHDRAWN.value: frozenset(
        {
            NominationStatus.DRAFT.value,
            NominationStatus.SUBMITTED.value,
            NominationStatus.UNDER_REVIEW.value,
            NominationStatus.RETURNED_FOR_CORRECTION.value,
        }
    ),
}

ACTION_PERMISSIONS: dict[str, PermissionCode] = {
    NominationAction.SUBMITTED.value: PermissionCode.NOMINATIONS_CREATE,
    NominationAction.REVIEW_STARTED.value: PermissionCode.NOMINATIONS_REVIEW,
    NominationAction.RECOMMENDED.value: PermissionCode.NOMINATIONS_REVIEW,
    NominationAction.APPROVED.value: PermissionCode.NOMINATIONS_APPROVE,
    NominationAction.REJECTED.value: PermissionCode.NOMINATIONS_APPROVE,
    NominationAction.RETURNED.value: PermissionCode.NOMINATIONS_REVIEW,
    NominationAction.WITHDRAWN.value: PermissionCode.NOMINATIONS_CREATE,
}

ACTION_ORDER: tuple[str, ...] = (
    NominationAction.SUBMITTED.value,
    NominationAction.REVIEW_STARTED.value,
    NominationAction.RECOMMENDED.value,
    NominationAction.APPROVED.value,
    NominationAction.REJECTED.value,
    NominationAction.RETURNED.value,
    NominationAction.WITHDRAWN.value,
)

ACTION_AUDIT_VERBS: dict[str, str] = {
    NominationAction.SUBMITTED.value: "submitted",
    NominationAction.REVIEW_STARTED.value: "started reviewing",
    NominationAction.RECOMMENDED.value: "recommended",
    NominationAction.APPROVED.value: "approved",
    NominationAction.REJECTED.value: "rejected",
    NominationAction.RETURNED.value: "returned",
    NominationAction.WITHDRAWN.value: "withdrew",
}


def _audit_target(course_code: str, officer_name: str) -> str:
    return f"Nomination · {course_code} · {officer_name}"



@dataclass(frozen=True, slots=True)
class NominationFilters:
    status: str | None = None
    course_id: uuid.UUID | None = None
    q: str | None = None


def available_actions(status: str, actor: User) -> list[str]:
    """The transition actions this actor may perform on a nomination now."""
    return [
        action
        for action in ACTION_ORDER
        if status in ACTION_ALLOWED_FROM[action]
        and actor.has_permission(ACTION_PERMISSIONS[action].value)
    ]


def is_self_service(actor: User) -> bool:
    """Officer accounts see only the nominations belonging to their own record."""
    return RoleCode.OFFICER.value in actor.role_codes and not any(
        actor.has_permission(code) for code in STAFF_NOMINATION_PERMISSIONS
    )


def ensure_nomination_visible(nomination: CourseNomination, actor: User) -> None:
    if is_self_service(actor) and nomination.officer.user_id != actor.id:
        raise NominationNotFound("Nomination record not found.")


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _actor_roles(actor: User) -> str:
    return ", ".join(sorted(role.name for role in actor.roles))


def _nomination_options() -> tuple[object, ...]:
    return (
        selectinload(CourseNomination.course),
        selectinload(CourseNomination.officer),
        selectinload(CourseNomination.nominated_by),
        selectinload(CourseNomination.approved_by),
        selectinload(CourseNomination.assignment),
        selectinload(CourseNomination.history).selectinload(
            NominationApprovalHistory.actor
        ),
    )


async def get_nomination(
    session: AsyncSession, nomination_id: uuid.UUID
) -> CourseNomination:
    nomination = await session.scalar(
        select(CourseNomination)
        .where(CourseNomination.id == nomination_id)
        .options(*_nomination_options())
        .execution_options(populate_existing=True)
    )
    if nomination is None:
        raise NominationNotFound("Nomination record not found.")
    return nomination


async def _load_officer(session: AsyncSession, officer_id: uuid.UUID) -> Officer:
    officer = await session.scalar(
        select(Officer).where(Officer.id == officer_id)
    )
    if officer is None:
        raise OfficerNotFound("Officer record not found.")
    return officer


def nomination_window_is_open(course: Course, *, today: date) -> bool:
    return (
        course.status in NOMINATION_OPEN_COURSE_STATUSES
        and (
            course.nomination_open_date is None
            or today >= course.nomination_open_date
        )
        and (
            course.nomination_close_date is None
            or today <= course.nomination_close_date
        )
    )


def _ensure_course_open(course: Course, *, today: date) -> None:
    if course.status == "archived":
        raise NominationValidationError(
            "Archived courses cannot receive nominations."
        )
    if course.status not in NOMINATION_OPEN_COURSE_STATUSES:
        raise NominationValidationError(
            "Nominations are only accepted for published, upcoming, or open "
            f"courses; this course is {course.status.replace('_', ' ')}."
        )
    if nomination_window_is_open(course, today=today):
        return
    if (
        course.nomination_open_date is not None
        and today < course.nomination_open_date
    ):
        raise NominationValidationError(
            "Nominations for this course open on "
            f"{course.nomination_open_date:%d %B %Y}; the window has not started."
        )
    if (
        course.nomination_close_date is not None
        and today > course.nomination_close_date
    ):
        raise NominationValidationError(
            "Nominations for this course closed on "
            f"{course.nomination_close_date:%d %B %Y}."
        )


async def _eligible_evaluation(
    session: AsyncSession,
    course: Course,
    officer: Officer,
    *,
    actor: User,
    now: datetime,
) -> CourseEligibilityEvaluation:
    evaluation = await refresh_evaluation(
        session, course, officer, actor=actor, now=now
    )
    if evaluation is None:
        raise NominationConflict(
            "Run the course eligibility assessment before nominating officers."
        )
    if evaluation.category not in ELIGIBLE_CATEGORIES:
        raise NominationConflict(
            "Only officers assessed as eligible or exception approved can be "
            f"nominated. {evaluation.decision_reason}"
        )
    return evaluation


async def _ensure_no_active_nomination(
    session: AsyncSession, course_id: uuid.UUID, officer_id: uuid.UUID
) -> None:
    existing = await session.scalar(
        select(CourseNomination).where(
            CourseNomination.course_id == course_id,
            CourseNomination.officer_id == officer_id,
            CourseNomination.status.in_(ACTIVE_NOMINATION_STATUSES),
        )
    )
    if existing is not None:
        raise NominationConflict(
            "This officer already has an active nomination for this course "
            f"({existing.status.replace('_', ' ')})."
        )


async def _next_history_sequence(
    session: AsyncSession, nomination_id: uuid.UUID
) -> int:
    current = await session.scalar(
        select(func.max(NominationApprovalHistory.sequence)).where(
            NominationApprovalHistory.nomination_id == nomination_id
        )
    )
    return (current or 0) + 1


async def _append_history(
    session: AsyncSession,
    nomination: CourseNomination,
    *,
    action: str,
    from_status: str | None,
    to_status: str,
    actor: User,
    comment: str,
) -> None:
    session.add(
        NominationApprovalHistory(
            nomination_id=nomination.id,
            sequence=await _next_history_sequence(session, nomination.id),
            action=action,
            from_status=from_status,
            to_status=to_status,
            actor_id=actor.id,
            actor_name=actor.full_name,
            actor_role=_actor_roles(actor),
            comment=comment,
        )
    )
    await session.flush()


async def _create_assignment(
    session: AsyncSession,
    nomination: CourseNomination,
    *,
    actor: User,
    now: datetime,
    remarks: str | None = None,
) -> CourseAssignment:
    course = nomination.course
    if course.slots is not None:
        occupied = await session.scalar(
            select(func.count())
            .select_from(CourseAssignment)
            .where(
                CourseAssignment.course_id == course.id,
                CourseAssignment.status != "cancelled",
            )
        )
        if (occupied or 0) >= course.slots:
            raise NominationConflict(
                f"Course capacity of {course.slots} is already filled. "
                "Cancel a roster entry or increase the course slots, then "
                "approve again."
            )

    existing = await session.scalar(
        select(CourseAssignment).where(
            CourseAssignment.course_id == nomination.course_id,
            CourseAssignment.officer_id == nomination.officer_id,
        )
    )
    if existing is not None:
        if existing.status != "cancelled":
            raise NominationConflict(
                "An active roster entry already exists for this officer on "
                "this course. Cancel it from the course roster, then approve "
                "again."
            )
        # A cancelled slot keeps its audit record; reinstating it avoids
        # violating the (course, officer) uniqueness constraint.
        existing.status = "assigned"
        existing.assigned_by_id = actor.id
        existing.assigned_at = now
        existing.nomination_id = nomination.id
        existing.remarks = remarks or (
            "Reinstated from an approved nomination after an earlier removal."
        )
        await session.flush()
        return existing

    assignment = CourseAssignment(
        course_id=nomination.course_id,
        officer_id=nomination.officer_id,
        nomination_id=nomination.id,
        assigned_by_id=actor.id,
        status="assigned",
        assigned_at=now,
        remarks=remarks or "Created automatically from an approved nomination.",
    )
    session.add(assignment)
    await session.flush()
    session.add(
        CourseAttendance(
            assignment_id=assignment.id,
            course_id=assignment.course_id,
            officer_id=assignment.officer_id,
            attendance_status="pending",
            completion_status="in_progress",
            remarks="",
        )
    )
    await session.flush()
    return assignment


async def _apply_transition(
    session: AsyncSession,
    nomination: CourseNomination,
    action: NominationAction,
    *,
    comment: str,
    actor: User,
    now: datetime,
) -> None:
    target = ACTION_TARGETS[action.value]
    current = nomination.status
    if current not in ACTION_ALLOWED_FROM[action.value]:
        raise NominationTransitionError(
            f"A nomination cannot move from {current.replace('_', ' ')} to "
            f"{target.replace('_', ' ')}."
        )
    if not actor.has_permission(ACTION_PERMISSIONS[action.value].value):
        raise NominationPermissionError(
            "You do not have permission to perform this workflow action."
        )
    if action.value in {
        NominationAction.REJECTED.value,
        NominationAction.RETURNED.value,
    } and len(comment) < MIN_DECISION_COMMENT:
        raise NominationValidationError(
            "Provide a decision comment of at least 10 characters when "
            "rejecting or returning a nomination."
        )

    if action.value == NominationAction.SUBMITTED.value:
        _ensure_course_open(nomination.course, today=local_today())
        if not nomination.officer.is_active:
            raise NominationValidationError(
                "Inactive officers cannot be nominated."
            )
        evaluation = await _eligible_evaluation(
            session,
            nomination.course,
            nomination.officer,
            actor=actor,
            now=now,
        )
        nomination.eligibility_category = evaluation.category
        nomination.eligibility_reason = evaluation.decision_reason
        nomination.submitted_at = now
    elif action.value == NominationAction.REVIEW_STARTED.value:
        if nomination.review_started_at is None:
            nomination.review_started_at = now
    elif action.value == NominationAction.APPROVED.value:
        await _create_assignment(session, nomination, actor=actor, now=now)
        nomination.approved_by_id = actor.id
        nomination.decided_at = now
        nomination.decision_comment = comment or None
    elif action.value == NominationAction.REJECTED.value:
        nomination.decided_at = now
        nomination.decision_comment = comment
    elif action.value == NominationAction.RETURNED.value:
        nomination.decision_comment = comment
    elif action.value == NominationAction.WITHDRAWN.value:
        nomination.withdrawn_at = now
        if comment:
            nomination.decision_comment = comment

    await _append_history(
        session,
        nomination,
        action=action.value,
        from_status=current,
        to_status=target,
        actor=actor,
        comment=comment,
    )
    nomination.status = target

    verb = ACTION_AUDIT_VERBS.get(action.value)
    if verb is not None:
        detail = f" Comment: {comment}" if comment else ""
        log_activity(
            session,
            actor=actor,
            action_type=f"nomination.{action.value}",
            target_entity=_audit_target(
                nomination.course.code, nomination.officer.full_name
            ),
            description=(
                f"{actor.full_name} {verb} the nomination for "
                f"{nomination.officer.full_name} on {nomination.course.code} "
                f"({current.replace('_', ' ')} → {target.replace('_', ' ')})."
                f"{detail}"
            ),
        )


async def create_nomination(
    session: AsyncSession, payload: NominationCreate, *, actor: User
) -> NominationDetail:
    now = datetime.now(UTC)
    course = await get_course(session, payload.course_id)
    _ensure_course_open(course, today=local_today())
    officer = await _load_officer(session, payload.officer_id)
    if not officer.is_active:
        raise NominationValidationError("Inactive officers cannot be nominated.")
    evaluation = await _eligible_evaluation(
        session, course, officer, actor=actor, now=now
    )
    await _ensure_no_active_nomination(session, course.id, officer.id)

    nomination = CourseNomination(
        course_id=course.id,
        officer_id=officer.id,
        nominated_by_id=actor.id,
        status=NominationStatus.DRAFT.value,
        justification=payload.justification,
        eligibility_category=evaluation.category,
        eligibility_reason=evaluation.decision_reason,
    )
    session.add(nomination)
    try:
        await session.flush()
        await _append_history(
            session,
            nomination,
            action=NominationAction.CREATED.value,
            from_status=None,
            to_status=NominationStatus.DRAFT.value,
            actor=actor,
            comment="",
        )
        log_activity(
            session,
            actor=actor,
            action_type="nomination.created",
            target_entity=_audit_target(course.code, officer.full_name),
            description=(
                f"{actor.full_name} created a nomination for {officer.full_name} "
                f"on {course.code}."
            ),
        )
        if payload.submit:
            await _apply_transition(
                session,
                nomination,
                NominationAction.SUBMITTED,
                comment="",
                actor=actor,
                now=now,
            )
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise NominationConflict(
            "This officer already has an active nomination for this course."
        ) from exc
    await invalidate_course_eligibility(course.id)

    refreshed = await get_nomination(session, nomination.id)
    return nomination_detail(refreshed, actor)


async def transition_nomination(
    session: AsyncSession,
    nomination_id: uuid.UUID,
    action: NominationAction,
    *,
    comment: str,
    actor: User,
) -> NominationDetail:
    nomination = await get_nomination(session, nomination_id)
    await _apply_transition(
        session,
        nomination,
        action,
        comment=comment,
        actor=actor,
        now=datetime.now(UTC),
    )
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise NominationConflict(
            "The workflow action could not be saved because of a conflicting record."
        ) from exc
    await invalidate_course_eligibility(nomination.course_id)

    refreshed = await get_nomination(session, nomination_id)
    return nomination_detail(refreshed, actor)


def _ensure_override_window(course: Course, *, today: date) -> None:
    """Manual overrides close once a course is finished or already delivering."""
    if course.status == "archived":
        raise NominationValidationError(
            "Archived courses cannot be changed by manual override."
        )
    if course.status in OVERRIDE_BLOCKED_COURSE_STATUSES:
        raise NominationValidationError(
            "Manual overrides are closed because this course is "
            f"{course.status.replace('_', ' ')}."
        )
    if course.start_date is not None and course.start_date < today:
        raise NominationValidationError(
            "The course has already started; manual overrides are only "
            "available before delivery begins."
        )


async def override_inject_nomination(
    session: AsyncSession,
    payload: NominationOverrideInjection,
    *,
    actor: User,
) -> NominationDetail:
    """Place an officer into a course regardless of the eligibility outcome."""
    now = datetime.now(UTC)
    course = await get_course(session, payload.course_id)
    _ensure_override_window(course, today=local_today())
    officer = await _load_officer(session, payload.officer_id)
    if not officer.is_active:
        raise NominationValidationError("Inactive officers cannot be nominated.")
    await _ensure_no_active_nomination(session, course.id, officer.id)

    target = (
        NominationStatus.APPROVED.value
        if payload.approve
        else NominationStatus.SUBMITTED.value
    )
    nomination = CourseNomination(
        course=course,
        officer=officer,
        nominated_by_id=actor.id,
        approved_by_id=actor.id if payload.approve else None,
        status=target,
        justification=payload.justification,
        decision_comment=payload.justification if payload.approve else None,
        eligibility_category=EligibilityCategory.EXCEPTION_APPROVED.value,
        eligibility_reason=(
            "Manual command override: eligibility screening bypassed. "
            f"{payload.justification}"
        ),
        submitted_at=now,
        decided_at=now if payload.approve else None,
    )
    session.add(nomination)
    try:
        await session.flush()
        if payload.approve:
            await _create_assignment(
                session,
                nomination,
                actor=actor,
                now=now,
                remarks=(
                    "Injected by manual command override; placed directly on "
                    "the course roster."
                ),
            )
        await _append_history(
            session,
            nomination,
            action=NominationAction.OVERRIDE_INJECTED.value,
            from_status=None,
            to_status=target,
            actor=actor,
            comment=payload.justification,
        )
        log_activity(
            session,
            actor=actor,
            action_type="nomination.override_injected",
            target_entity=_audit_target(course.code, officer.full_name),
            description=(
                f"{actor.full_name} injected {officer.full_name} into "
                f"{course.code} by manual command override "
                f"({'approved and rostered' if payload.approve else 'submitted'}). "
                f"Justification: {payload.justification}"
            ),
        )
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise NominationConflict(
            "This officer already has an active nomination for this course."
        ) from exc

    refreshed = await get_nomination(session, nomination.id)
    return nomination_detail(refreshed, actor)


async def override_remove_nomination(
    session: AsyncSession,
    payload: NominationOverrideRemoval,
    *,
    actor: User,
) -> NominationDetail:
    """Withdraw an officer before delivery starts, cancelling any roster entry."""
    now = datetime.now(UTC)
    course = await get_course(session, payload.course_id)
    _ensure_override_window(course, today=local_today())

    nomination = await session.scalar(
        select(CourseNomination)
        .where(
            CourseNomination.course_id == course.id,
            CourseNomination.officer_id == payload.officer_id,
            CourseNomination.status.in_(ACTIVE_NOMINATION_STATUSES),
        )
        .options(*_nomination_options())
        .execution_options(populate_existing=True)
    )
    if nomination is None:
        raise NominationNotFound(
            "No active nomination exists for this officer on the selected course."
        )

    assignment = nomination.assignment
    if assignment is not None:
        if assignment.status == "completed":
            raise NominationConflict(
                "A completed course assignment cannot be removed by override."
            )
        attendance = await session.scalar(
            select(CourseAttendance).where(
                CourseAttendance.assignment_id == assignment.id
            )
        )
        if attendance is not None and attendance.completion_status == "completed":
            raise NominationConflict(
                "An assignment with completed attendance cannot be removed."
            )
        assignment.status = "cancelled"
        assignment.remarks = (
            "Removed by manual command override: " f"{payload.justification}"
        )

    current = nomination.status
    nomination.status = NominationStatus.WITHDRAWN.value
    nomination.withdrawn_at = now
    nomination.decision_comment = payload.justification
    await _append_history(
        session,
        nomination,
        action=NominationAction.OVERRIDE_REMOVED.value,
        from_status=current,
        to_status=NominationStatus.WITHDRAWN.value,
        actor=actor,
        comment=payload.justification,
    )
    log_activity(
        session,
        actor=actor,
        action_type="nomination.override_removed",
        target_entity=_audit_target(
            nomination.course.code, nomination.officer.full_name
        ),
        description=(
            f"{actor.full_name} removed {nomination.officer.full_name} from "
            f"{nomination.course.code} by manual command override. "
            f"Justification: {payload.justification}"
        ),
    )
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise NominationConflict(
            "The override could not be saved because of a conflicting record."
        ) from exc

    refreshed = await get_nomination(session, nomination.id)
    return nomination_detail(refreshed, actor)


def _nomination_read(
    nomination: CourseNomination, actor: User
) -> NominationRead:
    return NominationRead(
        id=nomination.id,
        course=CourseBrief.model_validate(nomination.course),
        officer=OfficerSummary.model_validate(nomination.officer),
        status=NominationStatus(nomination.status),
        justification=nomination.justification,
        decision_comment=nomination.decision_comment,
        eligibility_category=EligibilityCategory(nomination.eligibility_category),
        eligibility_reason=nomination.eligibility_reason,
        nominated_by=(
            nomination.nominated_by.full_name
            if nomination.nominated_by is not None
            else None
        ),
        approved_by=(
            nomination.approved_by.full_name
            if nomination.approved_by is not None
            else None
        ),
        submitted_at=nomination.submitted_at,
        review_started_at=nomination.review_started_at,
        decided_at=nomination.decided_at,
        withdrawn_at=nomination.withdrawn_at,
        created_at=nomination.created_at,
        updated_at=nomination.updated_at,
        available_actions=[
            NominationAction(action)
            for action in available_actions(nomination.status, actor)
        ],
        assignment_id=(
            nomination.assignment.id
            if nomination.assignment is not None
            else None
        ),
    )


def nomination_detail(
    nomination: CourseNomination, actor: User
) -> NominationDetail:
    base = _nomination_read(nomination, actor)
    return NominationDetail(
        **base.model_dump(),
        history=[
            NominationHistoryRead(
                id=entry.id,
                action=NominationAction(entry.action),
                from_status=(
                    NominationStatus(entry.from_status)
                    if entry.from_status is not None
                    else None
                ),
                to_status=NominationStatus(entry.to_status),
                actor=entry.actor_name,
                actor_role=entry.actor_role,
                comment=entry.comment,
                created_at=entry.created_at,
            )
            for entry in nomination.history
        ],
    )


def _summary(counts: dict[str, int]) -> NominationSummary:
    return NominationSummary(
        total=sum(counts.values()),
        draft=counts.get(NominationStatus.DRAFT.value, 0),
        submitted=counts.get(NominationStatus.SUBMITTED.value, 0),
        under_review=counts.get(NominationStatus.UNDER_REVIEW.value, 0),
        recommended=counts.get(NominationStatus.RECOMMENDED.value, 0),
        approved=counts.get(NominationStatus.APPROVED.value, 0),
        rejected=counts.get(NominationStatus.REJECTED.value, 0),
        returned_for_correction=counts.get(
            NominationStatus.RETURNED_FOR_CORRECTION.value, 0
        ),
        withdrawn=counts.get(NominationStatus.WITHDRAWN.value, 0),
    )


async def list_nominations(
    session: AsyncSession,
    filters: NominationFilters,
    *,
    page: int,
    page_size: int,
    actor: User,
) -> NominationListResponse:
    self_service = is_self_service(actor)
    count_statement = select(
        CourseNomination.status, func.count()
    ).group_by(CourseNomination.status)
    if self_service:
        count_statement = count_statement.join(
            Officer, CourseNomination.officer_id == Officer.id
        ).where(Officer.user_id == actor.id)
    if filters.course_id is not None:
        count_statement = count_statement.where(
            CourseNomination.course_id == filters.course_id
        )
    counts = {
        status: count
        for status, count in (await session.execute(count_statement)).all()
    }

    statement = (
        select(CourseNomination)
        .join(Officer, CourseNomination.officer_id == Officer.id)
        .join(Course, CourseNomination.course_id == Course.id)
        .options(*_nomination_options())
    )
    if self_service:
        statement = statement.where(Officer.user_id == actor.id)
    if filters.status:
        statement = statement.where(CourseNomination.status == filters.status)
    if filters.course_id is not None:
        statement = statement.where(
            CourseNomination.course_id == filters.course_id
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

    status_order = case(
        (CourseNomination.status == NominationStatus.SUBMITTED.value, 0),
        (CourseNomination.status == NominationStatus.UNDER_REVIEW.value, 1),
        (CourseNomination.status == NominationStatus.RECOMMENDED.value, 2),
        (
            CourseNomination.status
            == NominationStatus.RETURNED_FOR_CORRECTION.value,
            3,
        ),
        (CourseNomination.status == NominationStatus.DRAFT.value, 4),
        (CourseNomination.status == NominationStatus.APPROVED.value, 5),
        (CourseNomination.status == NominationStatus.REJECTED.value, 6),
        (CourseNomination.status == NominationStatus.WITHDRAWN.value, 7),
        else_=8,
    )
    statement = statement.order_by(
        status_order, CourseNomination.updated_at.desc(), CourseNomination.id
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

    return NominationListResponse(
        items=[_nomination_read(row, actor) for row in rows],
        summary=_summary(counts),
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


async def list_eligible_officers(
    session: AsyncSession,
    course: Course,
    *,
    q: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> EligibleOfficerListResponse:
    active_nominations = select(CourseNomination.officer_id).where(
        CourseNomination.course_id == course.id,
        CourseNomination.status.in_(ACTIVE_NOMINATION_STATUSES),
    )
    statement = (
        select(CourseEligibilityEvaluation)
        .join(Officer, CourseEligibilityEvaluation.officer_id == Officer.id)
        .where(
            CourseEligibilityEvaluation.course_id == course.id,
            CourseEligibilityEvaluation.category.in_(ELIGIBLE_CATEGORIES),
            Officer.is_active.is_(True),
            ~CourseEligibilityEvaluation.officer_id.in_(active_nominations),
        )
        .options(selectinload(CourseEligibilityEvaluation.officer))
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
    statement = statement.order_by(Officer.last_name, Officer.first_name)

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

    return EligibleOfficerListResponse(
        course=CourseBrief.model_validate(course),
        nomination_open=nomination_window_is_open(course, today=local_today()),
        items=[evaluation_read(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )
