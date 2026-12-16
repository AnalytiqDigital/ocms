"""Organization, feedback defaults, and integration settings endpoints."""

from __future__ import annotations

import asyncio
import logging
import smtplib
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permissions
from app.core.config import Settings, get_settings
from app.core.feedback_defaults import (
    DEFAULT_FEEDBACK_INSTRUCTIONS,
    DEFAULT_FEEDBACK_QUESTIONS,
)
from app.core.permissions import PermissionCode
from app.db.session import get_db
from app.models.settings import SystemSettings
from app.models.user import User
from app.schemas.settings import (
    SMTPStatusRead,
    SMTPTestEmailInput,
    SMTPTestEmailResult,
    SystemSettingsRead,
    SystemSettingsUpdate,
)
from app.services.audit import log_activity
from app.services.system_settings import (
    SMTPNotConfiguredError,
    get_system_settings,
    send_smtp_test_email,
    smtp_status,
)

logger = logging.getLogger("ocms.settings")
router = APIRouter(prefix="/settings", tags=["Settings"])
_read = require_permissions(PermissionCode.SETTINGS_READ)
_manage = require_permissions(PermissionCode.SETTINGS_MANAGE)


def _settings_read(
    row: SystemSettings | None, config: Settings
) -> SystemSettingsRead:
    if row is None:
        return SystemSettingsRead(
            organization_name="Nigerian Army OCMS",
            contact_email=None,
            contact_phone=None,
            business_timezone=config.business_timezone,
            feedback_link_expire_hours=config.feedback_link_expire_hours,
            feedback_default_instructions=DEFAULT_FEEDBACK_INSTRUCTIONS,
            feedback_default_questions=[
                dict(question) for question in DEFAULT_FEEDBACK_QUESTIONS
            ],
            updated_at=None,
        )
    return SystemSettingsRead(
        organization_name=row.organization_name,
        contact_email=row.contact_email,
        contact_phone=row.contact_phone,
        business_timezone=config.business_timezone,
        feedback_link_expire_hours=row.feedback_link_expire_hours,
        feedback_default_instructions=row.feedback_default_instructions,
        feedback_default_questions=row.feedback_default_questions,
        updated_at=row.updated_at,
    )


@router.get("", response_model=SystemSettingsRead, summary="Read system settings")
async def read_settings(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
) -> SystemSettingsRead:
    row = await get_system_settings(session)
    return _settings_read(row, get_settings())


@router.put("", response_model=SystemSettingsRead, summary="Update system settings")
async def update_settings(
    payload: SystemSettingsUpdate,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_manage)],
) -> SystemSettingsRead:
    row = await get_system_settings(session)
    is_new = row is None
    if row is None:
        row = SystemSettings(id=1)
        session.add(row)

    questions = [
        question.model_dump(mode="json")
        for question in payload.feedback_default_questions
    ]
    updated_fields: list[str] = []
    if is_new or any(
        (
            row.organization_name != payload.organization_name,
            row.contact_email
            != (str(payload.contact_email) if payload.contact_email else None),
            row.contact_phone != payload.contact_phone,
        )
    ):
        updated_fields.append("organization profile")
    if (
        is_new
        or row.feedback_link_expire_hours != payload.feedback_link_expire_hours
    ):
        updated_fields.append("feedback link expiry")
    if is_new or any(
        (
            row.feedback_default_instructions
            != payload.feedback_default_instructions,
            row.feedback_default_questions != questions,
        )
    ):
        updated_fields.append("new-course feedback defaults")

    row.organization_name = payload.organization_name
    row.contact_email = str(payload.contact_email) if payload.contact_email else None
    row.contact_phone = payload.contact_phone
    row.feedback_link_expire_hours = payload.feedback_link_expire_hours
    row.feedback_default_instructions = payload.feedback_default_instructions
    row.feedback_default_questions = questions
    if updated_fields:
        log_activity(
            session,
            actor=actor,
            action_type="settings.updated",
            target_entity="System settings",
            description="Updated " + ", ".join(updated_fields) + ".",
        )
    await session.commit()
    await session.refresh(row)
    return _settings_read(row, get_settings())


@router.get(
    "/integrations/smtp",
    response_model=SMTPStatusRead,
    summary="Read SMTP configuration status without credentials",
)
async def read_smtp_status(
    _: Annotated[User, Depends(_read)],
) -> dict[str, object]:
    return smtp_status(get_settings())


@router.post(
    "/integrations/smtp/test",
    response_model=SMTPTestEmailResult,
    summary="Send a test email using deployment SMTP settings",
)
async def test_smtp(
    payload: SMTPTestEmailInput,
    _: Annotated[User, Depends(_manage)],
) -> SMTPTestEmailResult:
    config = get_settings()
    try:
        await asyncio.to_thread(
            send_smtp_test_email, config, str(payload.recipient)
        )
    except SMTPNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="SMTP is not fully configured in the deployment environment.",
        ) from exc
    except (OSError, smtplib.SMTPException) as exc:
        logger.exception("SMTP test email delivery failed.")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "SMTP test email could not be delivered. "
                "Check the deployment mail settings."
            ),
        ) from exc
    return SMTPTestEmailResult(message="Test email sent.")
