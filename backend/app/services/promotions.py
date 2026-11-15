"""Dedicated promotion workflow: append career history and recheck courses."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.cache import invalidate_officer_eligibility
from app.core.clock import local_today
from app.models.courses import Course
from app.models.eligibility import (
    CourseEligibilityEvaluation,
    CourseEligibilityException,
    OfficerCourseRecord,
)
from app.models.personnel import PromotionHistory, Rank, RankHistory
from app.models.user import User
from app.schemas.personnel import OfficerDetail, RankRead
from app.schemas.promotions import (
    OfficerPromotionRequest,
    OfficerPromotionResult,
    PromotionCourseFlag,
)
from app.services.audit import log_activity
from app.services.eligibility import apply_decision
from app.services.eligibility_engine import ELIGIBLE, current_rank_anchor, evaluate_officer
from app.services.officers import (
    OfficerConflict,
    OfficerValidationError,
    get_officer,
)


def _has_complete_rules(course: Course) -> bool:
    rule = course.eligibility
    return bool(rule and rule.ranks and rule.corps)


async def promote_officer(
    session: AsyncSession,
    officer_id: uuid.UUID,
    payload: OfficerPromotionRequest,
    *,
    actor: User,
) -> OfficerPromotionResult:
    officer = await get_officer(session, officer_id)
    if not officer.is_active:
        raise OfficerConflict("Archived officer records cannot be promoted.")

    new_rank = await session.get(Rank, payload.rank_id)
    if new_rank is None:
        raise OfficerValidationError("The selected rank does not exist.")

    previous_rank = officer.rank
    if new_rank.precedence <= previous_rank.precedence:
        raise OfficerConflict(
            "The selected rank must be senior to the officer's current rank."
        )

    effective_date = payload.effective_date
    anchor = current_rank_anchor(officer)
    if anchor is not None and effective_date < anchor:
        raise OfficerValidationError(
            "The promotion date cannot precede the start date of the current rank."
        )

    previous_rank_payload = RankRead.model_validate(previous_rank)
    previous_time_in_rank_days = (
        max((effective_date - anchor).days, 0) if anchor is not None else 0
    )
    now = datetime.now(UTC)

    prior_categories = {
        row.course_id: row.category
        for row in (
            await session.scalars(
                select(CourseEligibilityEvaluation).where(
                    CourseEligibilityEvaluation.officer_id == officer.id
                )
            )
        ).all()
    }

    officer.rank = new_rank
    officer.date_of_last_promotion = effective_date
    officer.rank_history.append(
        RankHistory(
            rank=new_rank,
            effective_date=effective_date,
            reference=payload.authority,
            remarks=payload.remarks
            or f"Promotion to {new_rank.title} recorded by {actor.full_name}.",
        )
    )
    officer.promotion_history.append(
        PromotionHistory(
            from_rank=previous_rank,
            to_rank=new_rank,
            effective_date=effective_date,
            promotion_type=payload.promotion_type,
            authority=payload.authority,
            remarks=payload.remarks,
        )
    )

    records = list(
        (
            await session.scalars(
                select(OfficerCourseRecord).where(
                    OfficerCourseRecord.officer_id == officer.id
                )
            )
        ).all()
    )
    courses = [
        course
        for course in (await session.scalars(select(Course))).all()
        if course.status != "archived" and _has_complete_rules(course)
    ]
    exceptions: dict[uuid.UUID, CourseEligibilityException] = {}
    evaluations: dict[uuid.UUID, CourseEligibilityEvaluation] = {}
    if courses:
        course_ids = [course.id for course in courses]
        exceptions = {
            row.course_id: row
            for row in (
                await session.scalars(
                    select(CourseEligibilityException)
                    .where(
                        CourseEligibilityException.officer_id == officer.id,
                        CourseEligibilityException.course_id.in_(course_ids),
                    )
                    .options(selectinload(CourseEligibilityException.approved_by))
                    .order_by(
                        CourseEligibilityException.created_at.desc(),
                        CourseEligibilityException.id.desc(),
                    )
                )
            ).all()
        }
        evaluations = {
            row.course_id: row
            for row in (
                await session.scalars(
                    select(CourseEligibilityEvaluation).where(
                        CourseEligibilityEvaluation.officer_id == officer.id,
                        CourseEligibilityEvaluation.course_id.in_(course_ids),
                    )
                )
            ).all()
        }

    newly_eligible: list[PromotionCourseFlag] = []
    reassessed = 0
    for course in courses:
        exception = exceptions.get(course.id)
        decision = evaluate_officer(
            course,
            officer,
            records,
            exception,
            today=local_today(),
            approver_name=(
                exception.approved_by.full_name
                if exception is not None and exception.approved_by is not None
                else None
            ),
        )
        row = evaluations.get(course.id)
        prior = prior_categories.get(course.id)
        if row is None:
            if decision.category != ELIGIBLE:
                continue
            row = CourseEligibilityEvaluation(
                course_id=course.id, officer_id=officer.id
            )
            session.add(row)
        apply_decision(row, decision, actor=actor, now=now, exception=exception)
        reassessed += 1
        if decision.category == ELIGIBLE and prior != ELIGIBLE:
            newly_eligible.append(
                PromotionCourseFlag(
                    course_id=course.id,
                    code=course.code,
                    title=course.title,
                    status=course.status,
                    category=decision.category,
                    reason=decision.reason,
                )
            )

    log_activity(
        session,
        actor=actor,
        action_type="officer.promoted",
        target_entity=f"Officer · {officer.service_number} · {officer.full_name}",
        description=(
            f"{actor.full_name} promoted {officer.full_name} from "
            f"{previous_rank.title} to {new_rank.title} "
            f"({payload.promotion_type}), effective {effective_date.isoformat()}. "
            f"{reassessed} course eligibility record(s) reassessed."
        ),
    )

    await session.commit()
    await invalidate_officer_eligibility()

    refreshed = await get_officer(session, officer.id)
    return OfficerPromotionResult(
        officer=OfficerDetail.model_validate(refreshed),
        previous_rank=previous_rank_payload,
        previous_promotion_date=anchor,
        previous_time_in_rank_days=previous_time_in_rank_days,
        effective_date=effective_date,
        time_in_rank_days=0,
        courses_reassessed=reassessed,
        newly_eligible_courses=newly_eligible,
    )
