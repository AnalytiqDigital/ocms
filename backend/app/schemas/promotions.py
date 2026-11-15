"""Schemas for the dedicated officer promotion workflow."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.clock import local_today
from app.schemas.eligibility import EligibilityCategory
from app.schemas.personnel import OfficerDetail, RankRead


def _clean_text(value: str) -> str:
    return " ".join(value.split())


class OfficerPromotionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rank_id: uuid.UUID
    effective_date: date
    promotion_type: Literal["substantive", "acting", "brevet"] = "substantive"
    authority: str | None = Field(default=None, max_length=150)
    remarks: str = Field(default="", max_length=1000)

    @field_validator("authority", mode="before")
    @classmethod
    def empty_authority_to_none(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value

    @field_validator("remarks")
    @classmethod
    def clean_remarks(cls, value: str) -> str:
        return _clean_text(value)

    @field_validator("effective_date")
    @classmethod
    def not_in_future(cls, value: date) -> date:
        if value > local_today():
            raise ValueError("Promotion date cannot be in the future.")
        return value


class PromotionCourseFlag(BaseModel):
    """A course the officer qualifies for as a result of the promotion."""

    course_id: uuid.UUID
    code: str
    title: str
    status: str
    category: EligibilityCategory
    reason: str


class OfficerPromotionResult(BaseModel):
    officer: OfficerDetail
    previous_rank: RankRead
    previous_promotion_date: date | None
    previous_time_in_rank_days: int
    effective_date: date
    time_in_rank_days: int
    courses_reassessed: int
    newly_eligible_courses: list[PromotionCourseFlag]
