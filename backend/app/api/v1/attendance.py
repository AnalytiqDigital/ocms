"""Attendance and completion endpoints that trigger secure feedback links."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permissions
from app.core.permissions import PermissionCode
from app.db.session import get_db
from app.models.user import User
from app.schemas.assessment import (
    AttendanceCourseOverview,
    AttendanceListResponse,
    AttendanceRead,
    AttendanceStatus,
    AttendanceUpdate,
    CompletionStatus,
    FeedbackLinkRead,
)
from app.services.assessment import (
    AttendanceFilters,
    attendance_courses,
    attendance_read,
    get_attendance,
    list_attendance,
    reissue_feedback_link,
    update_attendance,
)

router = APIRouter(prefix="/attendance", tags=["Attendance"])

_read = require_permissions(PermissionCode.ATTENDANCE_READ)
_manage = require_permissions(PermissionCode.ATTENDANCE_MANAGE)
_feedback = require_permissions(PermissionCode.FEEDBACK_MANAGE)


@router.get(
    "/courses",
    response_model=list[AttendanceCourseOverview],
    summary="List courses that hold attendance registers",
)
async def read_attendance_courses(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
) -> list[AttendanceCourseOverview]:
    return await attendance_courses(session)


@router.get(
    "",
    response_model=AttendanceListResponse,
    summary="Read the attendance register with its summary",
)
async def read_attendance_register(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
    course_id: uuid.UUID | None = None,
    attendance_status: Annotated[
        AttendanceStatus | None, Query(alias="attendance")
    ] = None,
    completion_status: Annotated[
        CompletionStatus | None, Query(alias="completion")
    ] = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AttendanceListResponse:
    filters = AttendanceFilters(
        course_id=course_id,
        attendance_status=attendance_status.value if attendance_status else None,
        completion_status=completion_status.value if completion_status else None,
        q=q.strip() if q else None,
    )
    return await list_attendance(session, filters, page=page, page_size=page_size)


@router.get(
    "/{attendance_id}",
    response_model=AttendanceRead,
    summary="Read one attendance record and its feedback link",
)
async def read_attendance(
    attendance_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
) -> AttendanceRead:
    return attendance_read(await get_attendance(session, attendance_id))


@router.patch(
    "/{attendance_id}",
    response_model=AttendanceRead,
    summary="Mark attendance and completion, issuing the feedback link on completion",
)
async def patch_attendance(
    attendance_id: uuid.UUID,
    payload: AttendanceUpdate,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_manage)],
) -> AttendanceRead:
    return await update_attendance(session, attendance_id, payload, actor=actor)


@router.post(
    "/{attendance_id}/feedback-link",
    response_model=FeedbackLinkRead,
    summary="Issue a fresh single-use feedback link for a completed assignment",
)
async def refresh_feedback_link(
    attendance_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_feedback)],
) -> FeedbackLinkRead:
    return await reissue_feedback_link(session, attendance_id, actor=actor)
