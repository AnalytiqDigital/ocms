"""Schemas for course management, eligibility, materials, and financials."""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.personnel import CorpsRead, OfficerTypeRead, RankRead

COURSE_CODE_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9/-]{2,39}$")
CURRENCY_PATTERN = re.compile(r"^[A-Z]{3}$")
MIN_DATE = date(1900, 1, 1)
MAX_DATE = date(2100, 12, 31)


class CourseStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"
    UPCOMING = "upcoming"
    OPEN_FOR_NOMINATION = "open_for_nomination"
    NOMINATION_CLOSED = "nomination_closed"
    AWAITING_ATTENDANCE = "awaiting_attendance"
    ON_COURSE = "on_course"
    COMPLETED = "completed"
    DEFERRED = "deferred"
    CANCELLED = "cancelled"
    ARCHIVED = "archived"


MaterialType = Literal["syllabus", "manual", "reading", "form", "link"]


def _clean_text(value: str) -> str:
    return " ".join(value.split())


def _blank_to_none(value: object) -> object:
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned or None
    return value


def _dedupe_ids(values: list[uuid.UUID]) -> list[uuid.UUID]:
    seen: set[uuid.UUID] = set()
    result: list[uuid.UUID] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result


class CourseCategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str
    is_active: bool


class CourseCategoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=30)
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=2000)

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        cleaned = _clean_text(value).upper().replace(" ", "-")
        if not re.fullmatch(r"[A-Z0-9][A-Z0-9-]{1,29}", cleaned):
            raise ValueError("Category code may only contain letters, digits, and hyphens.")
        return cleaned

    @field_validator("name", "description")
    @classmethod
    def clean_text(cls, value: str) -> str:
        return _clean_text(value)


class CourseBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    title: str
    status: CourseStatus


class CoursePrerequisiteInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prerequisite_course_id: uuid.UUID | None = None
    requirement: str = Field(default="", max_length=250)
    is_mandatory: bool = True
    notes: str = Field(default="", max_length=500)

    @field_validator("requirement", "notes")
    @classmethod
    def clean_text(cls, value: str) -> str:
        return _clean_text(value)

    @model_validator(mode="after")
    def require_course_or_text(self) -> Self:
        if self.prerequisite_course_id is None and not self.requirement:
            raise ValueError("Select a prerequisite course or describe the entry requirement.")
        return self


class CoursePrerequisiteRead(BaseModel):
    id: uuid.UUID
    prerequisite_course: CourseBrief | None
    requirement: str
    is_mandatory: bool
    notes: str


class CourseEligibilityInput(BaseModel):
    """Ranks and corps are mandatory; prerequisites are optional.

    Free-text requirements are advisory: they are recorded for verification at
    nomination review rather than blocking the assessment automatically.
    """

    model_config = ConfigDict(extra="forbid")

    eligible_rank_ids: list[uuid.UUID] = Field(min_length=1)
    eligible_corps_ids: list[uuid.UUID] = Field(min_length=1)
    eligible_officer_type_ids: list[uuid.UUID] = Field(default_factory=list)
    min_time_in_rank_months: int = Field(default=0, ge=0, le=240)
    min_years_of_service: int = Field(default=0, ge=0, le=60)
    additional_requirements: str = Field(default="", max_length=2000)
    prerequisites: list[CoursePrerequisiteInput] = Field(default_factory=list)

    @field_validator(
        "eligible_rank_ids", "eligible_corps_ids", "eligible_officer_type_ids"
    )
    @classmethod
    def unique_ids(cls, value: list[uuid.UUID]) -> list[uuid.UUID]:
        return _dedupe_ids(value)

    @field_validator("additional_requirements")
    @classmethod
    def clean_text(cls, value: str) -> str:
        return _clean_text(value)

    @model_validator(mode="after")
    def unique_prerequisites(self) -> Self:
        course_ids = [
            entry.prerequisite_course_id
            for entry in self.prerequisites
            if entry.prerequisite_course_id is not None
        ]
        if len(course_ids) != len(set(course_ids)):
            raise ValueError("A prerequisite course can only be listed once.")
        return self


class CourseEligibilityRead(BaseModel):
    eligible_ranks: list[RankRead]
    eligible_corps: list[CorpsRead]
    eligible_officer_types: list[OfficerTypeRead]
    min_time_in_rank_months: int
    min_years_of_service: int
    additional_requirements: str
    prerequisites: list[CoursePrerequisiteRead]


class CourseFinancialInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fee_amount: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    allowance_amount: Decimal = Field(
        default=Decimal("0"), ge=0, max_digits=12, decimal_places=2
    )
    currency: str = Field(default="NGN", max_length=3)
    funding_source: str = Field(min_length=2, max_length=150)
    budget_code: str | None = Field(default=None, max_length=60)
    remarks: str = Field(default="", max_length=2000)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not CURRENCY_PATTERN.fullmatch(cleaned):
            raise ValueError("Currency must be a three-letter code such as NGN.")
        return cleaned

    @field_validator("funding_source", "remarks")
    @classmethod
    def clean_text(cls, value: str) -> str:
        return _clean_text(value)

    @field_validator("budget_code", mode="before")
    @classmethod
    def empty_to_none(cls, value: object) -> object:
        return _blank_to_none(value)


class CourseFinancialRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    fee_amount: Decimal
    allowance_amount: Decimal
    currency: str
    funding_source: str
    budget_code: str | None
    remarks: str


class CourseMaterialInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=2, max_length=200)
    material_type: MaterialType = "syllabus"
    reference: str | None = Field(default=None, max_length=300)
    description: str = Field(default="", max_length=2000)
    is_required: bool = False
    display_order: int = Field(default=0, ge=0, le=1000)

    @field_validator("title", "description")
    @classmethod
    def clean_text(cls, value: str) -> str:
        return _clean_text(value)

    @field_validator("reference", mode="before")
    @classmethod
    def empty_to_none(cls, value: object) -> object:
        return _blank_to_none(value)


class CourseMaterialRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    material_type: str
    reference: str | None
    description: str
    is_required: bool
    display_order: int


def _validate_date_range(value: date | None) -> date | None:
    if value is None:
        return None
    if value < MIN_DATE or value > MAX_DATE:
        raise ValueError("Date is outside the supported course planning range.")
    return value


class CourseCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=3, max_length=40)
    legacy_number: int | None = Field(default=None, ge=1, le=9999)
    title: str = Field(min_length=3, max_length=200)
    category_id: uuid.UUID
    organising_body: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=5000)
    nomination_open_date: date | None = None
    nomination_close_date: date | None = None
    start_date: date | None = None
    end_date: date | None = None
    slots: int = Field(ge=1, le=10000)
    eligibility: CourseEligibilityInput
    financial: CourseFinancialInput
    materials: list[CourseMaterialInput] = Field(default_factory=list, max_length=30)

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        cleaned = _clean_text(value).upper()
        if not COURSE_CODE_PATTERN.fullmatch(cleaned):
            raise ValueError(
                "Course code may only contain letters, digits, slashes, and hyphens."
            )
        return cleaned

    @field_validator("title", "organising_body", "description")
    @classmethod
    def clean_text(cls, value: str) -> str:
        return _clean_text(value)

    @field_validator(
        "nomination_open_date",
        "nomination_close_date",
        "start_date",
        "end_date",
    )
    @classmethod
    def valid_dates(cls, value: date | None) -> date | None:
        return _validate_date_range(value)

    @model_validator(mode="after")
    def validate_course_dates(self) -> Self:
        _check_date_order(
            self.nomination_open_date,
            self.nomination_close_date,
            self.start_date,
            self.end_date,
        )
        return self


class CourseUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str | None = Field(default=None, min_length=3, max_length=40)
    legacy_number: int | None = Field(default=None, ge=1, le=9999)
    title: str | None = Field(default=None, min_length=3, max_length=200)
    category_id: uuid.UUID | None = None
    organising_body: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    nomination_open_date: date | None = None
    nomination_close_date: date | None = None
    start_date: date | None = None
    end_date: date | None = None
    slots: int | None = Field(default=None, ge=1, le=10000)
    eligibility: CourseEligibilityInput | None = None
    financial: CourseFinancialInput | None = None
    materials: list[CourseMaterialInput] | None = Field(default=None, max_length=30)

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = _clean_text(value).upper()
        if not COURSE_CODE_PATTERN.fullmatch(cleaned):
            raise ValueError(
                "Course code may only contain letters, digits, slashes, and hyphens."
            )
        return cleaned

    @field_validator("title", "organising_body", "description")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        return _clean_text(value) if value is not None else None

    @field_validator(
        "nomination_open_date",
        "nomination_close_date",
        "start_date",
        "end_date",
    )
    @classmethod
    def valid_dates(cls, value: date | None) -> date | None:
        return _validate_date_range(value)


def _check_date_order(
    nomination_open: date | None,
    nomination_close: date | None,
    start: date | None,
    end: date | None,
) -> None:
    if nomination_open and nomination_close and nomination_close < nomination_open:
        raise ValueError("Nomination close date cannot precede the opening date.")
    if start and end and end < start:
        raise ValueError("Course end date cannot precede the start date.")
    if nomination_close and start and nomination_close > start:
        raise ValueError("Nominations must close on or before the course start date.")


class CourseStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: CourseStatus


class CourseSummary(BaseModel):
    id: uuid.UUID
    code: str
    legacy_number: int | None
    title: str
    category: CourseCategoryRead
    organising_body: str
    status: CourseStatus
    nomination_open_date: date | None
    nomination_close_date: date | None
    start_date: date | None
    end_date: date | None
    slots: int | None
    financial: CourseFinancialRead | None
    eligibility: CourseEligibilityRead | None
    eligibility_complete: bool
    eligibility_gaps: list[str]
    allowed_transitions: list[CourseStatus]


class CourseDetail(CourseSummary):
    description: str
    materials: list[CourseMaterialRead]
    created_at: datetime
    updated_at: datetime
    published_at: datetime | None
    archived_at: datetime | None


class CourseListResponse(BaseModel):
    items: list[CourseSummary]
    total: int
    page: int
    page_size: int
    pages: int


class CourseReferenceRead(BaseModel):
    categories: list[CourseCategoryRead]
    statuses: list[CourseStatus]
    ranks: list[RankRead]
    corps: list[CorpsRead]
    officer_types: list[OfficerTypeRead]
    prerequisite_courses: list[CourseBrief]
