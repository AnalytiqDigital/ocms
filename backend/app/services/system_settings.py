"""Settings persistence and SMTP test delivery."""

from __future__ import annotations

import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.feedback_defaults import (
    DEFAULT_FEEDBACK_INSTRUCTIONS,
    DEFAULT_FEEDBACK_QUESTIONS,
)
from app.models.settings import SystemSettings


@dataclass(frozen=True, slots=True)
class FeedbackDefaults:
    link_expire_hours: int
    instructions: str
    questions: list[dict[str, object]]


async def get_system_settings(session: AsyncSession) -> SystemSettings | None:
    return await session.get(SystemSettings, 1)


async def get_feedback_defaults(session: AsyncSession) -> FeedbackDefaults:
    row = await get_system_settings(session)
    if row is not None:
        return FeedbackDefaults(
            link_expire_hours=row.feedback_link_expire_hours,
            instructions=row.feedback_default_instructions,
            questions=[dict(question) for question in row.feedback_default_questions],
        )

    config = get_settings()
    return FeedbackDefaults(
        link_expire_hours=config.feedback_link_expire_hours,
        instructions=DEFAULT_FEEDBACK_INSTRUCTIONS,
        questions=[dict(question) for question in DEFAULT_FEEDBACK_QUESTIONS],
    )


def smtp_status(config: Settings) -> dict[str, object]:
    missing: list[str] = []
    if not config.smtp_host:
        missing.append("SMTP_HOST")
    if not config.smtp_from_email:
        missing.append("SMTP_FROM_EMAIL")
    if bool(config.smtp_username) != bool(config.smtp_password):
        if not config.smtp_username:
            missing.append("SMTP_USERNAME")
        if not config.smtp_password:
            missing.append("SMTP_PASSWORD")
    if (
        (config.smtp_username or config.smtp_password)
        and not config.smtp_use_tls
        and not config.smtp_use_ssl
    ):
        missing.append("SMTP_USE_TLS or SMTP_USE_SSL")

    return {
        "configured": not missing,
        "host": config.smtp_host,
        "port": config.smtp_port,
        "sender_email": config.smtp_from_email,
        "security": "SSL/TLS"
        if config.smtp_use_ssl
        else "STARTTLS"
        if config.smtp_use_tls
        else "Unencrypted",
        "missing_variables": missing,
    }


class SMTPNotConfiguredError(RuntimeError):
    """Raised when the environment does not contain a complete SMTP setup."""


def send_smtp_test_email(config: Settings, recipient: str) -> None:
    if (
        not config.smtp_host
        or not config.smtp_from_email
        or bool(config.smtp_username) != bool(config.smtp_password)
        or (
            (config.smtp_username or config.smtp_password)
            and not config.smtp_use_tls
            and not config.smtp_use_ssl
        )
    ):
        raise SMTPNotConfiguredError("SMTP settings are incomplete.")

    message = EmailMessage()
    message["Subject"] = "OCMS SMTP connection test"
    message["From"] = formataddr((config.smtp_from_name, str(config.smtp_from_email)))
    message["To"] = recipient
    message.set_content(
        "This test message confirms that the OCMS SMTP settings can send email."
    )

    if config.smtp_use_ssl:
        with smtplib.SMTP_SSL(
            config.smtp_host,
            config.smtp_port,
            timeout=config.smtp_timeout_seconds,
            context=ssl.create_default_context(),
        ) as client:
            _send_message(client, config, message)
    else:
        with smtplib.SMTP(
            config.smtp_host,
            config.smtp_port,
            timeout=config.smtp_timeout_seconds,
        ) as client:
            client.ehlo()
            if config.smtp_use_tls:
                client.starttls(context=ssl.create_default_context())
                client.ehlo()
            _send_message(client, config, message)


def _send_message(
    client: smtplib.SMTP | smtplib.SMTP_SSL,
    config: Settings,
    message: EmailMessage,
) -> None:
    if config.smtp_username and config.smtp_password:
        client.login(
            config.smtp_username,
            config.smtp_password.get_secret_value(),
        )
    client.send_message(message)
