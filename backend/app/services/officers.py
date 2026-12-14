"""Officer registry: search, records, career history, and CSV onboarding."""

from __future__ import annotations

import csv
import io
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from pydantic import ValidationError
from sqlalchemy import Select, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.cache import invalidate_officer_eligibility
from app.core.clock import local_today
from app.models.assessment import CourseAttendance, CourseGrade
from app.models.courses import Course, CourseEligibilityRule
from app.models.eligibility import CourseEligibilityEvaluation, OfficerCourseRecord
from app.models.personnel import (
    Corps,
    Department,
    Officer,
    OfficerType,
    PostingHistory,
    PromotionHistory,
    Qualification,
    Rank,
    RankHistory,
    Unit,
)
from app.models.user import User
from app.models.workflow import CourseNomination
from app.schemas.course_history import (
    CourseAttendanceHistoryRead,
    CourseNominationHistoryRead,
    OfficerCourseHistoryResponse,
    OfficerCourseRecordHistoryRead,
)
from app.schemas.personnel import (
    CsvImportError,
    CsvImportResult,
    OfficerCreate,
    OfficerUpdate,
    PriorCourseCreate,
    QualificationCreate,
)
from app.services.audit import log_activity

MAX_CSV_ROWS = 500

CSV_COLUMNS = (
    "service_number",
    "intake_number",
    "first_name",
    "middle_name",
    "last_name",
    "rank",
    "corps",
    "unit",
    "department",
    "officer_type",
    "current_appointment",
    "email",
    "phone",
    "gender",
    "date_of_birth",
    "state_of_origin",
    "nationality",
    "date_commissioned",
    "date_of_last_promotion",
)
CSV_REQUIRED_COLUMNS = (
    "service_number",
    "intake_number",
    "first_name",
    "last_name",
    "rank",
    "corps",
)
CSV_TEMPLATE = ",".join(CSV_COLUMNS) + "\n"


class OfficerError(Exception):
    """Base class for personnel domain errors."""


class OfficerNotFound(OfficerError):
    pass


class OfficerConflict(OfficerError):
    pass


class OfficerValidationError(OfficerError):
    pass


@dataclass(frozen=True, slots=True)
class OfficerFilters:
    q: str | None = None
    rank_id: uuid.UUID | None = None
    corps_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    unit_id: uuid.UUID | None = None
    is_active: bool | None = None
    state_of_origin: str | None = None


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _filtered_query(filters: OfficerFilters) -> Select[tuple[Officer]]:
    statement = (
        select(Officer)
        .join(Officer.rank)
        .where(Officer.deleted_at.is_(None))
    )

    if filters.q:
        for term in filters.q.split():
            pattern = f"%{_escape_like(term)}%"
            statement = statement.where(
                or_(
                    Officer.service_number.ilike(pattern, escape="\\"),
                    Officer.intake_number.ilike(pattern, escape="\\"),
                    Officer.first_name.ilike(pattern, escape="\\"),
                    Officer.middle_name.ilike(pattern, escape="\\"),
                    Officer.last_name.ilike(pattern, escape="\\"),
                    func.coalesce(Officer.email, "").ilike(pattern, escape="\\"),
                )
            )
    if filters.rank_id:
        statement = statement.where(Officer.rank_id == filters.rank_id)
    if filters.corps_id:
        statement = statement.where(Officer.corps_id == filters.corps_id)
    if filters.department_id:
        statement = statement.where(Officer.department_id == filters.department_id)
    if filters.unit_id:
        statement = statement.where(Officer.unit_id == filters.unit_id)
    if filters.is_active is not None:
        statement = statement.where(Officer.is_active.is_(filters.is_active))
    if filters.state_of_origin:
        statement = statement.where(Officer.state_of_origin.ilike(filters.state_of_origin.strip()))

    return statement.order_by(Rank.precedence.desc(), Officer.last_name, Officer.first_name)


