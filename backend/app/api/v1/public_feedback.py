"""Unauthenticated single-use feedback form for course participants."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.assessment import (
    PublicFeedbackForm,
    PublicFeedbackReceipt,
    PublicFeedbackSubmission,
)
from app.services.assessment import (
    get_public_feedback_form,
    submit_public_feedback,
)

router = APIRouter(prefix="/public/feedback", tags=["Public Feedback"])


@router.get(
    "/{token}",
    response_model=PublicFeedbackForm,
    summary="Load the questionnaire behind a single-use feedback token",
)
async def read_public_feedback(
    token: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> PublicFeedbackForm:
    return await get_public_feedback_form(session, token)


@router.post(
    "/{token}",
    response_model=PublicFeedbackReceipt,
    status_code=status.HTTP_201_CREATED,
    summary="Submit feedback once and consume the token",
)
async def submit_feedback(
    token: uuid.UUID,
    payload: PublicFeedbackSubmission,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> PublicFeedbackReceipt:
    return await submit_public_feedback(session, token, payload)
