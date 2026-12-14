"""Dashboard summary schemas."""

from __future__ import annotations

import uuid
from datetime import date

from pydantic import BaseModel


class UpcomingCourseAlert(BaseModel):
    course_id: uuid.UUID
    code: str
    title: str
    start_date: date
    status: str
    eligible_officers: int


class DashboardSummary(BaseModel):
    as_of: date
    window_end: date
    window_days: int
    total_officers: int
    upcoming_courses: int
    eligible_officers: int
    eligible_assignments: int
    upcoming: list[UpcomingCourseAlert]