async def list_officers(
    session: AsyncSession,
    filters: OfficerFilters,
    *,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Officer], int, int]:
    statement = _filtered_query(filters)
    total = await session.scalar(
        select(func.count()).select_from(statement.order_by(None).subquery())
    )
    total = total or 0
    rows = (await session.scalars(statement.offset((page - 1) * page_size).limit(page_size))).all()
    pages = (total + page_size - 1) // page_size if total else 0
    return list(rows), total, pages


async def get_reference_data(
    session: AsyncSession,
) -> dict[str, list[Any]]:
    ranks = (await session.scalars(select(Rank).order_by(Rank.precedence))).all()
    corps = (await session.scalars(select(Corps).order_by(Corps.name))).all()
    departments = (await session.scalars(select(Department).order_by(Department.name))).all()
    units = (await session.scalars(select(Unit).order_by(Unit.name))).all()
    officer_types = (
        await session.scalars(
            select(OfficerType)
            .where(OfficerType.is_active.is_(True))
            .order_by(OfficerType.name)
        )
    ).all()
    return {
        "ranks": list(ranks),
        "corps": list(corps),
        "departments": list(departments),
        "units": list(units),
        "officer_types": list(officer_types),
    }


def _detail_options() -> tuple[Any, ...]:
    return (
        selectinload(Officer.rank_history).selectinload(RankHistory.rank),
        selectinload(Officer.promotion_history).selectinload(PromotionHistory.from_rank),
        selectinload(Officer.promotion_history).selectinload(PromotionHistory.to_rank),
        selectinload(Officer.posting_history).selectinload(PostingHistory.unit),
        selectinload(Officer.qualifications),
    )


async def get_officer(session: AsyncSession, officer_id: uuid.UUID) -> Officer:
    officer = await session.scalar(
        select(Officer)
        .where(Officer.id == officer_id, Officer.deleted_at.is_(None))
        .options(*_detail_options())
        .execution_options(populate_existing=True)
    )
    if officer is None:
        raise OfficerNotFound("Officer record not found.")
    return officer


async def get_officer_course_history(
    session: AsyncSession,
    officer_id: uuid.UUID,
    *,
    include_nominations: bool,
    include_attendance: bool,
    include_grades: bool,
) -> OfficerCourseHistoryResponse:
    await get_officer(session, officer_id)

    nominations = None
    if include_nominations:
        rows = await session.scalars(
            select(CourseNomination)
            .where(CourseNomination.officer_id == officer_id)
            .order_by(
                CourseNomination.created_at.desc(), CourseNomination.id.desc()
            )
        )
        nominations = [
            CourseNominationHistoryRead(
                id=row.id,
                course=row.course,
                status=row.status,
                justification=row.justification,
                decision_comment=row.decision_comment,
                submitted_at=row.submitted_at,
                decided_at=row.decided_at,
                withdrawn_at=row.withdrawn_at,
                created_at=row.created_at,
                updated_at=row.updated_at,
                assignment_id=(
                    row.assignment.id if row.assignment is not None else None
                ),
            )
            for row in rows
        ]

    attendance = None
    if include_attendance:
        attendance_rows = await session.scalars(
            select(CourseAttendance)
            .where(CourseAttendance.officer_id == officer_id)
            .order_by(
                CourseAttendance.created_at.desc(), CourseAttendance.id.desc()
            )
        )
        attendance_rows = list(attendance_rows)
        grades = {}
        if attendance_rows and include_grades:
            grade_rows = await session.scalars(
                select(CourseGrade).where(
                    CourseGrade.assignment_id.in_(
                        [row.assignment_id for row in attendance_rows]
                    )
                )
            )
            grades = {row.assignment_id: row.grade for row in grade_rows}
        attendance = [
            CourseAttendanceHistoryRead(
                id=row.id,
                assignment_id=row.assignment_id,
                assignment_status=row.assignment.status,
                course=row.course,
                attendance_status=row.attendance_status,
                completion_status=row.completion_status,
                completed_at=row.completed_at,
                recorded_at=row.recorded_at,
                remarks=row.remarks,
                grade=grades.get(row.assignment_id),
            )
            for row in attendance_rows
        ]

    records = await session.scalars(
        select(OfficerCourseRecord)
        .where(OfficerCourseRecord.officer_id == officer_id)
        .order_by(
            OfficerCourseRecord.completion_date.desc().nullslast(),
            OfficerCourseRecord.created_at.desc(),
        )
    )
    return OfficerCourseHistoryResponse(
        nominations=nominations,
        attendance=attendance,
        records=[
            OfficerCourseRecordHistoryRead.model_validate(row)
            for row in records
        ],
    )


