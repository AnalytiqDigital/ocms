"""Career-progression gap analysis and bulk nomination.

The overdue test is evaluated in SQL so the database can use the rank/course
indexes instead of streaming every officer into Python. ``time_in_rank`` is not
stored: it is derived from the last promotion date, then the latest rank-history
entry, then the commissioning date, and expressed as whole months for the
current dialect.

An officer is overdue for a rule when **all** of the following hold:

* the officer is active and not soft-deleted,
* their current rank is the rule's rank and the rule is active,
* their derived tenure has reached ``max_time_in_rank_months``,
* no completed course record exists for the rule's course, and
* the course is not already in their active nomination pipeline.

Bulk nomination reuses the ordinary nomination service, so every officer still
passes eligibility screening, capacity and duplicate checks. Failures are
reported per officer instead of aborting the batch.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime

from sqlalchemy import Integer, Select, case, cast, delete, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import local_today
from app.models.courses import Course
from app.models.eligibility import OfficerCourseRecord
from app.models.personnel import Officer, Rank, RankHistory
from app.models.progression import CareerProgressionRule
from app.models.user import User
from app.models.workflow import ACTIVE_NOMINATION_STATUSES, CourseNomination
from app.schemas.gaps import (
    BulkNominationRequest,
    BulkNominationResponse,
    BulkNominationResultItem,
    CareerGapRow,
    CareerRuleRead,
    CareerRuleReplace,
    CohortGapSummary,
    CourseGapSummary,
    GapAnalysisResponse,
    GapCourseOption,
    GapCourseRef,
    RankGapSummary,
)
from app.schemas.personnel import OfficerSummary
from app.schemas.workflow import NominationCreate
from app.services.audit import log_activity
from app.services.courses import get_course
from app.services.nominations import (
    NOMINATION_OPEN_COURSE_STATUSES,
    NominationError,
    create_nomination,
)
from app.services.officers import OfficerNotFound

MAX_PAGE_SIZE = 100
MAX_COHORTS = 12
MAX_BULK_OFFICERS = 100


class GapAnalysisError(Exception):
    """Base class for progression-rule and bulk-nomination errors."""


class GapRuleValidationError(GapAnalysisError):
    pass


class GapBulkNominationError(GapAnalysisError):
    pass


@dataclass(frozen=True, slots=True)
class GapFilters:
    rank_id: uuid.UUID | None = None
    course_id: uuid.UUID | None = None
    corps_id: uuid.UUID | None = None
    intake_number: str | None = None
    min_months_overdue: int = 0
    q: str | None = None


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _dialect_name(session: AsyncSession) -> str:
    bind = session.get_bind()
    dialect = getattr(bind, "dialect", None)
    return getattr(dialect, "name", "postgresql")


def _base_tenure_date():
    latest_rank = (
        select(func.max(RankHistory.effective_date))
        .where(
            RankHistory.officer_id == Officer.id,
            RankHistory.deleted_at.is_(None),
        )
        .correlate(Officer)
        .scalar_subquery()
    )
    return func.coalesce(
        Officer.date_of_last_promotion, latest_rank, Officer.date_commissioned
    )


def _months_in_rank_expression(session: AsyncSession):
    base = _base_tenure_date()
    today = func.current_date()
    if _dialect_name(session) == "sqlite":
        years = cast(func.strftime("%Y", today), Integer) - cast(
            func.strftime("%Y", base), Integer
        )
        months = cast(func.strftime("%m", today), Integer) - cast(
            func.strftime("%m", base), Integer
        )
        day_penalty = case(
            (
                cast(func.strftime("%d", today), Integer)
                < cast(func.strftime("%d", base), Integer),
                1,
            ),
            else_=0,
        )
        return years * 12 + months - day_penalty

    years = cast(func.date_part("year", today), Integer) - cast(
        func.date_part("year", base), Integer
    )
    months = cast(func.date_part("month", today), Integer) - cast(
        func.date_part("month", base), Integer
    )
    day_penalty = case(
        (
            cast(func.date_part("day", today), Integer)
            < cast(func.date_part("day", base), Integer),
            1,
        ),
        else_=0,
    )
    return years * 12 + months - day_penalty


def _core_joins(statement: Select) -> Select:
    return (
        statement.join(
            CareerProgressionRule,
            CareerProgressionRule.rank_id == Officer.rank_id,
        )
        .join(Rank, Rank.id == Officer.rank_id)
        .join(Course, Course.id == CareerProgressionRule.course_id)
    )


def _conditions(filters: GapFilters, months) -> list:
    completed = exists().where(
        OfficerCourseRecord.officer_id == Officer.id,
        OfficerCourseRecord.course_id == CareerProgressionRule.course_id,
        OfficerCourseRecord.status == "completed",
        OfficerCourseRecord.deleted_at.is_(None),
    )
    nominated = exists().where(
        CourseNomination.officer_id == Officer.id,
        CourseNomination.course_id == CareerProgressionRule.course_id,
        CourseNomination.status.in_(ACTIVE_NOMINATION_STATUSES),
        CourseNomination.deleted_at.is_(None),
    )
    overdue_by = months - CareerProgressionRule.max_time_in_rank_months

    conditions = [
        Officer.deleted_at.is_(None),
        Officer.is_active.is_(True),
        CareerProgressionRule.deleted_at.is_(None),
        CareerProgressionRule.is_active.is_(True),
        Course.deleted_at.is_(None),
        months.is_not(None),
        overdue_by >= max(filters.min_months_overdue, 0),
        ~completed,
        ~nominated,
    ]
    if filters.rank_id is not None:
        conditions.append(Officer.rank_id == filters.rank_id)
    if filters.course_id is not None:
        conditions.append(CareerProgressionRule.course_id == filters.course_id)
    if filters.corps_id is not None:
        conditions.append(Officer.corps_id == filters.corps_id)
    if filters.intake_number:
        conditions.append(Officer.intake_number == filters.intake_number.strip().upper())
    if filters.q:
        for term in filters.q.split():
            pattern = f"%{_escape_like(term)}%"
            conditions.append(
                or_(
                    Officer.service_number.ilike(pattern, escape="\\"),
                    Officer.first_name.ilike(pattern, escape="\\"),
                    Officer.last_name.ilike(pattern, escape="\\"),
                )
            )
    return conditions


async def analyze_gaps(
    session: AsyncSession,
    filters: GapFilters,
    *,
    page: int = 1,
    page_size: int = 20,
) -> GapAnalysisResponse:
    page_size = min(max(page_size, 1), MAX_PAGE_SIZE)
    months = _months_in_rank_expression(session)
    conditions = _conditions(filters, months)
    overdue_by = months - CareerProgressionRule.max_time_in_rank_months

    rows_statement = _core_joins(
        select(Officer, CareerProgressionRule, Course, months.label("months_in_rank"))
    ).where(*conditions)
    total = await session.scalar(
        select(func.count()).select_from(rows_statement.order_by(None).subquery())
    )
    total = total or 0
    rows = (
        await session.execute(
            rows_statement.order_by(
                overdue_by.desc(),
                Rank.precedence.desc(),
                Officer.last_name,
                Officer.first_name,
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()

    items: list[CareerGapRow] = []
    for officer, rule, course, tenure in rows:
        tenure = int(tenure)
        items.append(
            CareerGapRow(
                officer=OfficerSummary.model_validate(officer),
                rule_id=rule.id,
                course=GapCourseRef.model_validate(course),
                max_time_in_rank_months=rule.max_time_in_rank_months,
                months_in_rank=tenure,
                months_overdue=tenure - rule.max_time_in_rank_months,
                cohort_label=f"{officer.rank.title} · Intake {officer.intake_number}",
            )
        )

    pages = (total + page_size - 1) // page_size if total else 0

    overdue_officers = await session.scalar(
        _core_joins(
            select(func.count(func.distinct(Officer.id))).select_from(Officer)
        ).where(*conditions)
    )

    rank_rows = (
        await session.execute(
            _core_joins(
                select(
                    Officer.rank_id,
                    Rank.title,
                    Rank.precedence,
                    func.count(func.distinct(Officer.id)),
                    func.count(),
                ).select_from(Officer)
            )
            .where(*conditions)
            .group_by(Officer.rank_id, Rank.title, Rank.precedence)
            .order_by(
                func.count().desc(), Rank.precedence.desc(), Rank.title
            )
        )
    ).all()
    by_rank = [
        RankGapSummary(
            rank_id=rank_id,
            rank_title=title,
            officers=officers,
            gaps=gaps,
        )
        for rank_id, title, _precedence, officers, gaps in rank_rows
    ]

    course_rows = (
        await session.execute(
            _core_joins(
                select(
                    CareerProgressionRule.course_id,
                    Course.code,
                    Course.title,
                    func.count(func.distinct(Officer.id)),
                    func.count(),
                ).select_from(Officer)
            )
            .where(*conditions)
            .group_by(
                CareerProgressionRule.course_id, Course.code, Course.title
            )
            .order_by(func.count().desc(), Course.code)
        )
    ).all()
    by_course = [
        CourseGapSummary(
            course_id=course_id,
            course_code=code,
            course_title=title,
            officers=officers,
            gaps=gaps,
        )
        for course_id, code, title, officers, gaps in course_rows
    ]

    cohort_rows = (
        await session.execute(
            _core_joins(
                select(
                    Officer.rank_id,
                    Rank.title,
                    Officer.intake_number,
                    func.count(func.distinct(Officer.id)),
                    func.count(),
                ).select_from(Officer)
            )
            .where(*conditions)
            .group_by(Officer.rank_id, Rank.title, Officer.intake_number)
            .order_by(
                func.count(func.distinct(Officer.id)).desc(),
                # Not a grouped column, so it has to be aggregated for
                # PostgreSQL; precedence is constant within a rank.
                func.min(Rank.precedence).desc(),
                Officer.intake_number,
            )
            .limit(MAX_COHORTS)
        )
    ).all()
    cohorts = [
        CohortGapSummary(
            rank_id=rank_id,
            rank_title=title,
            intake_number=intake,
            officers=officers,
            gaps=gaps,
        )
        for rank_id, title, intake, officers, gaps in cohort_rows
    ]

    return GapAnalysisResponse(
        items=items,
        total=total,
        overdue_officers=overdue_officers or 0,
        page=page,
        page_size=page_size,
        pages=pages,
        by_rank=by_rank,
        by_course=by_course,
        cohorts=cohorts,
        generated_at=datetime.now(UTC),
    )


def _rule_read(rule: CareerProgressionRule) -> CareerRuleRead:
    return CareerRuleRead(
        id=rule.id,
        rank_id=rule.rank_id,
        course_id=rule.course_id,
        max_time_in_rank_months=rule.max_time_in_rank_months,
        title=rule.title,
        rationale=rule.rationale,
        is_active=rule.is_active,
        rank_title=rule.rank.title if rule.rank else "",
        rank_code=rule.rank.code if rule.rank else "",
        course_code=rule.course.code if rule.course else "",
        course_title=rule.course.title if rule.course else "",
    )


async def list_progression_rules(
    session: AsyncSession,
) -> list[CareerRuleRead]:
    rules = (
        await session.scalars(
            select(CareerProgressionRule)
            .join(Rank, Rank.id == CareerProgressionRule.rank_id)
            .join(Course, Course.id == CareerProgressionRule.course_id)
            .where(
                CareerProgressionRule.deleted_at.is_(None),
                Course.deleted_at.is_(None),
            )
            .order_by(Rank.precedence, Course.title)
        )
    ).all()
    return [_rule_read(rule) for rule in rules]


async def replace_progression_rules(
    session: AsyncSession,
    payload: CareerRuleReplace,
    *,
    actor: User,
) -> list[CareerRuleRead]:
    rank_ids = {rule.rank_id for rule in payload.rules}
    course_ids = {rule.course_id for rule in payload.rules}
    ranks = {
        rank.id: rank
        for rank in (
            await session.scalars(select(Rank).where(Rank.id.in_(rank_ids)))
        ).all()
    } if rank_ids else {}
    courses = {
        course.id: course
        for course in (
            await session.scalars(
                select(Course).where(
                    Course.id.in_(course_ids), Course.deleted_at.is_(None)
                )
            )
        ).all()
    } if course_ids else {}

    missing_ranks = rank_ids - set(ranks)
    if missing_ranks:
        raise GapRuleValidationError("One or more selected ranks no longer exist.")
    missing_courses = course_ids - set(courses)
    if missing_courses:
        raise GapRuleValidationError("One or more selected courses no longer exist.")

    # Rules are configuration, not personnel history, so replacing the rulebook
    # hard-deletes the previous rows; soft deleting would keep the rank/course
    # uniqueness occupied and block re-adding the same pair.
    await session.execute(delete(CareerProgressionRule))

    for entry in payload.rules:
        session.add(
            CareerProgressionRule(
                rank_id=entry.rank_id,
                course_id=entry.course_id,
                max_time_in_rank_months=entry.max_time_in_rank_months,
                title=entry.title,
                rationale=entry.rationale,
                is_active=entry.is_active,
            )
        )

    log_activity(
        session,
        actor=actor,
        action_type="eligibility.gap_rules_updated",
        target_entity="Career progression rulebook",
        description=(
            f"{actor.full_name} replaced the mandatory career-progression "
            f"rulebook with {len(payload.rules)} rule(s)."
        ),
    )
    await session.commit()
    return await list_progression_rules(session)


def _nomination_open(course: Course, today: date) -> bool:
    if course.status not in NOMINATION_OPEN_COURSE_STATUSES:
        return False
    if course.nomination_open_date is not None and today < course.nomination_open_date:
        return False
    if course.nomination_close_date is not None and today > course.nomination_close_date:
        return False
    return True


async def list_gap_courses(
    session: AsyncSession, *, scope: str = "nomination"
) -> list[GapCourseOption]:
    statement = select(Course).where(Course.deleted_at.is_(None))
    if scope != "catalogue":
        statement = statement.where(Course.status.in_(NOMINATION_OPEN_COURSE_STATUSES))
    statement = statement.order_by(
        Course.start_date.is_(None), Course.start_date, Course.title
    )
    courses = (await session.scalars(statement)).all()
    today = local_today()
    return [
        GapCourseOption(
            id=course.id,
            code=course.code,
            title=course.title,
            status=course.status,
            start_date=course.start_date,
            nomination_open_date=course.nomination_open_date,
            nomination_close_date=course.nomination_close_date,
            slots=course.slots,
            nomination_open=_nomination_open(course, today),
        )
        for course in courses
    ]


async def bulk_nominate(
    session: AsyncSession,
    payload: BulkNominationRequest,
    *,
    actor: User,
) -> BulkNominationResponse:
    if len(payload.officer_ids) > MAX_BULK_OFFICERS:
        raise GapBulkNominationError(
            f"Select at most {MAX_BULK_OFFICERS} officers per bulk nomination."
        )
    course = await get_course(session, payload.course_id)
    officers = {
        officer.id: officer
        for officer in (
            await session.scalars(
                select(Officer).where(
                    Officer.id.in_(payload.officer_ids),
                    Officer.deleted_at.is_(None),
                )
            )
        ).all()
    }

    course_ref = GapCourseRef.model_validate(course)
    course_id = course.id
    # Snapshot names before the loop: a rollback for one rejected officer
    # expires every instance in the session, and reading them afterwards would
    # trigger lazy IO outside greenlet context.
    identities = {
        officer.id: (officer.service_number, officer.full_name)
        for officer in officers.values()
    }

    results: list[BulkNominationResultItem] = []
    nominated = 0
    for officer_id in payload.officer_ids:
        if officer_id not in officers:
            results.append(
                BulkNominationResultItem(
                    officer_id=officer_id,
                    service_number="",
                    full_name="",
                    nominated=False,
                    reason="Officer record not found.",
                )
            )
            continue
        service_number, full_name = identities[officer_id]
        try:
            detail = await create_nomination(
                session,
                NominationCreate(
                    course_id=course_id,
                    officer_id=officer_id,
                    justification=payload.justification,
                    submit=payload.submit,
                ),
                actor=actor,
            )
        except (NominationError, OfficerNotFound) as exc:
            # Accepted nominations were committed individually, so this only
            # discards the rejected officer's pending work. The rollback also
            # expires the shared actor instance, so reload it before the next
            # officer touches it.
            await session.rollback()
            await session.refresh(actor)
            results.append(
                BulkNominationResultItem(
                    officer_id=officer_id,
                    service_number=service_number,
                    full_name=full_name,
                    nominated=False,
                    reason=str(exc),
                )
            )
            continue
        nominated += 1
        results.append(
            BulkNominationResultItem(
                officer_id=officer_id,
                service_number=service_number,
                full_name=full_name,
                nominated=True,
                nomination_id=detail.id,
            )
        )

    if nominated:
        log_activity(
            session,
            actor=actor,
            action_type="nomination.bulk_created",
            target_entity=f"Course · {course_ref.code} · {course_ref.title}",
            description=(
                f"{actor.full_name} added {nominated} officer(s) to {course_ref.code} "
                f"from the career-gap analysis"
                f"{' and submitted them for review' if payload.submit else ''}."
            ),
        )
        await session.commit()

    return BulkNominationResponse(
        course=course_ref,
        requested=len(payload.officer_ids),
        nominated=nominated,
        failed=len(payload.officer_ids) - nominated,
        submitted=payload.submit,
        results=results,
    )


__all__ = [
    "GapAnalysisError",
    "GapBulkNominationError",
    "GapFilters",
    "GapRuleValidationError",
    "MAX_BULK_OFFICERS",
    "analyze_gaps",
    "bulk_nominate",
    "list_gap_courses",
    "list_progression_rules",
    "replace_progression_rules",
]
