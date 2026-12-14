"""Nomination submission, review, approval, and audit endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permissions
from app.core.permissions import PermissionCode
from app.db.session import get_db
from app.models.user import User
from app.schemas.eligibility import CourseEligibilityResultsResponse
from app.schemas.workflow import (
    EligibleOfficerListResponse,
    NominationAction,
    NominationCreate,
    NominationDetail,
    NominationListResponse,
    NominationOverrideInjection,
    NominationOverrideRemoval,
    NominationStatus,
    NominationTransitionInput,
)
from app.services.courses import get_course
from app.services.eligibility import run_course_eligibility
from app.services.nominations import (
    NominationFilters,
    create_nomination,
    ensure_nomination_visible,
    get_nomination,
    list_eligible_officers,
    list_nominations,
    nomination_detail,
    override_inject_nomination,
    override_remove_nomination,
    transition_nomination,
)

router = APIRouter(prefix="/nominations", tags=["Nominations"])

_read = require_permissions(PermissionCode.NOMINATIONS_READ)
_create = require_permissions(PermissionCode.NOMINATIONS_CREATE)
_review = require_permissions(PermissionCode.NOMINATIONS_REVIEW)
_approve = require_permissions(PermissionCode.NOMINATIONS_APPROVE)


@router.post(
    "/eligible-officers/refresh",
    response_model=CourseEligibilityResultsResponse,
    summary="Refresh course eligibility before nominating an officer",
)
async def refresh_eligible_officers(
    course_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(_create)],
) -> CourseEligibilityResultsResponse:
    course = await get_course(session, course_id)
    return await run_course_eligibility(
        session, course, actor=current_user, page_size=1
    )


@router.get(
    "/eligible-officers",
    response_model=EligibleOfficerListResponse,
    summary="List eligible officers without an active nomination for a course",
)
async def read_eligible_officers(
    course_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_create)],
    q: Annotated[str | None, Query(max_length=120)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> EligibleOfficerListResponse:
    course = await get_course(session, course_id)
    return await list_eligible_officers(
        session,
        course,
        q=q.strip() if q else None,
        page=page,
        page_size=page_size,
    )


@router.get(
    "",
    response_model=NominationListResponse,
    summary="Search the nomination register and its status summary",
)
async def read_nominations(
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(_read)],
    nomination_status: Annotated[
        NominationStatus | None, Query(alias="status")
    ] = None,
    course_id: uuid.UUID | None = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> NominationListResponse:
    filters = NominationFilters(
        status=nomination_status.value if nomination_status else None,
        course_id=course_id,
        q=q.strip() if q else None,
    )
    return await list_nominations(
        session,
        filters,
        page=page,
        page_size=page_size,
        actor=current_user,
    )


@router.post(
    "",
    response_model=NominationDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Create a draft nomination, optionally submitting it immediately",
)
async def create_nomination_record(
    payload: NominationCreate,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(_create)],
) -> NominationDetail:
    return await create_nomination(session, payload, actor=current_user)


@router.post(
    "/overrides/inject",
    response_model=NominationDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Inject an officer into a course regardless of the eligibility outcome",
)
async def inject_nomination_override(
    payload: NominationOverrideInjection,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(_approve)],
) -> NominationDetail:
    return await override_inject_nomination(session, payload, actor=current_user)


@router.post(
    "/overrides/remove",
    response_model=NominationDetail,
    summary="Remove a nominated officer before course delivery begins",
)
async def remove_nomination_override(
    payload: NominationOverrideRemoval,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(_approve)],
) -> NominationDetail:
    return await override_remove_nomination(session, payload, actor=current_user)


@router.get(
    "/{nomination_id}",
    response_model=NominationDetail,
    summary="Read a nomination with its complete decision history",
)
async def read_nomination(
    nomination_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(_read)],
) -> NominationDetail:
    nomination = await get_nomination(session, nomination_id)
    ensure_nomination_visible(nomination, current_user)
    return nomination_detail(nomination, current_user)


async def _transition(
    session: AsyncSession,
    nomination_id: uuid.UUID,
    action: NominationAction,
    payload: NominationTransitionInput,
    actor: User,
) -> NominationDetail:
    return await transition_nomination(
        session,
        nomination_id,
        action,
        comment=payload.comment,
        actor=actor,
    )


@router.post(
    "/{nomination_id}/submit",
    response_model=NominationDetail,
    summary="Submit or resubmit a nomination for review",
)
async def submit_nomination(
    nomination_id: uuid.UUID,
    payload: NominationTransitionInput,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(_create)],
) -> NominationDetail:
    return await _transition(
        session, nomination_id, NominationAction.SUBMITTED, payload, current_user
    )


@router.post(
    "/{nomination_id}/review",
    response_model=NominationDetail,
    summary="Start reviewing a submitted nomination",
)
async def start_nomination_review(
    nomination_id: uuid.UUID,
    payload: NominationTransitionInput,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(_review)],
) -> NominationDetail:
    return await _transition(
        session,
        nomination_id,
        NominationAction.REVIEW_STARTED,
        payload,
        current_user,
    )


@router.post(
    "/{nomination_id}/recommend",
    response_model=NominationDetail,
    summary="Recommend a reviewed nomination for final approval",
)
async def recommend_nomination(
    nomination_id: uuid.UUID,
    payload: NominationTransitionInput,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(_review)],
) -> NominationDetail:
    return await _transition(
        session, nomination_id, NominationAction.RECOMMENDED, payload, current_user
    )


@router.post(
    "/{nomination_id}/approve",
    response_model=NominationDetail,
    summary="Approve a recommended nomination and create its course assignment",
)
async def approve_nomination(
    nomination_id: uuid.UUID,
    payload: NominationTransitionInput,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(_approve)],
) -> NominationDetail:
    return await _transition(
        session, nomination_id, NominationAction.APPROVED, payload, current_user
    )


@router.post(
    "/{nomination_id}/reject",
    response_model=NominationDetail,
    summary="Reject a nomination with a mandatory decision comment",
)
async def reject_nomination(
    nomination_id: uuid.UUID,
    payload: NominationTransitionInput,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(_approve)],
) -> NominationDetail:
    return await _transition(
        session, nomination_id, NominationAction.REJECTED, payload, current_user
    )


@router.post(
    "/{nomination_id}/return",
    response_model=NominationDetail,
    summary="Return a nomination for correction with a mandatory comment",
)
async def return_nomination(
    nomination_id: uuid.UUID,
    payload: NominationTransitionInput,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(_review)],
) -> NominationDetail:
    return await _transition(
        session, nomination_id, NominationAction.RETURNED, payload, current_user
    )


@router.post(
    "/{nomination_id}/withdraw",
    response_model=NominationDetail,
    summary="Withdraw a nomination before a final decision",
)
async def withdraw_nomination(
    nomination_id: uuid.UUID,
    payload: NominationTransitionInput,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(_create)],
) -> NominationDetail:
    return await _transition(
        session, nomination_id, NominationAction.WITHDRAWN, payload, current_user
    )