async def _load_rank(session: AsyncSession, rank_id: uuid.UUID) -> Rank:
    rank = await session.get(Rank, rank_id)
    if rank is None:
        raise OfficerValidationError("The selected rank does not exist.")
    return rank


async def _load_corps(session: AsyncSession, corps_id: uuid.UUID) -> Corps:
    corps = await session.get(Corps, corps_id)
    if corps is None:
        raise OfficerValidationError("The selected corps does not exist.")
    return corps


async def _load_department(
    session: AsyncSession, department_id: uuid.UUID | None
) -> Department | None:
    if department_id is None:
        return None
    department = await session.get(Department, department_id)
    if department is None:
        raise OfficerValidationError("The selected department does not exist.")
    return department


async def _load_unit(session: AsyncSession, unit_id: uuid.UUID | None) -> Unit | None:
    if unit_id is None:
        return None
    unit = await session.get(Unit, unit_id)
    if unit is None:
        raise OfficerValidationError("The selected unit or formation does not exist.")
    return unit


async def _load_officer_type(
    session: AsyncSession, officer_type_id: uuid.UUID | None
) -> OfficerType | None:
    if officer_type_id is None:
        return None
    officer_type = await session.get(OfficerType, officer_type_id)
    if officer_type is None:
        raise OfficerValidationError("The selected officer type does not exist.")
    return officer_type


async def _validate_prior_courses(
    session: AsyncSession,
    course_entries: list[PriorCourseCreate],
    *,
    corps: Corps,
) -> None:
    if not course_entries:
        return

    course_ids = {entry.course_id for entry in course_entries}
    courses = (
        await session.scalars(
            select(Course)
            .where(Course.id.in_(course_ids), Course.deleted_at.is_(None))
            .options(
                selectinload(Course.eligibility).selectinload(
                    CourseEligibilityRule.corps
                )
            )
        )
    ).all()
    courses_by_id = {course.id: course for course in courses}
    if len(courses_by_id) != len(course_ids):
        raise OfficerValidationError("One or more selected courses do not exist.")

    for course_id in course_ids:
        course = courses_by_id[course_id]
        eligible_corps_ids = (
            {eligible_corps.id for eligible_corps in course.eligibility.corps}
            if course.eligibility is not None
            else set()
        )
        if corps.id not in eligible_corps_ids:
            raise OfficerValidationError(
                "Each previously completed course must be eligible for the selected corps."
            )


async def _ensure_unique(
    session: AsyncSession,
    *,
    service_number: str,
    email: str | None,
    exclude_id: uuid.UUID | None = None,
) -> None:
    conditions = [Officer.service_number == service_number]
    if email:
        conditions.append(func.lower(Officer.email) == email.lower())
    statement = select(Officer).where(or_(*conditions))
    if exclude_id is not None:
        statement = statement.where(Officer.id != exclude_id)
    existing = await session.scalar(statement)
    if existing is None:
        return
    if existing.service_number.upper() == service_number.upper():
        raise OfficerConflict("An officer with this service number already exists.")
    raise OfficerConflict("An officer with this email address already exists.")


