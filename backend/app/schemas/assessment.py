"""Schemas for attendance, feedback questionnaires, publication, and grades."""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.courses import CourseBrief
from app.schemas.personnel import OfficerSummary

QUESTION_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{1,49}$")


class AttendanceStatus(StrEnum):
    PENDING = "pending"
    PRESENT = "present"
    ABSENT = "absent"
    EXCUSED = "excused"


class CompletionStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    INCOMPLETE = "incomplete"
    WITHDRAWN = "withdrawn"


class FeedbackRequestStatus(StrEnum):
    PENDING = "pending"
    SUBMITTED = "submitted"
    REVOKED = "revoked"


class FeedbackResponseStatus(StrEnum):
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    PUBLISHED = "published"


class FeedbackQuestionType(StrEnum):
    RATING = "rating"
    TEXT = "text"
    CHOICE = "choice"


class CourseGradeValue(StrEnum):
    DISTINCTION = "distinction"
    MERIT = "merit"
    PASS = "pass"
    FAIL = "fail"
    INCOMPLETE = "incomplete"


def _clean_text(value: str) -> str:
    return " ".join(value.split())


class FeedbackQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=2, max_length=50)
    prompt: str = Field(min_length=5, max_length=300)
    type: FeedbackQuestionType = FeedbackQuestionType.TEXT
    required: bool = False
    scale_min: int = Field(default=1, ge=0, le=10)
    scale_max: int = Field(default=5, ge=1, le=10)
    options: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("id")
    @classmethod
    def normalize_id(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not QUESTION_ID_PATTERN.fullmatch(cleaned):
            raise ValueError(
                "Question identifiers may only contain lowercase letters, digits, "
                "hyphens, and underscores."
            )
        return cleaned

    @field_validator("prompt")
    @classmethod
    def clean_prompt(cls, value: str) -> str:
        return _clean_text(value)

    @field_validator("options")
    @classmethod
    def clean_options(cls, value: list[str]) -> list[str]:
        return [_clean_text(option) for option in value if option.strip()]

    @model_validator(mode="after")
    def validate_question(self) -> Self:
        if self.type == FeedbackQuestionType.RATING and self.scale_max <= self.scale_min:
            raise ValueError("The rating scale maximum must exceed its minimum.")
        if self.type == FeedbackQuestionType.CHOICE:
            if len(self.options) < 2:
                raise ValueError("Choice questions require at least two options.")
            if len(set(self.options)) != len(self.options):
                raise ValueError("Choice options must be unique.")
        return self


class FeedbackTemplateCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    course_id: uuid.UUID
    title: str = Field(min_length=3, max_length=200)
    instructions: str = Field(default="", max_length=2000)
    questions: list[FeedbackQuestion] = Field(min_length=1, max_length=50)

    @field_validator("title", "instructions")
    @classmethod
    def clean_text(cls, value: str) -> str:
        return _clean_text(value)

    @model_validator(mode="after")
    def unique_questions(self) -> Self:
        identifiers = [question.id for question in self.questions]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("Question identifiers must be unique.")
        return self


class FeedbackTemplateRead(BaseModel):
    id: uuid.UUID
    course: CourseBrief
    version: int
    title: str
    instructions: str
    questions: list[FeedbackQuestion]
    status: Literal["draft", "active", "archived"]
    published_at: datetime | None
    created_by: str | None
    created_at: datetime


class AttendanceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    attendance_status: AttendanceStatus | None = None
    completion_status: CompletionStatus | None = None
    remarks: str | None = Field(default=None, max_length=2000)

    @field_validator("remarks")
    @classmethod
    def clean_remarks(cls, value: str | None) -> str | None:
        return _clean_text(value) if value is not None else None

    @model_validator(mode="after")
    def require_change(self) -> Self:
        if (
            self.attendance_status is None
            and self.completion_status is None
            and self.remarks is None
        ):
            raise ValueError("Provide an attendance status, completion status, or remark.")
        return self


class FeedbackLinkRead(BaseModel):
    request_id: uuid.UUID
    status: FeedbackRequestStatus
    expires_at: datetime
    used_at: datetime | None
    url: str | None


class AttendanceRead(BaseModel):
    id: uuid.UUID
    assignment_id: uuid.UUID
    course: CourseBrief
    officer: OfficerSummary
    attendance_status: AttendanceStatus
    completion_status: CompletionStatus
    completed_at: datetime | None
    recorded_by: str | None
    recorded_at: datetime | None
    remarks: str
    feedback: FeedbackLinkRead | None


class AttendanceSummary(BaseModel):
    total: int = 0
    pending: int = 0
    present: int = 0
    absent: int = 0
    excused: int = 0
    in_progress: int = 0
    completed: int = 0
    incomplete: int = 0
    withdrawn: int = 0
    feedback_pending: int = 0
    feedback_submitted: int = 0


class AttendanceCourseOverview(BaseModel):
    course: CourseBrief
    summary: AttendanceSummary


class AttendanceListResponse(BaseModel):
    course: CourseBrief | None
    summary: AttendanceSummary
    items: list[AttendanceRead]
    total: int
    page: int
    page_size: int
    pages: int


class OfficerFeedbackTaskRead(BaseModel):
    request_id: uuid.UUID
    course: CourseBrief
    template_title: str
    status: FeedbackRequestStatus
    expires_at: datetime
    submitted_at: datetime | None
    expired: bool


class PublicFeedbackQuestion(BaseModel):
    id: str
    prompt: str
    type: FeedbackQuestionType
    required: bool
    scale_min: int
    scale_max: int
    options: list[str]


class PublicFeedbackForm(BaseModel):
    course_code: str
    course_title: str
    officer_name: str
    template_title: str
    instructions: str
    questions: list[PublicFeedbackQuestion]
    expires_at: datetime


class PublicFeedbackAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str = Field(min_length=2, max_length=50)
    rating: int | None = Field(default=None, ge=0, le=10)
    text: str | None = Field(default=None, max_length=4000)
    choice: str | None = Field(default=None, max_length=200)

    @field_validator("text", "choice")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        return _clean_text(value) if value is not None else None


class PublicFeedbackSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answers: list[PublicFeedbackAnswer] = Field(min_length=1, max_length=50)


class PublicFeedbackReceipt(BaseModel):
    message: str
    submitted_at: datetime


class FeedbackAnswerRead(BaseModel):
    question_id: str
    prompt: str
    type: FeedbackQuestionType
    value: str | int | None
    required: bool
    scale_min: int
    scale_max: int
    options: list[str]


class FeedbackPublicationRead(BaseModel):
    id: uuid.UUID
    action: Literal[
        "review_started", "remarks_updated", "answers_edited", "published"
    ]
    actor: str
    actor_role: str
    comment: str
    created_at: datetime


class FeedbackResponseRead(BaseModel):
    id: uuid.UUID
    course: CourseBrief
    officer: OfficerSummary
    status: FeedbackResponseStatus
    template_title: str
    submitted_at: datetime
    reviewed_by: str | None
    reviewed_at: datetime | None
    published_by: str | None
    published_at: datetime | None
    internal_remarks: str


class FeedbackResponseDetail(FeedbackResponseRead):
    answers: list[FeedbackAnswerRead]
    history: list[FeedbackPublicationRead]


class FeedbackSummary(BaseModel):
    total: int = 0
    submitted: int = 0
    under_review: int = 0
    published: int = 0


class FeedbackListResponse(BaseModel):
    items: list[FeedbackResponseRead]
    summary: FeedbackSummary
    total: int
    page: int
    page_size: int
    pages: int


class FeedbackActionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    comment: str = Field(default="", max_length=2000)

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, value: str) -> str:
        return _clean_text(value)


class FeedbackAnswersUpdateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answers: list[PublicFeedbackAnswer] = Field(min_length=1, max_length=50)
    comment: str = Field(min_length=1, max_length=2000)

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, value: str) -> str:
        cleaned = _clean_text(value)
        if not cleaned:
            raise ValueError("Provide a reason for editing answers.")
        return cleaned


class FeedbackRemarksInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    internal_remarks: str = Field(max_length=2000)

    @field_validator("internal_remarks")
    @classmethod
    def clean_remarks(cls, value: str) -> str:
        return _clean_text(value)


class CourseGradeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    grade: CourseGradeValue
    score: Decimal | None = Field(default=None, ge=0, le=100)
    remarks: str = Field(default="", max_length=2000)

    @field_validator("remarks")
    @classmethod
    def clean_remarks(cls, value: str) -> str:
        return _clean_text(value)


class CourseGradeRead(BaseModel):
    id: uuid.UUID
    assignment_id: uuid.UUID
    course: CourseBrief
    officer: OfficerSummary
    grade: CourseGradeValue
    score: Decimal | None
    remarks: str
    verified_by: str | None
    verified_at: datetime
    updated_at: datetime


class GradeSummary(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    total: int = 0
    distinction: int = 0
    merit: int = 0
    pass_count: int = Field(default=0, alias="pass", serialization_alias="pass")
    fail: int = 0
    incomplete: int = 0


class CourseGradeListResponse(BaseModel):
    items: list[CourseGradeRead]
    summary: GradeSummary
    total: int
    page: int
    page_size: int
    pages: int
