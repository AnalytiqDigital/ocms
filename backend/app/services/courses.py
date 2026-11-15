"""Course catalogue, eligibility, publication, and reference-data operations."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import Select, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.cache import invalidate_course_eligibility
from app.models.courses import (
    COURSE_STATUSES,
    Course,
    CourseCategory,
    CourseEligibilityRule,
    CourseFinancialRecord,
    CourseMaterial,
    CoursePrerequisite,
)
from app.models.eligibility import CourseEligibilityEvaluation
from app.models.personnel import Corps, OfficerType, Rank
from app.schemas.courses import (
    CourseBrief,
    CourseCategoryCreate,
    CourseCategoryRead,
    CourseCreate,
    CourseDetail,
    CourseEligibilityInput,
    CourseEligibilityRead,
    CourseFinancialInput,
    CourseFinancialRead,
    CourseListResponse,
    CourseMaterialRead,
    CoursePrerequisiteRead,
    CourseReferenceRead,
    CourseStatus,
    CourseStatusUpdate,
    CourseSummary,
    CourseUpdate,
)
from app.schemas.personnel import (
    CorpsRead,
    OfficerTypeCreate,
    OfficerTypeRead,
    RankRead,
)

COURSE_TRANSITIONS: dict[str, frozenset[str]] = {
    "draft": frozenset({"published", "cancelled", "archived"}),
    "published": frozenset(
        {
            "upcoming",
            "open_for_nomination",
            "nomination_closed",
            "awaiting_attendance",
            "on_course",
            "completed",
            "deferred",
            "cancelled",
            "archived",
        }
    ),
    "upcoming": frozenset(
        {
            "open_for_nomination",
            "nomination_closed",
            "awaiting_attendance",
            "on_course",
            "deferred",
            "cancelled",
            "archived",
        }
    ),
    "open_for_nomination": frozenset(
        {
            "nomination_closed",
            "awaiting_attendance",
            "on_course",
            "deferred",
            "cancelled",
            "archived",
        }
    ),
    "nomination_closed": frozenset(
        {"awaiting_attendance", "on_course", "deferred", "cancelled", "archived"}
    ),
    "awaiting_attendance": frozenset({"on_course", "deferred", "cancelled", "archived"}),
    "on_course": frozenset({"completed", "deferred", "cancelled", "archived"}),
    "completed": frozenset({"archived"}),
    "deferred": frozenset(
        {
            "upcoming",
            "open_for_nomination",
            "nomination_closed",
            "awaiting_attendance",
            "cancelled",
            "archived",
        }
    ),
    "cancelled": frozenset({"archived"}),
    "archived": frozenset(),
}


class CourseError(Exception):
    """Base class for course domain errors."""


class CourseNotFound(CourseError):
    pass


class CourseConflict(CourseError):
    pass


class CourseValidationError(CourseError):
    pass


class CourseStatusError(CourseError):
    pass


@dataclass(frozen=True, slots=True)
class CourseFilters:
    q: str | None = None
    status: str | None = None
    category_id: uuid.UUID | None = None


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _course_options() -> tuple[Any, ...]:
    return (
        selectinload(Course.category),
        selectinload(Course.financial_record),
        selectinload(Course.materials),
        selectinload(Course.eligibility).selectinload(CourseEligibilityRule.ranks),
        selectinload(Course.eligibility).selectinload(CourseEligibilityRule.corps),
        selectinload(Course.eligibility).selectinload(CourseEligibilityRule.officer_types),
        selectinload(Course.prerequisites).selectinload(
            CoursePrerequisite.prerequisite_course
        ),
    )


async def get_course(session: AsyncSession, course_id: uuid.UUID) -> Course:
    course = await session.scalar(
        select(Course)
        .where(Course.id == course_id)
        .options(*_course_options())
        .execution_options(populate_existing=True)
    )
    if course is None:
        raise CourseNotFound("Course record not found.")
    return course


async def _get_category(session: AsyncSession, category_id: uuid.UUID) -> CourseCategory:
    category = await session.get(CourseCategory, category_id)
    if category is None:
        raise CourseValidationError("The selected course category does not exist.")
    return category


async def _load_rank_set(
    session: AsyncSession, rank_ids: list[uuid.UUID]
) -> list[Rank]:
    ranks = (
        await session.scalars(select(Rank).where(Rank.id.in_(rank_ids)))
    ).all()
    if len({rank.id for rank in ranks}) != len(set(rank_ids)):
        raise CourseValidationError("One or more selected ranks do not exist.")
    return sorted(ranks, key=lambda rank: rank.precedence)


async def _load_corps_set(
    session: AsyncSession, corps_ids: list[uuid.UUID]
) -> list[Corps]:
    corps = (
        await session.scalars(select(Corps).where(Corps.id.in_(corps_ids)))
    ).all()
    if len({entry.id for entry in corps}) != len(set(corps_ids)):
        raise CourseValidationError("One or more selected corps do not exist.")
    return sorted(corps, key=lambda entry: entry.name)


async def _load_officer_type_set(
    session: AsyncSession, officer_type_ids: list[uuid.UUID]
) -> list[OfficerType]:
    if not officer_type_ids:
        return []
    officer_types = (
        await session.scalars(
            select(OfficerType).where(OfficerType.id.in_(officer_type_ids))
        )
    ).all()
    if len({entry.id for entry in officer_types}) != len(set(officer_type_ids)):
        raise CourseValidationError("One or more selected officer types do not exist.")
    return sorted(officer_types, key=lambda entry: entry.name)


async def _load_prerequisite_courses(
    session: AsyncSession,
    payload: CourseEligibilityInput,
    *,
    course_id: uuid.UUID | None = None,
) -> dict[uuid.UUID, Course]:
    course_ids = [
        entry.prerequisite_course_id
        for entry in payload.prerequisites
        if entry.prerequisite_course_id is not None
    ]
    if course_id is not None and course_id in course_ids:
        raise CourseValidationError("A course cannot be its own prerequisite.")
    if not course_ids:
        return {}
    courses = (
        await session.scalars(select(Course).where(Course.id.in_(course_ids)))
    ).all()
    if len({entry.id for entry in courses}) != len(set(course_ids)):
        raise CourseValidationError("One or more prerequisite courses do not exist.")
    if any(entry.status == "archived" for entry in courses):
        raise CourseValidationError("Archived courses cannot be used as prerequisites.")
    return {entry.id: entry for entry in courses}


def _build_prerequisites(
    payload: CourseEligibilityInput,
) -> list[CoursePrerequisite]:
    return [
        CoursePrerequisite(
            prerequisite_course_id=entry.prerequisite_course_id,
            requirement=entry.requirement,
            is_mandatory=entry.is_mandatory,
            notes=entry.notes,
        )
        for entry in payload.prerequisites
    ]


def _build_eligibility(
    payload: CourseEligibilityInput,
    *,
    ranks: list[Rank],
    corps: list[Corps],
    officer_types: list[OfficerType],
) -> CourseEligibilityRule:
    rule = CourseEligibilityRule(
        min_time_in_rank_months=payload.min_time_in_rank_months,
        min_years_of_service=payload.min_years_of_service,
        additional_requirements=payload.additional_requirements,
    )
    rule.ranks = ranks
    rule.corps = corps
    rule.officer_types = officer_types
    return rule


async def _replace_eligibility(
    session: AsyncSession,
    course: Course,
    payload: CourseEligibilityInput,
) -> None:
    ranks = await _load_rank_set(session, payload.eligible_rank_ids)
    corps = await _load_corps_set(session, payload.eligible_corps_ids)
    officer_types = await _load_officer_type_set(session, payload.eligible_officer_type_ids)
    await _load_prerequisite_courses(session, payload, course_id=course.id)

    rule = course.eligibility
    if rule is None:
        rule = CourseEligibilityRule(course_id=course.id)
        course.eligibility = rule
    rule.min_time_in_rank_months = payload.min_time_in_rank_months
    rule.min_years_of_service = payload.min_years_of_service
    rule.additional_requirements = payload.additional_requirements
    rule.ranks = ranks
    rule.corps = corps
    rule.officer_types = officer_types

    course.prerequisites.clear()
    # Flush the deletes before re-inserting so unchanged prerequisite courses do
    # not collide with the (course_id, prerequisite_course_id) unique constraint.
    await session.flush()
    course.prerequisites.extend(_build_prerequisites(payload))


def _eligibility_signature(course: Course) -> tuple[object, ...]:
    """The criteria that change an eligibility outcome, for change detection."""
    rule = course.eligibility
    rank_ids = tuple(sorted(str(rank.id) for rank in rule.ranks)) if rule else ()
    corps_ids = tuple(sorted(str(corps.id) for corps in rule.corps)) if rule else ()
    type_ids = (
        tuple(sorted(str(kind.id) for kind in rule.officer_types))
        if rule
        else ()
    )
    prerequisites = tuple(
        sorted(
            (str(item.prerequisite_course_id), item.is_mandatory)
            for item in course.prerequisites
            if item.prerequisite_course_id is not None
        )
    )
    return (
        rank_ids,
        corps_ids,
        type_ids,
        rule.min_time_in_rank_months if rule else 0,
        rule.min_years_of_service if rule else 0,
        prerequisites,
    )


async def _discard_evaluations(
    session: AsyncSession, course_id: uuid.UUID
) -> None:
    """Drop screening results whose criteria have changed under them."""
    await session.execute(
        delete(CourseEligibilityEvaluation)
        .where(CourseEligibilityEvaluation.course_id == course_id)
        .execution_options(synchronize_session=False)
    )


def _apply_financial(
    course: Course, payload: CourseFinancialInput
) -> None:
    if course.financial_record is None:
        course.financial_record = CourseFinancialRecord(**payload.model_dump())
        return
    for field, value in payload.model_dump().items():
        setattr(course.financial_record, field, value)


def _replace_materials(course: Course, payload: CourseCreate | CourseUpdate) -> None:
    if payload.materials is None:
        return
    course.materials.clear()
    for entry in payload.materials:
        course.materials.append(CourseMaterial(**entry.model_dump()))


async def _ensure_unique_course(
    session: AsyncSession,
    *,
    code: str,
    legacy_number: int | None,
    exclude_id: uuid.UUID | None = None,
) -> None:
    conditions = [Course.code == code]
    if legacy_number is not None:
        conditions.append(Course.legacy_number == legacy_number)
    statement = select(Course).where(or_(*conditions))
    if exclude_id is not None:
        statement = statement.where(Course.id != exclude_id)
    existing = await session.scalar(statement)
    if existing is None:
        return
    if existing.code == code:
        raise CourseConflict("A course with this code already exists.")
    raise CourseConflict("A course with this legacy sequence number already exists.")


def _ensure_dates(
    nomination_open: date | None,
    nomination_close: date | None,
    start: date | None,
    end: date | None,
) -> None:
    if nomination_open and nomination_close and nomination_close < nomination_open:
        raise CourseValidationError("Nomination close date cannot precede the opening date.")
    if start and end and end < start:
        raise CourseValidationError("Course end date cannot precede the start date.")
    if nomination_close and start and nomination_close > start:
        raise CourseValidationError(
            "Nominations must close on or before the course start date."
        )


async def create_course(session: AsyncSession, payload: CourseCreate) -> Course:
    category = await _get_category(session, payload.category_id)
    await _ensure_unique_course(
        session, code=payload.code, legacy_number=payload.legacy_number
    )
    ranks = await _load_rank_set(session, payload.eligibility.eligible_rank_ids)
    corps = await _load_corps_set(session, payload.eligibility.eligible_corps_ids)
    officer_types = await _load_officer_type_set(
        session, payload.eligibility.eligible_officer_type_ids
    )
    await _load_prerequisite_courses(session, payload.eligibility)

    course = Course(
        code=payload.code,
        legacy_number=payload.legacy_number,
        title=payload.title,
        category=category,
        organising_body=payload.organising_body,
        description=payload.description,
        status="draft",
        nomination_open_date=payload.nomination_open_date,
        nomination_close_date=payload.nomination_close_date,
        start_date=payload.start_date,
        end_date=payload.end_date,
        slots=payload.slots,
    )
    course.eligibility = _build_eligibility(
        payload.eligibility, ranks=ranks, corps=corps, officer_types=officer_types
    )
    course.prerequisites.extend(_build_prerequisites(payload.eligibility))
    _apply_financial(course, payload.financial)
    for entry in payload.materials:
        course.materials.append(CourseMaterial(**entry.model_dump()))

    session.add(course)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise CourseConflict(
            "The course code or legacy sequence number is already in use."
        ) from exc
    await invalidate_course_eligibility(course.id)
    return await get_course(session, course.id)


async def update_course(
    session: AsyncSession, course: Course, payload: CourseUpdate
) -> Course:
    data = payload.model_dump(
        exclude_unset=True, exclude={"eligibility", "financial", "materials"}
    )
    required_fields = {"code", "title", "category_id", "organising_body", "description"}
    if any(field in data and data[field] is None for field in required_fields):
        raise CourseValidationError("Required course fields cannot be cleared.")

    if "category_id" in data and data["category_id"] is not None:
        course.category = await _get_category(session, data["category_id"])
    if "code" in data or "legacy_number" in data:
        await _ensure_unique_course(
            session,
            code=data.get("code", course.code),
            legacy_number=data.get("legacy_number", course.legacy_number),
            exclude_id=course.id,
        )

    nomination_open = data.get("nomination_open_date", course.nomination_open_date)
    nomination_close = data.get("nomination_close_date", course.nomination_close_date)
    start = data.get("start_date", course.start_date)
    end = data.get("end_date", course.end_date)
    _ensure_dates(nomination_open, nomination_close, start, end)

    scalar_fields = {
        "code",
        "legacy_number",
        "title",
        "organising_body",
        "description",
        "nomination_open_date",
        "nomination_close_date",
        "start_date",
        "end_date",
        "slots",
    }
    for field in scalar_fields.intersection(data):
        setattr(course, field, data[field])

    if payload.eligibility is not None:
        before = _eligibility_signature(course)
        await _replace_eligibility(session, course, payload.eligibility)
        if _eligibility_signature(course) != before:
            await _discard_evaluations(session, course.id)
    if payload.financial is not None:
        _apply_financial(course, payload.financial)
    _replace_materials(course, payload)

    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise CourseConflict(
            "The course code or legacy sequence number is already in use."
        ) from exc
    await invalidate_course_eligibility(course.id)
    return await get_course(session, course.id)


async def replace_course_eligibility(
    session: AsyncSession,
    course: Course,
    payload: CourseEligibilityInput,
) -> Course:
    try:
        before = _eligibility_signature(course)
        await _replace_eligibility(session, course, payload)
        if _eligibility_signature(course) != before:
            await _discard_evaluations(session, course.id)
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise CourseConflict("Eligibility criteria could not be saved.") from exc
    await invalidate_course_eligibility(course.id)
    return await get_course(session, course.id)


def _eligibility_gaps(course: Course) -> list[str]:
    gaps: list[str] = []
    rule = course.eligibility
    if rule is None or not rule.ranks:
        gaps.append("Eligible ranks")
    if rule is None or not rule.corps:
        gaps.append("Eligible corps")
    return gaps


def _publish_gaps(course: Course) -> list[str]:
    gaps = _eligibility_gaps(course)
    if course.nomination_open_date is None:
        gaps.append("Nomination opening date")
    if course.nomination_close_date is None:
        gaps.append("Nomination closing date")
    if course.start_date is None:
        gaps.append("Course start date")
    if course.end_date is None:
        gaps.append("Course end date")
    if course.slots is None:
        gaps.append("Course slots")
    if course.financial_record is None:
        gaps.append("Financial record")
    return gaps


def allowed_transitions(course: Course) -> list[CourseStatus]:
    allowed = COURSE_TRANSITIONS.get(course.status, frozenset())
    return [
        status
        for status in map(CourseStatus, COURSE_STATUSES)
        if status.value in allowed
    ]


async def publish_course(session: AsyncSession, course: Course) -> Course:
    if course.status == "archived":
        raise CourseStatusError("An archived course cannot be published.")
    if course.status != "draft":
        raise CourseStatusError("Only draft courses can be published.")
    gaps = _publish_gaps(course)
    if gaps:
        raise CourseValidationError(
            "Complete the following before publishing: " + ", ".join(gaps) + "."
        )
    course.status = "published"
    course.published_at = datetime.now(UTC)
    await session.commit()
    await invalidate_course_eligibility(course.id)
    return await get_course(session, course.id)


async def archive_course(session: AsyncSession, course: Course) -> Course:
    if course.status == "archived":
        raise CourseStatusError("This course is already archived.")
    course.status = "archived"
    course.archived_at = datetime.now(UTC)
    await session.commit()
    await invalidate_course_eligibility(course.id)
    return await get_course(session, course.id)


async def change_course_status(
    session: AsyncSession, course: Course, payload: CourseStatusUpdate
) -> Course:
    target = payload.status.value
    if target not in COURSE_TRANSITIONS.get(course.status, frozenset()):
        raise CourseStatusError(
            f"A course cannot move from {course.status.replace('_', ' ')} "
            f"to {target.replace('_', ' ')}."
        )
    if target == "published":
        return await publish_course(session, course)
    if target == "archived":
        return await archive_course(session, course)
    course.status = target
    await session.commit()
    await invalidate_course_eligibility(course.id)
    return await get_course(session, course.id)


def _filtered_query(filters: CourseFilters) -> Select[tuple[Course]]:
    statement = select(Course).options(*_course_options())
    if filters.q:
        for term in filters.q.split():
            pattern = f"%{_escape_like(term)}%"
            statement = statement.where(
                or_(
                    Course.code.ilike(pattern, escape="\\"),
                    Course.title.ilike(pattern, escape="\\"),
                    Course.organising_body.ilike(pattern, escape="\\"),
                )
            )
    if filters.status:
        statement = statement.where(Course.status == filters.status)
    if filters.category_id:
        statement = statement.where(Course.category_id == filters.category_id)
    return statement.order_by(
        Course.legacy_number.asc().nulls_last(),
        Course.created_at.desc(),
        Course.title,
    )


async def list_courses(
    session: AsyncSession,
    filters: CourseFilters,
    *,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Course], int, int]:
    statement = _filtered_query(filters)
    total = await session.scalar(
        select(func.count()).select_from(statement.order_by(None).subquery())
    )
    total = total or 0
    rows = (
        await session.scalars(statement.offset((page - 1) * page_size).limit(page_size))
    ).all()
    pages = (total + page_size - 1) // page_size if total else 0
    return list(rows), total, pages


def _prerequisite_read(entry: CoursePrerequisite) -> CoursePrerequisiteRead:
    return CoursePrerequisiteRead(
        id=entry.id,
        prerequisite_course=(
            CourseBrief.model_validate(entry.prerequisite_course)
            if entry.prerequisite_course is not None
            else None
        ),
        requirement=entry.requirement,
        is_mandatory=entry.is_mandatory,
        notes=entry.notes,
    )


def _eligibility_read(course: Course) -> CourseEligibilityRead | None:
    rule = course.eligibility
    if rule is None:
        return None
    return CourseEligibilityRead(
        eligible_ranks=[RankRead.model_validate(rank) for rank in rule.ranks],
        eligible_corps=[CorpsRead.model_validate(corps) for corps in rule.corps],
        eligible_officer_types=[
            OfficerTypeRead.model_validate(entry) for entry in rule.officer_types
        ],
        min_time_in_rank_months=rule.min_time_in_rank_months,
        min_years_of_service=rule.min_years_of_service,
        additional_requirements=rule.additional_requirements,
        prerequisites=[_prerequisite_read(entry) for entry in course.prerequisites],
    )


def _summary(course: Course) -> CourseSummary:
    gaps = _eligibility_gaps(course)
    return CourseSummary(
        id=course.id,
        code=course.code,
        legacy_number=course.legacy_number,
        title=course.title,
        category=CourseCategoryRead.model_validate(course.category),
        organising_body=course.organising_body,
        status=CourseStatus(course.status),
        nomination_open_date=course.nomination_open_date,
        nomination_close_date=course.nomination_close_date,
        start_date=course.start_date,
        end_date=course.end_date,
        slots=course.slots,
        financial=(
            CourseFinancialRead.model_validate(course.financial_record)
            if course.financial_record is not None
            else None
        ),
        eligibility=_eligibility_read(course),
        eligibility_complete=not gaps,
        eligibility_gaps=gaps,
        allowed_transitions=allowed_transitions(course),
    )


def course_detail(course: Course) -> CourseDetail:
    return CourseDetail(
        **_summary(course).model_dump(),
        description=course.description,
        materials=[CourseMaterialRead.model_validate(entry) for entry in course.materials],
        created_at=course.created_at,
        updated_at=course.updated_at,
        published_at=course.published_at,
        archived_at=course.archived_at,
    )


def course_list_response(
    courses: list[Course], total: int, page: int, page_size: int, pages: int
) -> CourseListResponse:
    return CourseListResponse(
        items=[_summary(course) for course in courses],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


async def get_course_reference(session: AsyncSession) -> CourseReferenceRead:
    categories = (
        await session.scalars(
            select(CourseCategory)
            .where(CourseCategory.is_active.is_(True))
            .order_by(CourseCategory.name)
        )
    ).all()
    ranks = (await session.scalars(select(Rank).order_by(Rank.precedence))).all()
    corps = (await session.scalars(select(Corps).order_by(Corps.name))).all()
    officer_types = (
        await session.scalars(
            select(OfficerType)
            .where(OfficerType.is_active.is_(True))
            .order_by(OfficerType.name)
        )
    ).all()
    prerequisite_courses = (
        await session.scalars(
            select(Course)
            .where(Course.status != "archived")
            .order_by(Course.legacy_number.asc().nulls_last(), Course.title)
        )
    ).all()
    return CourseReferenceRead(
        categories=[CourseCategoryRead.model_validate(entry) for entry in categories],
        statuses=list(map(CourseStatus, COURSE_STATUSES)),
        ranks=[RankRead.model_validate(entry) for entry in ranks],
        corps=[CorpsRead.model_validate(entry) for entry in corps],
        officer_types=[OfficerTypeRead.model_validate(entry) for entry in officer_types],
        prerequisite_courses=[
            CourseBrief.model_validate(entry) for entry in prerequisite_courses
        ],
    )


async def create_course_category(
    session: AsyncSession, payload: CourseCategoryCreate
) -> CourseCategoryRead:
    existing = await session.scalar(
        select(CourseCategory).where(CourseCategory.code == payload.code)
    )
    if existing is not None:
        raise CourseConflict("A course category with this code already exists.")
    category = CourseCategory(**payload.model_dump())
    session.add(category)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise CourseConflict("A course category with this code already exists.") from exc
    return CourseCategoryRead.model_validate(category)


async def create_officer_type(
    session: AsyncSession, payload: OfficerTypeCreate
) -> OfficerTypeRead:
    existing = await session.scalar(
        select(OfficerType).where(OfficerType.code == payload.code)
    )
    if existing is not None:
        raise CourseConflict("An officer type with this code already exists.")
    officer_type = OfficerType(**payload.model_dump())
    session.add(officer_type)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise CourseConflict("An officer type with this code already exists.") from exc
    return OfficerTypeRead.model_validate(officer_type)


def status_from_input(payload: CourseStatusUpdate) -> str:
    return payload.status.value
