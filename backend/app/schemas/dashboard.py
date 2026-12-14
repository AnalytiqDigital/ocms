"""Dashboard summary schemas."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel


class UpcomingCourseAlert(BaseModel):
    course_id: uuid.UUID
    code: str
    title: str
    start_date: date
    status: str
    eligible_officers: int


class DashboardCourseItem(BaseModel):
    id: uuid.UUID
    code: str
    title: str
    status: str
    start_date: date | None


class DashboardNominationItem(BaseModel):
    id: uuid.UUID
    course_code: str
    course_title: str
    officer_name: str
    service_number: str
    status: str
    updated_at: datetime


class DashboardSummary(BaseModel):
    as_of: date
    window_end: date
    window_days: int
    total_officers: int
    active_courses: int
    pending_nominations: int
    attendance_rate: float | None
    nomination_queue_visible: bool
    upcoming_courses: int
    eligible_officers: int
    eligible_assignments: int
    upcoming: list[UpcomingCourseAlert]
    course_pipeline: list[DashboardCourseItem]
    nomination_queue: list[DashboardNominationItem]
