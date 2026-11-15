"""Schemas for the legacy certificate OCR review workflow."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class LegacyOfficerReference(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    service_number: str
    full_name: str


class LegacyCourseReference(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    title: str


class LegacyDocumentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    officer: LegacyOfficerReference
    original_filename: str
    content_type: str
    size_bytes: int
    ocr_engine: str
    ocr_confidence: float | None
    parsed_course_title: str | None
    parsed_course_code: str | None
    parsed_completion_date: date | None
    parsed_grade: str | None
    matched_course: LegacyCourseReference | None
    match_confidence: float | None
    draft_warnings: list[str]
    review_notes: str
    reviewed_at: datetime | None
    confirmed_record_id: uuid.UUID | None
    created_at: datetime


class LegacyDocumentDetail(LegacyDocumentSummary):
    raw_text: str


class LegacyDocumentListResponse(BaseModel):
    items: list[LegacyDocumentSummary]
    total: int
    page: int
    page_size: int
    pages: int


class LegacyDocumentConfirm(BaseModel):
    """Administrator's corrected values; any omitted field falls back to OCR."""

    model_config = ConfigDict(extra="forbid")

    course_id: uuid.UUID | None = None
    completion_date: date | None = None
    grade: str | None = Field(default=None, max_length=40)
    remarks: str = Field(default="", max_length=1000)
    review_notes: str = Field(default="", max_length=2000)

    @field_validator("grade", mode="before")
    @classmethod
    def blank_grade_to_none(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value

    @field_validator("remarks", "review_notes")
    @classmethod
    def clean_text(cls, value: str) -> str:
        return " ".join(value.split())


class LegacyDocumentReject(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_notes: str = Field(min_length=5, max_length=2000)

    @field_validator("review_notes")
    @classmethod
    def clean_notes(cls, value: str) -> str:
        return " ".join(value.split())


__all__ = [
    "LegacyCourseReference",
    "LegacyDocumentConfirm",
    "LegacyDocumentDetail",
    "LegacyDocumentListResponse",
    "LegacyDocumentReject",
    "LegacyDocumentSummary",
    "LegacyOfficerReference",
]
