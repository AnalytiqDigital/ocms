"""Officer registry API endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permissions
from app.core.config import get_settings
from app.core.permissions import PermissionCode, RoleCode
from app.db.session import get_db
from app.models.user import User
from app.schemas.course_history import OfficerCourseHistoryResponse
from app.schemas.personnel import (
    CsvImportResult,
    OfficerCreate,
    OfficerDetail,
    OfficerListResponse,
    OfficerSummary,
    OfficerUpdate,
    PersonnelReferenceRead,
)
from app.schemas.promotions import OfficerPromotionRequest, OfficerPromotionResult
from app.schemas.tasks import TaskAccepted
from app.services import jobs
from app.services.background import dispatch_task
from app.services.officers import (
    CSV_TEMPLATE,
    OfficerFilters,
    archive_officer,
    create_officer,
    get_officer,
    get_officer_course_history,
    get_reference_data,
    import_officers_from_csv,
    list_officers,
    update_officer,
)
from app.services.promotions import promote_officer

router = APIRouter(prefix="/officers", tags=["Officers"])

_read_access = require_permissions(PermissionCode.OFFICERS_READ)
_write_access = require_permissions(PermissionCode.OFFICERS_WRITE)

MAX_CSV_BYTES = 2 * 1024 * 1024
ALLOWED_CSV_CONTENT_TYPES = {
    "text/csv",
    "application/csv",
    "application/vnd.ms-excel",
    "application/octet-stream",
    "",
}


@router.get(
    "/reference",
    response_model=PersonnelReferenceRead,
    summary="List ranks, corps, departments, and formations",
)
async def read_personnel_reference(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read_access)],
) -> PersonnelReferenceRead:
    return PersonnelReferenceRead.model_validate(await get_reference_data(session))


@router.get(
    "/import/template",
    summary="Download the officer CSV import template",
    response_class=Response,
)
async def download_import_template(
    _: Annotated[User, Depends(_write_access)],
) -> Response:
    return Response(
        content=CSV_TEMPLATE,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="officer-import-template.csv"'},
    )


@router.post(
    "/import",
    response_model=CsvImportResult,
    summary="Bulk import officers from a CSV file",
    responses={202: {"model": TaskAccepted, "description": "Import queued"}},
)
async def import_officers(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_write_access)],
    file: Annotated[UploadFile, File(description="UTF-8 CSV file of officer records")],
    background: Annotated[
        bool,
        Query(description="Queue the import and return a task id immediately."),
    ] = False,
) -> CsvImportResult | JSONResponse:
    filename = (file.filename or "").lower()
    if not filename.endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Upload an officer records file with a .csv extension.",
        )
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_CSV_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Upload an officer records file in CSV format.",
        )

    content = await file.read(MAX_CSV_BYTES + 1)
    if len(content) > MAX_CSV_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="CSV files are limited to 2 MB.",
        )
    if background:
        try:
            csv_text = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="The CSV file must be UTF-8 encoded.",
            ) from exc
        task_id = dispatch_task(jobs.TASK_IMPORT_OFFICERS, csv_text)
        return JSONResponse(
            status_code=status.HTTP_202_ACCEPTED,
            content=TaskAccepted(
                task_id=task_id,
                status_url=f"{get_settings().api_v1_prefix}/tasks/{task_id}",
            ).model_dump(),
        )
    return await import_officers_from_csv(session, content)


@router.get(
    "",
    response_model=OfficerListResponse,
    summary="Search and filter the officer registry",
)
async def read_officers(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read_access)],
    q: Annotated[str | None, Query(max_length=120)] = None,
    rank_id: uuid.UUID | None = None,
    corps_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    unit_id: uuid.UUID | None = None,
    is_active: bool | None = None,
    state_of_origin: Annotated[str | None, Query(max_length=60)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> OfficerListResponse:
    filters = OfficerFilters(
        q=q.strip() if q else None,
        rank_id=rank_id,
        corps_id=corps_id,
        department_id=department_id,
        unit_id=unit_id,
        is_active=is_active,
        state_of_origin=state_of_origin,
    )
    officers, total, pages = await list_officers(session, filters, page=page, page_size=page_size)
    return OfficerListResponse(
        items=[OfficerSummary.model_validate(officer) for officer in officers],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.post(
    "",
    response_model=OfficerDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Create an officer service record",
)
async def create_officer_record(
    payload: OfficerCreate,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_write_access)],
) -> OfficerDetail:
    officer = await create_officer(session, payload, actor=actor)
    return OfficerDetail.model_validate(officer)


@router.get(
    "/{officer_id}",
    response_model=OfficerDetail,
    summary="Read the 360-degree officer profile",
)
async def read_officer(
    officer_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read_access)],
) -> OfficerDetail:
    officer = await get_officer(session, officer_id)
    return OfficerDetail.model_validate(officer)


@router.get(
    "/{officer_id}/course-history",
    response_model=OfficerCourseHistoryResponse,
    summary="Read course nominations, attendance, and eligibility history",
)
async def read_officer_course_history(
    officer_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_read_access)],
) -> OfficerCourseHistoryResponse:
    is_super_admin = RoleCode.SUPER_ADMIN.value in actor.role_codes
    return await get_officer_course_history(
        session,
        officer_id,
        include_nominations=(
            is_super_admin
            or actor.has_permission(PermissionCode.NOMINATIONS_READ.value)
        ),
        include_attendance=(
            is_super_admin
            or actor.has_permission(PermissionCode.ATTENDANCE_READ.value)
        ),
        include_grades=(
            is_super_admin
            or actor.has_permission(PermissionCode.GRADES_READ.value)
        ),
    )


@router.patch(
    "/{officer_id}",
    response_model=OfficerDetail,
    summary="Update an officer service record",
)
async def update_officer_record(
    officer_id: uuid.UUID,
    payload: OfficerUpdate,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_write_access)],
) -> OfficerDetail:
    officer = await get_officer(session, officer_id)
    updated = await update_officer(session, officer, payload, actor=actor)
    return OfficerDetail.model_validate(updated)


@router.post(
    "/{officer_id}/promote",
    response_model=OfficerPromotionResult,
    status_code=status.HTTP_201_CREATED,
    summary="Promote an officer and recheck course eligibility",
)
async def promote_officer_record(
    officer_id: uuid.UUID,
    payload: OfficerPromotionRequest,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_write_access)],
) -> OfficerPromotionResult:
    return await promote_officer(session, officer_id, payload, actor=actor)


@router.delete(
    "/{officer_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Archive an officer record without destroying career history",
)
async def archive_officer_record(
    officer_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_write_access)],
) -> None:
    officer = await get_officer(session, officer_id)
    await archive_officer(session, officer, actor=actor)
