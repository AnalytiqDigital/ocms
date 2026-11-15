"""Two-factor authentication service: enrolment, verification, and recovery."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import verify_password
from app.core.totp import (
    TotpError,
    TotpReplayError,
    decrypt_secret,
    encrypt_secret,
    generate_secret,
    provisioning_uri,
    qr_code_data_uri,
    verify_code,
)
from app.models.user import User
from app.services.audit import log_activity


class TwoFactorError(Exception):
    """Base class for second-factor workflow errors."""


class TwoFactorConflict(TwoFactorError):
    pass


class TwoFactorVerificationError(TwoFactorError):
    pass


@dataclass(frozen=True, slots=True)
class EnrollmentStart:
    secret: str
    otpauth_uri: str
    qr_code: str


def role_requires_two_factor(user: User) -> bool:
    required = get_settings().two_factor_required_role_codes
    return bool(required) and bool(user.role_codes & required)


def enrollment_required(user: User) -> bool:
    return role_requires_two_factor(user) and not user.two_factor_enabled


async def begin_enrollment(session: AsyncSession, user: User) -> EnrollmentStart:
    if user.two_factor_enabled:
        raise TwoFactorConflict(
            "Two-factor authentication is already enabled. Disable it before enrolling again."
        )
    secret = generate_secret()
    user.totp_secret = encrypt_secret(secret)
    user.totp_enabled_at = None
    user.totp_last_counter = None
    await session.commit()

    uri = provisioning_uri(secret, user.email)
    return EnrollmentStart(secret=secret, otpauth_uri=uri, qr_code=qr_code_data_uri(uri))


async def confirm_enrollment(
    session: AsyncSession, user: User, code: str, *, actor: User | None = None
) -> None:
    if user.two_factor_enabled:
        raise TwoFactorConflict("Two-factor authentication is already enabled.")
    if not user.totp_secret:
        raise TwoFactorConflict("Start the enrolment before confirming a code.")

    secret = decrypt_secret(user.totp_secret)
    try:
        counter = verify_code(secret, code)
    except (TotpError, TotpReplayError) as exc:
        raise TwoFactorVerificationError(str(exc)) from exc

    user.totp_enabled_at = datetime.now(UTC)
    user.totp_last_counter = counter
    if actor is not None:
        log_activity(
            session,
            actor=actor,
            action_type="auth.2fa_enabled",
            target_entity=f"User · {user.email}",
            description=(
                f"{actor.full_name} enabled TOTP two-factor authentication on "
                f"their account ({user.email})."
            ),
        )
    await session.commit()


async def verify_login_code(session: AsyncSession, user: User, code: str) -> None:
    if not user.two_factor_enabled or not user.totp_secret:
        raise TwoFactorVerificationError("Two-factor authentication is not enrolled.")
    secret = decrypt_secret(user.totp_secret)
    try:
        counter = verify_code(secret, code, last_used_counter=user.totp_last_counter)
    except (TotpError, TotpReplayError) as exc:
        raise TwoFactorVerificationError(str(exc)) from exc
    user.totp_last_counter = counter


async def disable(
    session: AsyncSession,
    user: User,
    *,
    password: str,
    code: str,
    actor: User | None = None,
) -> None:
    if role_requires_two_factor(user):
        raise TwoFactorConflict(
            "Two-factor authentication is required for this role and cannot be disabled."
        )
    if not user.two_factor_enabled or not user.totp_secret:
        raise TwoFactorConflict("Two-factor authentication is not enabled.")
    if not verify_password(password, user.password_hash):
        raise TwoFactorVerificationError("The password is not correct.")

    secret = decrypt_secret(user.totp_secret)
    try:
        verify_code(secret, code, last_used_counter=user.totp_last_counter)
    except (TotpError, TotpReplayError) as exc:
        raise TwoFactorVerificationError(str(exc)) from exc

    user.totp_secret = None
    user.totp_enabled_at = None
    user.totp_last_counter = None
    if actor is not None:
        log_activity(
            session,
            actor=actor,
            action_type="auth.2fa_disabled",
            target_entity=f"User · {user.email}",
            description=(
                f"{actor.full_name} disabled TOTP two-factor authentication on "
                f"their account ({user.email})."
            ),
        )
    await session.commit()


async def reset_for_user(
    session: AsyncSession, target: User, *, actor: User | None = None
) -> None:
    """Administrative recovery when an authenticator device is lost."""
    target.totp_secret = None
    target.totp_enabled_at = None
    target.totp_last_counter = None
    if actor is not None:
        log_activity(
            session,
            actor=actor,
            action_type="auth.2fa_reset",
            target_entity=f"User · {target.email}",
            description=(
                f"{actor.full_name} reset two-factor authentication for "
                f"{target.full_name} ({target.email})."
            ),
        )
    await session.commit()


__all__ = [
    "EnrollmentStart",
    "TwoFactorConflict",
    "TwoFactorError",
    "TwoFactorVerificationError",
    "begin_enrollment",
    "confirm_enrollment",
    "disable",
    "enrollment_required",
    "reset_for_user",
    "role_requires_two_factor",
    "verify_login_code",
]
