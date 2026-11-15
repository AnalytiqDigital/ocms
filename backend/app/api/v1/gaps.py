"""Career-progression gap analysis, rulebook, and bulk nomination endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permissions
from app.core.permissions import PermissionCode
from app.db.session import get_db
from app.models.user import User
from app.schemas.gaps import (
    BulkNominationRequest,
    BulkNominationResponse,
    CareerRuleListResponse,
    CareerRuleReplace,
    GapAnalysisResponse,
    GapCourseListResponse,
)
from app.services.gaps import (
    GapFilters,
    analyze_gaps,
    bulk_nominate,
    list_gap_courses,
    list_progression_rules,
    replace_progression_rules,
)

router = APIRouter(prefix="/gaps", tags=["Career Gap Analysis"])

_read = require_permissions(PermissionCode.ELIGIBILITY_READ)
_manage_rules = require_permissions(PermissionCode.ELIGIBILITY_MANAGE)
_nominate = require_permissions(PermissionCode.NOMINATIONS_CREATE)


@router.get(
    "/analysis",
    response_model=GapAnalysisResponse,
    summary="List officers overdue for a mandatory rank course",
)
async def read_gap_analysis(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
    rank_id: uuid.UUID | None = None,
    course_id: uuid.UUID | None = None,
    corps_id: uuid.UUID | None = None,
    intake_number: Annotated[str | None, Query(max_length=50)] = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    min_months_overdue: Annotated[int, Query(ge=0, le=120)] = 0,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> GapAnalysisResponse:
    filters = GapFilters(
        rank_id=rank_id,
        course_id=course_id,
        corps_id=corps_id,
        intake_number=intake_number.strip() if intake_number else None,
        min_months_overdue=min_months_overdue,
        q=q.strip() if q else None,
    )
    return await analyze_gaps(
        session, filters, page=page, page_size=page_size
    )


@router.get(
    "/rules",
    response_model=CareerRuleListResponse,
    summary="Read the mandatory career-progression rulebook",
)
async def read_progression_rules(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
) -> CareerRuleListResponse:
    items = await list_progression_rules(session)
    return CareerRuleListResponse(items=items, total=len(items))


@router.put(
    "/rules",
    response_model=CareerRuleListResponse,
    summary="Replace the mandatory career-progression rulebook",
)
async def update_progression_rules(
    payload: CareerRuleReplace,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_manage_rules)],
) -> CareerRuleListResponse:
    items = await replace_progression_rules(session, payload, actor=actor)
    return CareerRuleListResponse(items=items, total=len(items))


@router.get(
    "/courses",
    response_model=GapCourseListResponse,
    summary="List courses available for rules or bulk nomination",
)
async def read_gap_courses(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
    scope: Annotated[Literal["nomination", "catalogue"], Query()] = "nomination",
) -> GapCourseListResponse:
    items = await list_gap_courses(session, scope=scope)
    return GapCourseListResponse(items=items, total=len(items))


@router.post(
    "/nominate",
    response_model=BulkNominationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add selected overdue officers to a course nomination pool",
)
async def bulk_nominate_officers(
    payload: BulkNominationRequest,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_nominate)],
) -> BulkNominationResponse:
    return await bulk_nominate(session, payload, actor=actor)
