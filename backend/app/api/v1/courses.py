"""Course catalogue, eligibility, publication, and reference-data endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permissions
from app.core.config import get_settings
from app.core.permissions import PermissionCode
from app.db.session import get_db
from app.models.user import User
from app.schemas.courses import (
    CourseCategoryCreate,
    CourseCategoryRead,
    CourseCreate,
    CourseDetail,
    CourseEligibilityInput,
    CourseListResponse,
    CourseReferenceRead,
    CourseStatus,
    CourseStatusUpdate,
    CourseUpdate,
)
from app.schemas.eligibility import (
    CourseEligibilityEvaluationRead,
    CourseEligibilityExceptionCreate,
    CourseEligibilityExceptionRead,
    CourseEligibilityResultsResponse,
    EligibilityCategory,
)
from app.schemas.personnel import OfficerTypeCreate, OfficerTypeRead
from app.schemas.tasks import TaskAccepted
from app.services import jobs
from app.services.background import dispatch_task
from app.services.courses import (
    CourseFilters,
    archive_course,
    change_course_status,
    course_detail,
    course_list_response,
    create_course,
    create_course_category,
    create_officer_type,
    get_course,
    get_course_reference,
    list_courses,
    publish_course,
    replace_course_eligibility,
    update_course,
)
from app.services.eligibility import (
    approve_eligibility_exception,
    get_eligibility_results,
    list_eligibility_exceptions,
    run_course_eligibility,
)

router = APIRouter(prefix="/courses", tags=["Courses"])

_read_access = require_permissions(PermissionCode.COURSES_READ)
_write_access = require_permissions(PermissionCode.COURSES_WRITE)
_eligibility_read = require_permissions(PermissionCode.ELIGIBILITY_READ)
_eligibility_manage = require_permissions(PermissionCode.ELIGIBILITY_MANAGE)
_eligibility_approve = require_permissions(PermissionCode.ELIGIBILITY_APPROVE)


@router.get(
    "/reference",
    response_model=CourseReferenceRead,
    summary="List course categories, statuses, ranks, corps, and prerequisites",
)
async def read_course_reference(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read_access)],
) -> CourseReferenceRead:
    return await get_course_reference(session)


@router.post(
    "/categories",
    response_model=CourseCategoryRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a course category",
)
async def create_category(
    payload: CourseCategoryCreate,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_write_access)],
) -> CourseCategoryRead:
    return await create_course_category(session, payload)


@router.post(
    "/officer-types",
    response_model=OfficerTypeRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create an officer type",
)
async def create_officer_type_record(
    payload: OfficerTypeCreate,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_write_access)],
) -> OfficerTypeRead:
    return await create_officer_type(session, payload)


@router.get(
    "",
    response_model=CourseListResponse,
    summary="Search and filter the course catalogue",
)
async def read_courses(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read_access)],
    q: Annotated[str | None, Query(max_length=120)] = None,
    course_status: Annotated[CourseStatus | None, Query(alias="status")] = None,
    category_id: uuid.UUID | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CourseListResponse:
    filters = CourseFilters(
        q=q.strip() if q else None,
        status=course_status.value if course_status else None,
        category_id=category_id,
    )
    courses, total, pages = await list_courses(
        session, filters, page=page, page_size=page_size
    )
    return course_list_response(courses, total, page, page_size, pages)


@router.post(
    "",
    response_model=CourseDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Create a course with its mandatory eligibility criteria",
)
async def create_course_record(
    payload: CourseCreate,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_write_access)],
) -> CourseDetail:
    course = await create_course(session, payload)
    return course_detail(course)


@router.get(
    "/{course_id}",
    response_model=CourseDetail,
    summary="Read a course with eligibility, materials, and financials",
)
async def read_course(
    course_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read_access)],
) -> CourseDetail:
    course = await get_course(session, course_id)
    return course_detail(course)


@router.patch(
    "/{course_id}",
    response_model=CourseDetail,
    summary="Update a course and its eligibility, materials, or financials",
)
async def update_course_record(
    course_id: uuid.UUID,
    payload: CourseUpdate,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_write_access)],
) -> CourseDetail:
    course = await get_course(session, course_id)
    updated = await update_course(session, course, payload)
    return course_detail(updated)


@router.put(
    "/{course_id}/eligibility",
    response_model=CourseDetail,
    summary="Replace the eligibility configuration for a course",
)
async def replace_eligibility(
    course_id: uuid.UUID,
    payload: CourseEligibilityInput,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_eligibility_manage)],
) -> CourseDetail:
    course = await get_course(session, course_id)
    updated = await replace_course_eligibility(session, course, payload)
    return course_detail(updated)


@router.post(
    "/eligibility/run-all",
    response_model=TaskAccepted,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue an eligibility recalculation for every active course",
)
async def run_all_course_eligibility(
    current_user: Annotated[User, Depends(_eligibility_manage)],
) -> TaskAccepted:
    task_id = dispatch_task(jobs.TASK_RECALCULATE_ALL, str(current_user.id))
    return TaskAccepted(
        task_id=task_id,
        status_url=f"{get_settings().api_v1_prefix}/tasks/{task_id}",
    )


@router.post(
    "/{course_id}/eligibility/run",
    response_model=CourseEligibilityResultsResponse,
    summary="Run the automated eligibility engine for every officer",
    responses={202: {"model": TaskAccepted, "description": "Assessment queued"}},
)
async def run_course_eligibility_assessment(
    course_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(_eligibility_manage)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    background: Annotated[
        bool,
        Query(description="Queue the assessment and return a task id immediately."),
    ] = False,
) -> CourseEligibilityResultsResponse | JSONResponse:
    course = await get_course(session, course_id)
    if background:
        task_id = dispatch_task(
            jobs.TASK_RECALCULATE_COURSE, str(course.id), str(current_user.id)
        )
        return JSONResponse(
            status_code=status.HTTP_202_ACCEPTED,
            content=TaskAccepted(
                task_id=task_id,
                status_url=f"{get_settings().api_v1_prefix}/tasks/{task_id}",
            ).model_dump(),
        )
    return await run_course_eligibility(
        session, course, actor=current_user, page=page, page_size=page_size
    )


@router.get(
    "/{course_id}/eligibility/results",
    response_model=CourseEligibilityResultsResponse,
    summary="Read persisted eligibility outcomes for a course",
)
async def read_course_eligibility_results(
    course_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_eligibility_read)],
    category: EligibilityCategory | None = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CourseEligibilityResultsResponse:
    course = await get_course(session, course_id)
    return await get_eligibility_results(
        session,
        course,
        category=category.value if category else None,
        q=q.strip() if q else None,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/{course_id}/eligibility/exceptions",
    response_model=CourseEligibilityEvaluationRead,
    status_code=status.HTTP_201_CREATED,
    summary="Approve an eligibility exception with a mandatory audit reason",
)
async def approve_course_eligibility_exception(
    course_id: uuid.UUID,
    payload: CourseEligibilityExceptionCreate,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(_eligibility_approve)],
) -> CourseEligibilityEvaluationRead:
    course = await get_course(session, course_id)
    return await approve_eligibility_exception(
        session, course, payload, actor=current_user
    )


@router.get(
    "/{course_id}/eligibility/exceptions",
    response_model=list[CourseEligibilityExceptionRead],
    summary="Read the audited eligibility exceptions for a course",
)
async def read_course_eligibility_exceptions(
    course_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_eligibility_read)],
) -> list[CourseEligibilityExceptionRead]:
    course = await get_course(session, course_id)
    return await list_eligibility_exceptions(session, course)


@router.post(
    "/{course_id}/publish",
    response_model=CourseDetail,
    summary="Publish a draft course after validating its configuration",
)
async def publish_course_record(
    course_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_write_access)],
) -> CourseDetail:
    course = await get_course(session, course_id)
    published = await publish_course(session, course)
    return course_detail(published)


@router.post(
    "/{course_id}/archive",
    response_model=CourseDetail,
    summary="Archive a course without deleting its history",
)
async def archive_course_record(
    course_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_write_access)],
) -> CourseDetail:
    course = await get_course(session, course_id)
    archived = await archive_course(session, course)
    return course_detail(archived)


@router.patch(
    "/{course_id}/status",
    response_model=CourseDetail,
    summary="Advance a course through a permitted lifecycle transition",
)
async def update_course_status(
    course_id: uuid.UUID,
    payload: CourseStatusUpdate,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_write_access)],
) -> CourseDetail:
    course = await get_course(session, course_id)
    updated = await change_course_status(session, course, payload)
    return course_detail(updated)
