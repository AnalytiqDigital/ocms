"""Schemas for the nomination workflow and course assignment rosters."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.courses import CourseBrief
from app.schemas.eligibility import (
    CourseEligibilityEvaluationRead,
    EligibilityCategory,
)
from app.schemas.personnel import OfficerSummary


class NominationStatus(StrEnum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    RECOMMENDED = "recommended"
    APPROVED = "approved"
    REJECTED = "rejected"
    RETURNED_FOR_CORRECTION = "returned_for_correction"
    WITHDRAWN = "withdrawn"


class NominationAction(StrEnum):
    CREATED = "created"
    SUBMITTED = "submitted"
    REVIEW_STARTED = "review_started"
    RECOMMENDED = "recommended"
    APPROVED = "approved"
    REJECTED = "rejected"
    RETURNED = "returned"
    WITHDRAWN = "withdrawn"
    OVERRIDE_INJECTED = "override_injected"
    OVERRIDE_REMOVED = "override_removed"


class AssignmentStatus(StrEnum):
    ASSIGNED = "assigned"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


def _clean_text(value: str) -> str:
    return " ".join(value.split())


class NominationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    course_id: uuid.UUID
    officer_id: uuid.UUID
    justification: str = Field(min_length=10, max_length=2000)
    submit: bool = False

    @field_validator("justification")
    @classmethod
    def require_justification(cls, value: str) -> str:
        cleaned = _clean_text(value)
        if len(cleaned) < 10:
            raise ValueError(
                "Provide a nomination justification of at least 10 characters."
            )
        return cleaned


class NominationTransitionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    comment: str = Field(default="", max_length=2000)

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, value: str) -> str:
        return _clean_text(value)


class NominationOverrideInjection(BaseModel):
    """Command-authorised placement of an officer into the nomination pool."""

    model_config = ConfigDict(extra="forbid")

    course_id: uuid.UUID
    officer_id: uuid.UUID
    justification: str = Field(min_length=10, max_length=2000)
    approve: bool = False

    @field_validator("justification")
    @classmethod
    def require_justification(cls, value: str) -> str:
        cleaned = _clean_text(value)
        if len(cleaned) < 10:
            raise ValueError(
                "Provide an override justification of at least 10 characters."
            )
        return cleaned


class NominationOverrideRemoval(BaseModel):
    """Command-authorised removal of an officer before course delivery starts."""

    model_config = ConfigDict(extra="forbid")

    course_id: uuid.UUID
    officer_id: uuid.UUID
    justification: str = Field(min_length=10, max_length=2000)

    @field_validator("justification")
    @classmethod
    def require_justification(cls, value: str) -> str:
        cleaned = _clean_text(value)
        if len(cleaned) < 10:
            raise ValueError(
                "Provide an override justification of at least 10 characters."
            )
        return cleaned


class NominationHistoryRead(BaseModel):
    id: uuid.UUID
    action: NominationAction
    from_status: NominationStatus | None
    to_status: NominationStatus
    actor: str
    actor_role: str
    comment: str
    created_at: datetime


class NominationRead(BaseModel):
    id: uuid.UUID
    course: CourseBrief
    officer: OfficerSummary
    status: NominationStatus
    justification: str
    decision_comment: str | None
    eligibility_category: EligibilityCategory
    eligibility_reason: str
    nominated_by: str | None
    approved_by: str | None
    submitted_at: datetime | None
    review_started_at: datetime | None
    decided_at: datetime | None
    withdrawn_at: datetime | None
    created_at: datetime
    updated_at: datetime
    available_actions: list[NominationAction]
    assignment_id: uuid.UUID | None


class NominationDetail(NominationRead):
    history: list[NominationHistoryRead]


class NominationSummary(BaseModel):
    total: int = 0
    draft: int = 0
    submitted: int = 0
    under_review: int = 0
    recommended: int = 0
    approved: int = 0
    rejected: int = 0
    returned_for_correction: int = 0
    withdrawn: int = 0


class NominationListResponse(BaseModel):
    items: list[NominationRead]
    summary: NominationSummary
    total: int
    page: int
    page_size: int
    pages: int


class EligibleOfficerListResponse(BaseModel):
    course: CourseBrief
    nomination_open: bool
    items: list[CourseEligibilityEvaluationRead]
    total: int
    page: int
    page_size: int
    pages: int


class AssignmentRead(BaseModel):
    id: uuid.UUID
    course: CourseBrief
    officer: OfficerSummary
    status: AssignmentStatus
    assigned_at: datetime
    assigned_by: str | None
    nomination_id: uuid.UUID | None
    remarks: str


class AssignmentCancelInput(BaseModel):
    """Audited reason for taking an officer off a course roster."""

    model_config = ConfigDict(extra="forbid")

    justification: str = Field(min_length=10, max_length=2000)

    @field_validator("justification")
    @classmethod
    def require_justification(cls, value: str) -> str:
        cleaned = _clean_text(value)
        if len(cleaned) < 10:
            raise ValueError(
                "Provide a cancellation justification of at least 10 characters."
            )
        return cleaned


class AssignmentSummary(BaseModel):
    total: int = 0
    assigned: int = 0
    completed: int = 0
    cancelled: int = 0


class AssignmentCourseOverview(BaseModel):
    course: CourseBrief
    summary: AssignmentSummary


class AssignmentListResponse(BaseModel):
    course: CourseBrief | None
    summary: AssignmentSummary
    items: list[AssignmentRead]
    total: int
    page: int
    page_size: int
    pages: int
