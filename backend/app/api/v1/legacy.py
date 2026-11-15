"""Legacy certificate upload, review, and confirmation endpoints."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Annotated, Literal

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
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permissions
from app.core.config import get_settings
from app.core.permissions import PermissionCode
from app.db.session import get_db
from app.models.user import User
from app.schemas.legacy import (
    LegacyDocumentConfirm,
    LegacyDocumentDetail,
    LegacyDocumentListResponse,
    LegacyDocumentReject,
    LegacyDocumentSummary,
)
from app.services.legacy import (
    LegacyDocumentFilters,
    confirm_legacy_document,
    get_legacy_document,
    ingest_legacy_document,
    list_legacy_documents,
    read_document_bytes,
    reject_legacy_document,
)
from app.services.ocr import IMAGE_CONTENT_TYPES, IMAGE_EXTENSIONS

router = APIRouter(prefix="/legacy-documents", tags=["Legacy Records"])

_read = require_permissions(PermissionCode.OFFICERS_READ)
_write = require_permissions(PermissionCode.OFFICERS_WRITE)

ALLOWED_CONTENT_TYPES = IMAGE_CONTENT_TYPES | {"application/octet-stream", ""}


@router.post(
    "/officers/{officer_id}",
    response_model=LegacyDocumentDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a scanned certificate and draft a past course record",
)
async def upload_legacy_document(
    officer_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_write)],
    file: Annotated[UploadFile, File(description="Scanned certificate image")],
) -> LegacyDocumentDetail:
    filename = file.filename or ""
    suffix = Path(filename).suffix.lower()
    if suffix not in IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Upload the certificate as PNG, JPEG, TIFF, BMP, WEBP, or GIF.",
        )
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=(
                "Upload the certificate as an image file (PNG, JPEG, TIFF, BMP, "
                "WEBP, or GIF)."
            ),
        )

    settings = get_settings()
    content = await file.read(settings.ocr_max_upload_bytes + 1)
    if len(content) > settings.ocr_max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Certificate scans are limited to {settings.ocr_max_upload_mb} MB.",
        )

    document = await ingest_legacy_document(
        session,
        officer_id,
        filename=Path(filename).name,
        content_type=content_type,
        content=content,
        actor=actor,
    )
    return LegacyDocumentDetail.model_validate(document)


@router.get(
    "",
    response_model=LegacyDocumentListResponse,
    summary="List certificate imports and their review status",
)
async def read_legacy_documents(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
    officer_id: uuid.UUID | None = None,
    document_status: Annotated[
        Literal["pending_review", "confirmed", "rejected"] | None,
        Query(alias="status"),
    ] = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> LegacyDocumentListResponse:
    filters = LegacyDocumentFilters(
        officer_id=officer_id,
        status=document_status,
        q=q.strip() if q else None,
    )
    documents, total, pages = await list_legacy_documents(
        session, filters, page=page, page_size=page_size
    )
    return LegacyDocumentListResponse(
        items=[LegacyDocumentSummary.model_validate(document) for document in documents],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.get(
    "/{document_id}",
    response_model=LegacyDocumentDetail,
    summary="Read one certificate import with its extracted text",
)
async def read_legacy_document(
    document_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
) -> LegacyDocumentDetail:
    document = await get_legacy_document(session, document_id)
    return LegacyDocumentDetail.model_validate(document)


@router.get(
    "/{document_id}/file",
    summary="Download the stored certificate scan",
    response_class=Response,
)
async def download_legacy_document(
    document_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
) -> Response:
    document = await get_legacy_document(session, document_id)
    content = await read_document_bytes(session, document)
    safe_name = document.original_filename.replace('"', "").replace("\n", "").replace("\r", "")
    return Response(
        content=content,
        media_type=document.content_type,
        headers={"Content-Disposition": f'inline; filename="{safe_name}"'},
    )


@router.post(
    "/{document_id}/confirm",
    response_model=LegacyDocumentDetail,
    summary="Verify a draft and save it to the officer's course history",
)
async def confirm_legacy_document_record(
    document_id: uuid.UUID,
    payload: LegacyDocumentConfirm,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_write)],
) -> LegacyDocumentDetail:
    document = await get_legacy_document(session, document_id)
    updated = await confirm_legacy_document(session, document, payload, actor=actor)
    return LegacyDocumentDetail.model_validate(updated)


@router.post(
    "/{document_id}/reject",
    response_model=LegacyDocumentDetail,
    summary="Reject a draft certificate import with a reason",
)
async def reject_legacy_document_record(
    document_id: uuid.UUID,
    payload: LegacyDocumentReject,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_write)],
) -> LegacyDocumentDetail:
    document = await get_legacy_document(session, document_id)
    updated = await reject_legacy_document(session, document, payload, actor=actor)
    return LegacyDocumentDetail.model_validate(updated)
