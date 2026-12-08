"""Pydantic schemas for personnel reference data and officer records."""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime
from typing import Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

from app.core.clock import local_today

SERVICE_NUMBER_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9/-]{2,49}$")
INTAKE_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9/-]{1,49}$")
MIN_DATE = date(1900, 1, 1)


def _clean_text(value: str) -> str:
    return " ".join(value.split())


def _blank_to_none(value: object) -> object:
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned or None
    return value


class RankRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    title: str
    abbreviation: str
    category: str
    precedence: int


class CorpsRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str


class DepartmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str


class UnitRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    unit_type: str
    location: str
    parent_unit_id: uuid.UUID | None


class OfficerTypeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str
    is_active: bool


class OfficerTypeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=20)
    name: str = Field(min_length=2, max_length=100)
    description: str = Field(default="", max_length=2000)

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        cleaned = _clean_text(value).upper().replace(" ", "-")
        if not re.fullmatch(r"[A-Z0-9][A-Z0-9-]{1,19}", cleaned):
            raise ValueError("Officer type code may only contain letters, digits, and hyphens.")
        return cleaned

    @field_validator("name", "description")
    @classmethod
    def clean_text(cls, value: str) -> str:
        return _clean_text(value)


class PersonnelReferenceRead(BaseModel):
    ranks: list[RankRead]
    corps: list[CorpsRead]
    departments: list[DepartmentRead]
    units: list[UnitRead]
    officer_types: list[OfficerTypeRead]


class QualificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    qualification: str
    field_of_study: str | None
    institution: str
    year_obtained: int | None
    grade: str | None


class QualificationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    qualification: str = Field(min_length=2, max_length=150)
    field_of_study: str | None = Field(default=None, max_length=150)
    institution: str = Field(min_length=2, max_length=200)
    year_obtained: int | None = Field(default=None, ge=1940, le=2100)
    grade: str | None = Field(default=None, max_length=60)

    @field_validator("qualification", "institution")
    @classmethod
    def clean_required(cls, value: str) -> str:
        return _clean_text(value)

    @field_validator("field_of_study", "grade", mode="before")
    @classmethod
    def empty_to_none(cls, value: object) -> object:
        return _blank_to_none(value)


class RankHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    rank: RankRead
    effective_date: date
    reference: str | None
    remarks: str


class PromotionHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    from_rank: RankRead | None
    to_rank: RankRead
    effective_date: date
    promotion_type: str
    authority: str | None
    remarks: str


class PostingHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    unit: UnitRead
    appointment: str
    start_date: date
    end_date: date | None
    remarks: str


class OfficerSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    service_number: str
    intake_number: str
    full_name: str
    email: EmailStr | None
    phone: str | None
    rank: RankRead
    corps: CorpsRead
    department: DepartmentRead | None
    unit: UnitRead | None
    officer_type: OfficerTypeRead | None
    current_appointment: str | None
    date_commissioned: date | None
    is_active: bool


class OfficerDetail(OfficerSummary):
    first_name: str
    middle_name: str | None
    last_name: str
    gender: str | None
    date_of_birth: date | None
    state_of_origin: str | None
    nationality: str
    date_of_last_promotion: date | None
    created_at: datetime
    updated_at: datetime
    deactivated_at: datetime | None
    rank_history: list[RankHistoryRead]
    promotion_history: list[PromotionHistoryRead]
    posting_history: list[PostingHistoryRead]
    qualifications: list[QualificationRead]


class OfficerListResponse(BaseModel):
    items: list[OfficerSummary]
    total: int
    page: int
    page_size: int
    pages: int


class PriorCourseCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    course_id: uuid.UUID
    completion_date: date
    grade: str | None = Field(default=None, max_length=20)

    @field_validator("completion_date")
    @classmethod
    def valid_completion_date(cls, value: date) -> date:
        if value < MIN_DATE:
            raise ValueError("Course completion date is before the supported service range.")
        if value > local_today():
            raise ValueError("Course completion date cannot be in the future.")
        return value

    @field_validator("grade", mode="before")
    @classmethod
    def clean_grade(cls, value: object) -> object:
        return _blank_to_none(value)


class OfficerCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service_number: str = Field(min_length=3, max_length=50)
    intake_number: str = Field(min_length=2, max_length=50)
    first_name: str = Field(min_length=1, max_length=100)
    middle_name: str | None = Field(default=None, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    gender: Literal["male", "female"] | None = None
    date_of_birth: date | None = None
    state_of_origin: str | None = Field(default=None, max_length=60)
    nationality: str = Field(default="Nigerian", max_length=60)

    rank_id: uuid.UUID
    corps_id: uuid.UUID
    department_id: uuid.UUID | None = None
    unit_id: uuid.UUID | None = None
    officer_type_id: uuid.UUID | None = None
    current_appointment: str | None = Field(default=None, max_length=150)
    date_commissioned: date | None = None
    date_of_last_promotion: date | None = None

    qualifications: list[QualificationCreate] = Field(default_factory=list, max_length=20)
    prior_completed_courses: list[PriorCourseCreate] = Field(
        default_factory=list, max_length=50
    )

    @field_validator("service_number")
    @classmethod
    def normalize_service_number(cls, value: str) -> str:
        cleaned = _clean_text(value).upper()
        if not SERVICE_NUMBER_PATTERN.fullmatch(cleaned):
            raise ValueError(
                "Service number may only contain letters, digits, slashes, and hyphens."
            )
        return cleaned

    @field_validator("intake_number")
    @classmethod
    def normalize_intake_number(cls, value: str) -> str:
        cleaned = _clean_text(value).upper()
        if not INTAKE_PATTERN.fullmatch(cleaned):
            raise ValueError(
                "Intake number may only contain letters, digits, slashes, and hyphens."
            )
        return cleaned

    @field_validator("first_name", "last_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return _clean_text(value)

    @field_validator(
        "middle_name", "phone", "state_of_origin", "current_appointment", mode="before"
    )
    @classmethod
    def empty_string_to_none(cls, value: object) -> object:
        return _blank_to_none(value)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr | None) -> str | None:
        return str(value).lower() if value else None

    @field_validator("nationality", mode="before")
    @classmethod
    def default_nationality(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return "Nigerian"
        return value

    @field_validator("date_of_birth", "date_commissioned", "date_of_last_promotion")
    @classmethod
    def valid_service_date(cls, value: date | None) -> date | None:
        if value is None:
            return None
        if value < MIN_DATE:
            raise ValueError("Date is before the supported service range.")
        if value > local_today():
            raise ValueError("Date cannot be in the future.")
        return value

    @model_validator(mode="after")
    def check_career_dates(self) -> Self:
        if (
            self.date_commissioned
            and self.date_of_last_promotion
            and self.date_of_last_promotion < self.date_commissioned
        ):
            raise ValueError("Date of last promotion cannot precede the commissioning date.")
        course_ids = [entry.course_id for entry in self.prior_completed_courses]
        if len(course_ids) != len(set(course_ids)):
            raise ValueError("A prior course can only be selected once.")
        return self


class OfficerUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service_number: str | None = Field(default=None, min_length=3, max_length=50)
    intake_number: str | None = Field(default=None, min_length=2, max_length=50)
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    middle_name: str | None = Field(default=None, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    gender: Literal["male", "female"] | None = None
    date_of_birth: date | None = None
    state_of_origin: str | None = Field(default=None, max_length=60)
    nationality: str | None = Field(default=None, max_length=60)

    rank_id: uuid.UUID | None = None
    corps_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    unit_id: uuid.UUID | None = None
    officer_type_id: uuid.UUID | None = None
    current_appointment: str | None = Field(default=None, max_length=150)
    date_commissioned: date | None = None
    date_of_last_promotion: date | None = None

    effective_date: date | None = None
    promotion_type: Literal["substantive", "acting", "brevet"] = "substantive"
    promotion_authority: str | None = Field(default=None, max_length=150)

    @field_validator("service_number")
    @classmethod
    def normalize_service_number(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = _clean_text(value).upper()
        if not SERVICE_NUMBER_PATTERN.fullmatch(cleaned):
            raise ValueError(
                "Service number may only contain letters, digits, slashes, and hyphens."
            )
        return cleaned

    @field_validator("intake_number")
    @classmethod
    def normalize_intake_number(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = _clean_text(value).upper()
        if not INTAKE_PATTERN.fullmatch(cleaned):
            raise ValueError(
                "Intake number is required and may only contain letters, digits, "
                "slashes, and hyphens."
            )
        return cleaned

    @field_validator("first_name", "last_name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        return _clean_text(value) if value is not None else None

    @field_validator(
        "middle_name",
        "phone",
        "state_of_origin",
        "current_appointment",
        "promotion_authority",
        mode="before",
    )
    @classmethod
    def empty_string_to_none(cls, value: object) -> object:
        return _blank_to_none(value)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr | None) -> str | None:
        return str(value).lower() if value else None

    @field_validator("nationality", mode="before")
    @classmethod
    def empty_nationality_to_none(cls, value: object) -> object:
        return _blank_to_none(value)

    @field_validator("date_of_birth", "date_commissioned", "date_of_last_promotion")
    @classmethod
    def valid_service_date(cls, value: date | None) -> date | None:
        if value is None:
            return None
        if value < MIN_DATE:
            raise ValueError("Date is before the supported service range.")
        if value > local_today():
            raise ValueError("Date cannot be in the future.")
        return value


class CsvImportError(BaseModel):
    row: int
    service_number: str | None = None
    message: str


class CsvImportResult(BaseModel):
    total_rows: int
    created: int
    failed: int
    errors: list[CsvImportError]
