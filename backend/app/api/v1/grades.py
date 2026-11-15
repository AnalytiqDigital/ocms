"""Verified course grade endpoints feeding the officer 360 record."""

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
    CourseGradeInput,
    CourseGradeListResponse,
    CourseGradeRead,
    CourseGradeValue,
)
from app.services.assessment import GradeFilters, list_grades, upsert_grade

router = APIRouter(prefix="/course-grades", tags=["Course Grades"])

_read = require_permissions(PermissionCode.GRADES_READ)
_manage = require_permissions(PermissionCode.GRADES_MANAGE)


@router.get(
    "",
    response_model=CourseGradeListResponse,
    summary="Read verified course grades with their summary",
)
async def read_grades(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
    course_id: uuid.UUID | None = None,
    officer_id: uuid.UUID | None = None,
    grade: CourseGradeValue | None = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CourseGradeListResponse:
    filters = GradeFilters(
        course_id=course_id,
        officer_id=officer_id,
        grade=grade.value if grade else None,
        q=q.strip() if q else None,
    )
    return await list_grades(session, filters, page=page, page_size=page_size)


@router.put(
    "/{assignment_id}",
    response_model=CourseGradeRead,
    summary="Record or amend the verified grade for a course assignment",
)
async def put_grade(
    assignment_id: uuid.UUID,
    payload: CourseGradeInput,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_manage)],
) -> CourseGradeRead:
    return await upsert_grade(session, assignment_id, payload, actor=actor)
