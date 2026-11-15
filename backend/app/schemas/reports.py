"""Reporting and analytics schemas."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel


class OfficerRankRow(BaseModel):
    rank_id: uuid.UUID
    rank: str
    abbreviation: str
    precedence: int
    officer_count: int


class OfficerCorpsRow(BaseModel):
    corps_id: uuid.UUID
    corps: str
    code: str
    officer_count: int


class CourseCompletionRow(BaseModel):
    course_id: uuid.UUID
    code: str
    title: str
    status: str
    start_date: date | None
    end_date: date | None
    roster_count: int
    completed_count: int
    incomplete_count: int
    withdrawn_count: int
    completion_rate: float


class RankReport(BaseModel):
    generated_at: datetime
    items: list[OfficerRankRow]
    total_officers: int


class CorpsReport(BaseModel):
    generated_at: datetime
    items: list[OfficerCorpsRow]
    total_officers: int


class ReportsSummary(BaseModel):
    generated_at: datetime
    active_officers: int
    courses: int
    roster_count: int
    completed_count: int
    completion_rate: float


class CompletionReport(BaseModel):
    generated_at: datetime
    summary: ReportsSummary
    items: list[CourseCompletionRow]


__all__ = [
    "CompletionReport",
    "CorpsReport",
    "CourseCompletionRow",
    "OfficerCorpsRow",
    "OfficerRankRow",
    "RankReport",
    "ReportsSummary",
]
