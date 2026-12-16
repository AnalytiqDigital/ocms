"""Administrative feedback review, internal remarks, and publication endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, require_permissions
from app.core.permissions import PermissionCode, RoleCode
from app.db.session import get_db
from app.models.personnel import Officer
from app.models.user import User
from app.schemas.assessment import (
    FeedbackActionInput,
    FeedbackAnswersUpdateInput,
    FeedbackListResponse,
    FeedbackRemarksInput,
    FeedbackResponseDetail,
    FeedbackResponseStatus,
    FeedbackTemplateCreate,
    FeedbackTemplateRead,
    OfficerFeedbackTaskRead,
    PublicFeedbackForm,
    PublicFeedbackReceipt,
    PublicFeedbackSubmission,
)
from app.services.assessment import (
    FeedbackFilters,
    create_template,
    feedback_response_detail,
    get_officer_feedback_form,
    get_feedback_response,
    list_officer_feedback,
    list_feedback,
    list_templates,
    publish_feedback,
    start_feedback_review,
    submit_officer_feedback,
    update_feedback_answers,
    update_feedback_remarks,
)

router = APIRouter(prefix="/feedback", tags=["Feedback"])

_read = require_permissions(PermissionCode.FEEDBACK_READ)
_manage = require_permissions(PermissionCode.FEEDBACK_MANAGE)
_submit = require_permissions(PermissionCode.FEEDBACK_SUBMIT)


async def _linked_officer_id(
    session: AsyncSession, actor: User
) -> uuid.UUID:
    if RoleCode.OFFICER.value not in actor.role_codes:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Officer feedback access is available only to officer accounts.",
        )
    officer_id = await session.scalar(
        select(Officer.id).where(
            Officer.user_id == actor.id,
            Officer.is_active.is_(True),
        )
    )
    if officer_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is not linked to an active officer record.",
        )
    return officer_id


def _is_officer_reader(actor: User) -> bool:
    return (
        RoleCode.OFFICER.value in actor.role_codes
        and not actor.has_permission(PermissionCode.FEEDBACK_MANAGE.value)
    )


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
    actor: Annotated[User, Depends(_read)],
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
    if _is_officer_reader(actor):
        filters = FeedbackFilters(
            status=filters.status,
            course_id=filters.course_id,
            q=filters.q,
            officer_id=await _linked_officer_id(session, actor),
        )
    return await list_feedback(session, filters, page=page, page_size=page_size)


@router.get(
    "/mine",
    response_model=list[OfficerFeedbackTaskRead],
    summary="List feedback tasks assigned to the signed-in officer",
)
async def read_my_feedback(
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_submit)],
) -> list[OfficerFeedbackTaskRead]:
    officer_id = await _linked_officer_id(session, actor)
    return await list_officer_feedback(session, officer_id)


@router.get(
    "/mine/{request_id}",
    response_model=PublicFeedbackForm,
    summary="Load a feedback questionnaire assigned to the signed-in officer",
)
async def read_my_feedback_form(
    request_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_submit)],
) -> PublicFeedbackForm:
    officer_id = await _linked_officer_id(session, actor)
    return await get_officer_feedback_form(session, request_id, officer_id)


@router.post(
    "/mine/{request_id}",
    response_model=PublicFeedbackReceipt,
    status_code=status.HTTP_201_CREATED,
    summary="Submit feedback for a course assigned to the signed-in officer",
)
async def submit_my_feedback(
    request_id: uuid.UUID,
    payload: PublicFeedbackSubmission,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_submit)],
) -> PublicFeedbackReceipt:
    officer_id = await _linked_officer_id(session, actor)
    return await submit_officer_feedback(
        session, request_id, officer_id, payload
    )


@router.get(
    "/{response_id}",
    response_model=FeedbackResponseDetail,
    summary="Read a feedback submission with its answers and audit trail",
)
async def read_feedback_response(
    response_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_read)],
) -> FeedbackResponseDetail:
    response = await get_feedback_response(session, response_id)
    if _is_officer_reader(actor):
        officer_id = await _linked_officer_id(session, actor)
        if response.officer_id != officer_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Feedback submission not found.",
            )
    return feedback_response_detail(response)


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


@router.patch(
    "/{response_id}/answers",
    response_model=FeedbackResponseDetail,
    summary="Edit submitted answers before final approval",
)
async def patch_feedback_answers(
    response_id: uuid.UUID,
    payload: FeedbackAnswersUpdateInput,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_system_admin_publish_permission)],
) -> FeedbackResponseDetail:
    return await update_feedback_answers(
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
