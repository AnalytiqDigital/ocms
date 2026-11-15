"""Schemas for mandatory-progression gap analysis and bulk nomination."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.personnel import OfficerSummary


class GapCourseRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    title: str


class CareerGapRow(BaseModel):
    officer: OfficerSummary
    rule_id: uuid.UUID
    course: GapCourseRef
    max_time_in_rank_months: int
    months_in_rank: int
    months_overdue: int
    cohort_label: str


class RankGapSummary(BaseModel):
    rank_id: uuid.UUID
    rank_title: str
    officers: int
    gaps: int


class CourseGapSummary(BaseModel):
    course_id: uuid.UUID
    course_code: str
    course_title: str
    officers: int
    gaps: int


class CohortGapSummary(BaseModel):
    rank_id: uuid.UUID
    rank_title: str
    intake_number: str
    officers: int
    gaps: int


class GapAnalysisResponse(BaseModel):
    items: list[CareerGapRow]
    total: int
    overdue_officers: int
    page: int
    page_size: int
    pages: int
    by_rank: list[RankGapSummary]
    by_course: list[CourseGapSummary]
    cohorts: list[CohortGapSummary]
    generated_at: datetime


class CareerRuleInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rank_id: uuid.UUID
    course_id: uuid.UUID
    max_time_in_rank_months: int = Field(default=24, ge=1, le=120)
    title: str = Field(default="", max_length=160)
    rationale: str = Field(default="", max_length=2000)
    is_active: bool = True

    @field_validator("title", "rationale")
    @classmethod
    def clean_text(cls, value: str) -> str:
        return " ".join(value.split())


class CareerRuleReplace(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rules: list[CareerRuleInput] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def unique_pairs(self) -> CareerRuleReplace:
        seen: set[tuple[uuid.UUID, uuid.UUID]] = set()
        for rule in self.rules:
            key = (rule.rank_id, rule.course_id)
            if key in seen:
                raise ValueError(
                    "Each rank and course pair may appear only once in the rulebook."
                )
            seen.add(key)
        return self


class CareerRuleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    rank_id: uuid.UUID
    course_id: uuid.UUID
    max_time_in_rank_months: int
    title: str
    rationale: str
    is_active: bool
    rank_title: str = ""
    rank_code: str = ""
    course_code: str = ""
    course_title: str = ""


class CareerRuleListResponse(BaseModel):
    items: list[CareerRuleRead]
    total: int


class GapCourseOption(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    title: str
    status: str
    start_date: date | None
    nomination_open_date: date | None
    nomination_close_date: date | None
    slots: int | None
    nomination_open: bool = False


class GapCourseListResponse(BaseModel):
    items: list[GapCourseOption]
    total: int


class BulkNominationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    course_id: uuid.UUID
    officer_ids: list[uuid.UUID] = Field(min_length=1, max_length=100)
    justification: str = Field(min_length=10, max_length=2000)
    submit: bool = False

    @field_validator("justification")
    @classmethod
    def clean_justification(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 10:
            raise ValueError(
                "Provide a nomination justification of at least 10 characters."
            )
        return cleaned

    @model_validator(mode="after")
    def unique_officers(self) -> BulkNominationRequest:
        if len(set(self.officer_ids)) != len(self.officer_ids):
            raise ValueError("Each officer may be selected only once.")
        return self


class BulkNominationResultItem(BaseModel):
    officer_id: uuid.UUID
    service_number: str
    full_name: str
    nominated: bool
    nomination_id: uuid.UUID | None = None
    reason: str | None = None


class BulkNominationResponse(BaseModel):
    course: GapCourseRef
    requested: int
    nominated: int
    failed: int
    submitted: bool
    results: list[BulkNominationResultItem]


__all__ = [
    "BulkNominationRequest",
    "BulkNominationResponse",
    "BulkNominationResultItem",
    "CareerGapRow",
    "CareerRuleInput",
    "CareerRuleListResponse",
    "CareerRuleRead",
    "CareerRuleReplace",
    "CohortGapSummary",
    "CourseGapSummary",
    "GapAnalysisResponse",
    "GapCourseListResponse",
    "GapCourseOption",
    "GapCourseRef",
    "RankGapSummary",
]
