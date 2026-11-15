"""Schemas for automated course eligibility screening and exceptions."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.courses import CourseBrief
from app.schemas.personnel import OfficerSummary


class EligibilityCategory(StrEnum):
    ELIGIBLE = "eligible"
    NOT_ELIGIBLE = "not_eligible"
    PENDING_VERIFICATION = "pending_verification"
    EXCEPTION_APPROVED = "exception_approved"


class EligibilityCheckStatus(StrEnum):
    PASS = "pass"
    FAIL = "fail"
    PENDING = "pending"
    INFO = "info"


class EligibilityCheckRead(BaseModel):
    model_config = ConfigDict(extra="ignore")

    code: str
    label: str
    status: EligibilityCheckStatus
    detail: str


class CourseEligibilityEvaluationRead(BaseModel):
    id: uuid.UUID
    officer: OfficerSummary
    category: EligibilityCategory
    decision_reason: str
    exception_reason: str | None
    exception_approved_by: str | None
    exception_approved_at: datetime | None
    checks: list[EligibilityCheckRead]
    evaluated_at: datetime
    evaluated_by: str | None


class EligibilitySummary(BaseModel):
    total: int = 0
    eligible: int = 0
    not_eligible: int = 0
    pending_verification: int = 0
    exception_approved: int = 0


class CourseEligibilityResultsResponse(BaseModel):
    course: CourseBrief
    summary: EligibilitySummary
    items: list[CourseEligibilityEvaluationRead]
    total: int
    page: int
    page_size: int
    pages: int
    last_evaluated_at: datetime | None


class CourseEligibilityExceptionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    officer_id: uuid.UUID
    reason: str = Field(max_length=1000)

    @field_validator("reason")
    @classmethod
    def require_audit_reason(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 10:
            raise ValueError(
                "Provide an audit reason of at least 10 characters for the exception."
            )
        return cleaned


class CourseEligibilityExceptionRead(BaseModel):
    id: uuid.UUID
    course_id: uuid.UUID
    officer_id: uuid.UUID
    officer_name: str
    reason: str
    approved_by: str | None
    created_at: datetime