def _build_officer(
    payload: OfficerCreate,
    *,
    rank: Rank,
    corps: Corps,
    department: Department | None,
    unit: Unit | None,
    officer_type: OfficerType | None,
) -> Officer:
    officer = Officer(
        service_number=payload.service_number,
        intake_number=payload.intake_number,
        first_name=payload.first_name,
        middle_name=payload.middle_name,
        last_name=payload.last_name,
        email=str(payload.email) if payload.email else None,
        phone=payload.phone,
        gender=payload.gender,
        date_of_birth=payload.date_of_birth,
        state_of_origin=payload.state_of_origin,
        nationality=payload.nationality,
        current_appointment=payload.current_appointment,
        date_commissioned=payload.date_commissioned,
        date_of_last_promotion=payload.date_of_last_promotion,
        rank=rank,
        corps=corps,
        department=department,
        unit=unit,
        officer_type=officer_type,
    )

    history_date = payload.date_commissioned or local_today()
    officer.rank_history.append(
        RankHistory(
            rank=rank,
            effective_date=history_date,
            remarks="Initial commissioning rank.",
        )
    )
    if unit is not None:
        officer.posting_history.append(
            PostingHistory(
                unit=unit,
                appointment=payload.current_appointment or "",
                start_date=history_date,
                remarks="Initial posting recorded at onboarding.",
            )
        )
    for qualification in payload.qualifications:
        officer.qualifications.append(_build_qualification(qualification))
    return officer


def _build_qualification(payload: QualificationCreate) -> Qualification:
    return Qualification(**payload.model_dump())


async def _discard_evaluations(
    session: AsyncSession, officer_id: uuid.UUID
) -> None:
    """Drop screening results that the officer's record has overtaken."""
    await session.execute(
        delete(CourseEligibilityEvaluation)
        .where(CourseEligibilityEvaluation.officer_id == officer_id)
        .execution_options(synchronize_session=False)
    )


async def create_officer(
    session: AsyncSession,
    payload: OfficerCreate,
    *,
    actor: User | None = None,
) -> Officer:
    rank = await _load_rank(session, payload.rank_id)
    corps = await _load_corps(session, payload.corps_id)
    department = await _load_department(session, payload.department_id)
    unit = await _load_unit(session, payload.unit_id)
    officer_type = await _load_officer_type(session, payload.officer_type_id)
    await _validate_prior_courses(
        session,
        payload.prior_completed_courses,
        corps=corps,
    )
    await _ensure_unique(
        session,
        service_number=payload.service_number,
        email=str(payload.email) if payload.email else None,
    )

    officer = _build_officer(
        payload,
        rank=rank,
        corps=corps,
        department=department,
        unit=unit,
        officer_type=officer_type,
    )
    session.add(officer)
    if actor is not None:
        log_activity(
            session,
            actor=actor,
            action_type="officer.created",
            target_entity=(
                f"Officer · {officer.service_number} · {officer.full_name}"
            ),
            description=(
                f"{actor.full_name} created the service record for "
                f"{officer.full_name} ({officer.service_number})."
            ),
        )
    try:
        await session.flush()
        for entry in payload.prior_completed_courses:
            session.add(
                OfficerCourseRecord(
                    officer_id=officer.id,
                    course_id=entry.course_id,
                    source="onboarding",
                    status="completed",
                    completion_date=entry.completion_date,
                    grade=entry.grade,
                    remarks="Recorded during officer onboarding.",
                )
            )
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise OfficerConflict(
            "An officer with this service number or email already exists."
        ) from exc
    await invalidate_officer_eligibility()
    return await get_officer(session, officer.id)


