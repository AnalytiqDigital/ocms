"""Administrative feedback review, internal remarks, and publication endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, require_permissions
from app.core.permissions import PermissionCode, RoleCode
from app.db.session import get_db
from app.models.user import User
from app.schemas.assessment import (
    FeedbackActionInput,
    FeedbackListResponse,
    FeedbackRemarksInput,
    FeedbackResponseDetail,
    FeedbackResponseStatus,
    FeedbackTemplateCreate,
    FeedbackTemplateRead,
)
from app.services.assessment import (
    FeedbackFilters,
    create_template,
    feedback_response_detail,
    get_feedback_response,
    list_feedback,
    list_templates,
    publish_feedback,
    start_feedback_review,
    update_feedback_remarks,
)

router = APIRouter(prefix="/feedback", tags=["Feedback"])

_read = require_permissions(PermissionCode.FEEDBACK_READ)
_manage = require_permissions(PermissionCode.FEEDBACK_MANAGE)


async def _system_admin_publish_permission(actor: CurrentUser) -> User:
    if (
        RoleCode.SUPER_ADMIN.value not in actor.role_codes
        or not actor.has_permission(PermissionCode.FEEDBACK_PUBLISH.value)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a System Administrator can publish participant feedback.",
        )
    return actor


@router.get(
    "/templates",
    response_model=list[FeedbackTemplateRead],
    summary="List questionnaire versions for a course",
)
async def read_templates(
    course_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
) -> list[FeedbackTemplateRead]:
    return await list_templates(session, course_id)


@router.post(
    "/templates",
    response_model=FeedbackTemplateRead,
    status_code=status.HTTP_201_CREATED,
    summary="Publish a new questionnaire version for a course",
)
async def create_template_record(
    payload: FeedbackTemplateCreate,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_manage)],
) -> FeedbackTemplateRead:
    return await create_template(session, payload, actor=actor)


@router.get(
    "",
    response_model=FeedbackListResponse,
    summary="Read the feedback review queue with its summary",
)
async def read_feedback(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
    feedback_status: Annotated[
        FeedbackResponseStatus | None, Query(alias="status")
    ] = None,
    course_id: uuid.UUID | None = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> FeedbackListResponse:
    filters = FeedbackFilters(
        status=feedback_status.value if feedback_status else None,
        course_id=course_id,
        q=q.strip() if q else None,
    )
    return await list_feedback(session, filters, page=page, page_size=page_size)


@router.get(
    "/{response_id}",
    response_model=FeedbackResponseDetail,
    summary="Read a feedback submission with its answers and audit trail",
)
async def read_feedback_response(
    response_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
) -> FeedbackResponseDetail:
    return feedback_response_detail(await get_feedback_response(session, response_id))


@router.post(
    "/{response_id}/review",
    response_model=FeedbackResponseDetail,
    summary="Move a submission into administrative review",
)
async def review_feedback(
    response_id: uuid.UUID,
    payload: FeedbackActionInput,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_manage)],
) -> FeedbackResponseDetail:
    return await start_feedback_review(session, response_id, payload, actor=actor)


@router.patch(
    "/{response_id}/remarks",
    response_model=FeedbackResponseDetail,
    summary="Record internal remarks while a submission is under review",
)
async def patch_feedback_remarks(
    response_id: uuid.UUID,
    payload: FeedbackRemarksInput,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_manage)],
) -> FeedbackResponseDetail:
    return await update_feedback_remarks(
        session, response_id, payload, actor=actor
    )


@router.post(
    "/{response_id}/publish",
    response_model=FeedbackResponseDetail,
    summary="Publish reviewed feedback after administrative sign-off",
)
async def publish_feedback_response(
    response_id: uuid.UUID,
    payload: FeedbackActionInput,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_system_admin_publish_permission)],
) -> FeedbackResponseDetail:
    return await publish_feedback(session, response_id, payload, actor=actor)
