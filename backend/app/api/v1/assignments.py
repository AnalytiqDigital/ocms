"""Course assignment roster endpoints generated from approved nominations."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permissions
from app.core.permissions import PermissionCode
from app.db.session import get_db
from app.models.user import User
from app.schemas.workflow import (
    AssignmentCancelInput,
    AssignmentCourseOverview,
    AssignmentListResponse,
    AssignmentRead,
    AssignmentStatus,
)
from app.services.assignments import (
    AssignmentFilters,
    assignment_courses,
    cancel_assignment,
    list_assignments,
)

router = APIRouter(prefix="/course-assignments", tags=["Course Assignments"])

_read = require_permissions(PermissionCode.ASSIGNMENTS_READ)
_manage = require_permissions(PermissionCode.ASSIGNMENTS_MANAGE)


@router.get(
    "/courses",
    response_model=list[AssignmentCourseOverview],
    summary="List courses that currently hold assignment rosters",
)
async def read_assignment_courses(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
) -> list[AssignmentCourseOverview]:
    return await assignment_courses(session)


@router.get(
    "",
    response_model=AssignmentListResponse,
    summary="Read the course assignment roster",
)
async def read_assignments(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
    course_id: uuid.UUID | None = None,
    assignment_status: Annotated[
        AssignmentStatus | None, Query(alias="status")
    ] = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AssignmentListResponse:
    filters = AssignmentFilters(
        course_id=course_id,
        status=assignment_status.value if assignment_status else None,
        q=q.strip() if q else None,
    )
    return await list_assignments(
        session, filters, page=page, page_size=page_size
    )


@router.post(
    "/{assignment_id}/cancel",
    response_model=AssignmentRead,
    summary="Cancel an active roster entry with an audit justification",
)
async def cancel_course_assignment(
    assignment_id: uuid.UUID,
    payload: AssignmentCancelInput,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(_manage)],
) -> AssignmentRead:
    return await cancel_assignment(
        session,
        assignment_id,
        justification=payload.justification,
        actor=current_user,
    )