async def update_officer(
    session: AsyncSession,
    officer: Officer,
    payload: OfficerUpdate,
    *,
    actor: User | None = None,
) -> Officer:
    data = payload.model_dump(exclude_unset=True)
    effective_date = data.pop("effective_date", None) or local_today()
    promotion_type = data.pop("promotion_type", "substantive")
    authority = data.pop("promotion_authority", None)
    changed_fields = set(data)

    if data.get("rank_id", officer.rank_id) is None:
        raise OfficerValidationError("An officer must have a rank.")
    if data.get("corps_id", officer.corps_id) is None:
        raise OfficerValidationError("An officer must have a corps.")
    if data.get("nationality", officer.nationality) is None:
        raise OfficerValidationError("Nationality cannot be cleared.")

    rank_changed = "rank_id" in data and data["rank_id"] != officer.rank_id
    corps_changed = "corps_id" in data and data["corps_id"] != officer.corps_id
    officer_type_changed = (
        "officer_type_id" in data
        and data["officer_type_id"] != officer.officer_type_id
    )
    service_dates_changed = any(
        field in data and data[field] != getattr(officer, field)
        for field in ("date_commissioned", "date_of_last_promotion")
    )
    department_changed = "department_id" in data and data["department_id"] != officer.department_id
    unit_key_present = "unit_id" in data
    appointment_present = "current_appointment" in data
    new_unit_id = data.get("unit_id") if unit_key_present else officer.unit_id
    new_appointment = (
        data.get("current_appointment") if appointment_present else officer.current_appointment
    )
    posting_changed = (unit_key_present and new_unit_id != officer.unit_id) or (
        appointment_present and (new_appointment or "") != (officer.current_appointment or "")
    )

    if rank_changed or posting_changed:
        if effective_date > local_today():
            raise OfficerValidationError("Effective date cannot be in the future.")
        commissioned = data.get("date_commissioned", officer.date_commissioned)
        if commissioned and effective_date < commissioned:
            raise OfficerValidationError("Effective date cannot precede the commissioning date.")

    new_rank: Rank | None = None
    if "rank_id" in data:
        new_rank = await _load_rank(session, data["rank_id"])
    if corps_changed:
        officer.corps = await _load_corps(session, data["corps_id"])
    if department_changed:
        officer.department = await _load_department(session, data["department_id"])
    if unit_key_present:
        new_unit = await _load_unit(session, data["unit_id"])
    else:
        new_unit = officer.unit
    if "officer_type_id" in data:
        officer.officer_type = await _load_officer_type(session, data["officer_type_id"])

    if "service_number" in data or "email" in data:
        await _ensure_unique(
            session,
            service_number=data.get("service_number", officer.service_number),
            email=data.get("email", officer.email),
            exclude_id=officer.id,
        )

    scalar_fields = {
        "service_number",
        "intake_number",
        "first_name",
        "middle_name",
        "last_name",
        "email",
        "phone",
        "gender",
        "date_of_birth",
        "state_of_origin",
        "nationality",
        "current_appointment",
        "date_commissioned",
        "date_of_last_promotion",
    }
    for field in scalar_fields.intersection(data):
        value = data[field]
        if field == "email" and value is not None:
            value = str(value).lower()
        setattr(officer, field, value)

    if rank_changed:
        previous_rank = officer.rank
        assert new_rank is not None
        officer.rank = new_rank
        officer.rank_history.append(
            RankHistory(
                rank=new_rank,
                effective_date=effective_date,
                reference=authority,
                remarks="Rank change recorded from the service record.",
            )
        )
        officer.promotion_history.append(
            PromotionHistory(
                from_rank=previous_rank,
                to_rank=new_rank,
                effective_date=effective_date,
                promotion_type=promotion_type,
                authority=authority,
            )
        )
        if "date_of_last_promotion" not in data:
            officer.date_of_last_promotion = effective_date

    if posting_changed:
        for posting in officer.posting_history:
            if posting.end_date is None:
                if posting.start_date > effective_date:
                    raise OfficerValidationError(
                        "Effective date cannot precede the current posting start date."
                    )
                posting.end_date = effective_date
        officer.current_appointment = new_appointment
        officer.unit = new_unit
        if new_unit is not None:
            officer.posting_history.append(
                PostingHistory(
                    unit=new_unit,
                    appointment=new_appointment or "",
                    start_date=effective_date,
                    remarks="Posting change recorded from the service record.",
                )
            )

    if rank_changed:
        changed_fields.add("rank")
    if posting_changed:
        changed_fields.add("posting")

    eligibility_inputs_changed = (
        rank_changed
        or corps_changed
        or officer_type_changed
        or service_dates_changed
    )
    if eligibility_inputs_changed:
        await _discard_evaluations(session, officer.id)

    if actor is not None:
        fields = ", ".join(sorted(changed_fields)) or "no scalar fields"
        log_activity(
            session,
            actor=actor,
            action_type="officer.updated",
            target_entity=(
                f"Officer · {officer.service_number} · {officer.full_name}"
            ),
            description=(
                f"{actor.full_name} updated the service record for "
                f"{officer.full_name} ({officer.service_number}). "
                f"Changed fields: {fields}."
            ),
        )

    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise OfficerConflict(
            "An officer with this service number or email already exists."
        ) from exc
    await invalidate_officer_eligibility()
    return await get_officer(session, officer.id)


