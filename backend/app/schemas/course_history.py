"""Officer course nomination, attendance, and eligibility history schemas."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.courses import CourseBrief


class CourseNominationHistoryRead(BaseModel):
    id: uuid.UUID
    course: CourseBrief
    status: str
    justification: str
    decision_comment: str | None
    submitted_at: datetime | None
    decided_at: datetime | None
    withdrawn_at: datetime | None
    created_at: datetime
    updated_at: datetime
    assignment_id: uuid.UUID | None


class CourseAttendanceHistoryRead(BaseModel):
    id: uuid.UUID
    assignment_id: uuid.UUID
    assignment_status: str
    course: CourseBrief
    attendance_status: str
    completion_status: str
    completed_at: datetime | None
    recorded_at: datetime | None
    remarks: str
    grade: str | None


class OfficerCourseRecordHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    course: CourseBrief
    source: str
    source_attendance_id: uuid.UUID | None
    status: str
    completion_date: date | None
    grade: str | None
    remarks: str


class OfficerCourseHistoryResponse(BaseModel):
    nominations: list[CourseNominationHistoryRead] | None
    attendance: list[CourseAttendanceHistoryRead] | None
    records: list[OfficerCourseRecordHistoryRead]