async def archive_officer(
    session: AsyncSession, officer: Officer, *, actor: User | None = None
) -> Officer:
    if officer.is_active:
        today = local_today()
        officer.is_active = False
        officer.deactivated_at = datetime.now(UTC)
        for posting in officer.posting_history:
            if posting.end_date is None and posting.start_date <= today:
                posting.end_date = today
        await _discard_evaluations(session, officer.id)
        if actor is not None:
            log_activity(
                session,
                actor=actor,
                action_type="officer.archived",
                target_entity=(
                    f"Officer · {officer.service_number} · {officer.full_name}"
                ),
                description=(
                    f"{actor.full_name} archived the service record for "
                    f"{officer.full_name} ({officer.service_number})."
                ),
            )
        await session.commit()
        await invalidate_officer_eligibility()
    return await get_officer(session, officer.id)


def _normalize_header(value: str) -> str:
    return value.strip().lstrip("\ufeff").lower().replace("-", "_").replace(" ", "_")


def _parse_csv_date(value: str, label: str) -> date | None:
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"{label} must use YYYY-MM-DD format.")


def _validation_message(exc: ValidationError) -> str:
    first = exc.errors()[0]
    location = ".".join(str(part) for part in first["loc"])
    message = str(first["msg"]).removeprefix("Value error, ")
    return f"{location}: {message}" if location else message


async def import_officers_from_csv(session: AsyncSession, content: bytes) -> CsvImportResult:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise OfficerValidationError("The CSV file must be UTF-8 encoded.") from exc
    if "\x00" in text:
        raise OfficerValidationError("The CSV file contains unsupported binary data.")

    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise OfficerValidationError("The CSV file is empty or has no header row.")

    header_map = {_normalize_header(name): name for name in reader.fieldnames}
    missing = [column for column in CSV_REQUIRED_COLUMNS if column not in header_map]
    if missing:
        raise OfficerValidationError("Missing required columns: " + ", ".join(missing) + ".")

    rows: list[tuple[int, dict[str, str]]] = []
    for row_number, raw_row in enumerate(reader, start=2):
        normalized = {
            key: (raw_row.get(original) or "").strip() for key, original in header_map.items()
        }
        if not any(normalized.values()):
            continue
        rows.append((row_number, normalized))

    if len(rows) > MAX_CSV_ROWS:
        raise OfficerValidationError(
            f"CSV files are limited to {MAX_CSV_ROWS} officer rows per import."
        )

    ranks = (await session.scalars(select(Rank))).all()
    corps_list = (await session.scalars(select(Corps))).all()
    departments = (await session.scalars(select(Department))).all()
    units = (await session.scalars(select(Unit))).all()
    officer_types = (await session.scalars(select(OfficerType))).all()

    rank_lookup = {
        key.casefold(): rank for rank in ranks for key in (rank.code, rank.title, rank.abbreviation)
    }
    corps_lookup = {
        key.casefold(): corps for corps in corps_list for key in (corps.code, corps.name)
    }
    department_lookup = {
        key.casefold(): department
        for department in departments
        for key in (department.code, department.name)
    }
    unit_lookup = {key.casefold(): unit for unit in units for key in (unit.code, unit.name)}
    officer_type_lookup = {
        key.casefold(): entry
        for entry in officer_types
        for key in (entry.code, entry.name)
    }

    existing_numbers = {
        number.upper() for number in (await session.scalars(select(Officer.service_number))).all()
    }
    existing_emails = {
        email.lower()
        for email in (
            await session.scalars(select(Officer.email).where(Officer.email.is_not(None)))
        ).all()
        if email
    }
    seen_numbers: set[str] = set()
    seen_emails: set[str] = set()

    errors: list[CsvImportError] = []
    created = 0

    def add_error(row_number: int, message: str, service_number: str | None = None) -> None:
        errors.append(
            CsvImportError(row=row_number, message=message, service_number=service_number)
        )

    for row_number, values in rows:
        service_number = values.get("service_number", "").upper()
        intake_number = values.get("intake_number", "").upper()
        email = values.get("email", "").lower() or None
        if not service_number:
            add_error(row_number, "Service number is required.")
            continue
        if not intake_number:
            add_error(row_number, "Intake number is required.")
            continue
        if service_number in existing_numbers or service_number in seen_numbers:
            add_error(
                row_number,
                "An officer with this service number already exists.",
                service_number,
            )
            continue
        if email and (email in existing_emails or email in seen_emails):
            add_error(
                row_number,
                "An officer with this email address already exists.",
                service_number,
            )
            continue

        rank = rank_lookup.get(values.get("rank", "").casefold())
        if rank is None:
            add_error(
                row_number,
                f"Unknown rank '{values.get('rank', '')}'.",
                service_number,
            )
            continue
        corps = corps_lookup.get(values.get("corps", "").casefold())
        if corps is None:
            add_error(
                row_number,
                f"Unknown corps '{values.get('corps', '')}'.",
                service_number,
            )
            continue
        department = None
        if values.get("department"):
            department = department_lookup.get(values["department"].casefold())
            if department is None:
                add_error(
                    row_number,
                    f"Unknown department '{values['department']}'.",
                    service_number,
                )
                continue
        unit = None
        if values.get("unit"):
            unit = unit_lookup.get(values["unit"].casefold())
            if unit is None:
                add_error(
                    row_number,
                    f"Unknown unit or formation '{values['unit']}'.",
                    service_number,
                )
                continue
        officer_type = None
        if values.get("officer_type"):
            officer_type = officer_type_lookup.get(values["officer_type"].casefold())
            if officer_type is None:
                add_error(
                    row_number,
                    f"Unknown officer type '{values['officer_type']}'.",
                    service_number,
                )
                continue

        try:
            payload = OfficerCreate(
                service_number=service_number,
                intake_number=intake_number,
                first_name=values.get("first_name", ""),
                middle_name=values.get("middle_name") or None,
                last_name=values.get("last_name", ""),
                email=email,
                phone=values.get("phone") or None,
                gender=values.get("gender") or None,
                date_of_birth=_parse_csv_date(values.get("date_of_birth", ""), "Date of birth"),
                state_of_origin=values.get("state_of_origin") or None,
                nationality=values.get("nationality") or "Nigerian",
                rank_id=rank.id,
                corps_id=corps.id,
                department_id=department.id if department else None,
                unit_id=unit.id if unit else None,
                officer_type_id=officer_type.id if officer_type else None,
                current_appointment=values.get("current_appointment") or None,
                date_commissioned=_parse_csv_date(
                    values.get("date_commissioned", ""), "Commissioning date"
                ),
                date_of_last_promotion=_parse_csv_date(
                    values.get("date_of_last_promotion", ""),
                    "Date of last promotion",
                ),
            )
        except (ValidationError, ValueError) as exc:
            message = _validation_message(exc) if isinstance(exc, ValidationError) else str(exc)
            add_error(row_number, message, service_number)
            continue

        officer = _build_officer(
            payload,
            rank=rank,
            corps=corps,
            department=department,
            unit=unit,
            officer_type=officer_type,
        )
        session.add(officer)
        seen_numbers.add(service_number)
        if email:
            seen_emails.add(email)
        created += 1

    if created:
        try:
            await session.commit()
        except IntegrityError as exc:
            await session.rollback()
            raise OfficerConflict(
                "The import could not be completed because of a conflicting record."
            ) from exc
        await invalidate_officer_eligibility()

    return CsvImportResult(
        total_rows=len(rows),
        created=created,
        failed=len(errors),
        errors=errors,
    )
