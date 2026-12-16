"""Authentication service: credential checks, session tokens, and login audit."""

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.permissions import RoleCode
from app.core.security import (
    create_access_token,
    create_challenge_token,
    verify_password_with_timing_guard,
)
from app.models.rbac import Role
from app.models.personnel import Officer
from app.models.user import User
from app.schemas.auth import TokenResponse
from app.schemas.user import UserRead
from app.services.audit import log_activity
from app.services.two_factor import enrollment_required, role_requires_two_factor


def _user_load_options():
    return selectinload(User.roles).selectinload(Role.permissions)


async def get_user_by_email(session: AsyncSession, email: str) -> User | None:
    result = await session.execute(
        select(User)
        .where(func.lower(User.email) == email.strip().lower(), User.deleted_at.is_(None))
        .options(_user_load_options())
    )
    return result.scalar_one_or_none()


async def authenticate_user(session: AsyncSession, email: str, password: str) -> User | None:
    """Verify credentials only.

    The login audit entry and ``last_login_at`` are written once the full flow
    (including the second factor) succeeds, so a failed TOTP attempt never looks
    like a completed sign-in.
    """
    user = await get_user_by_email(session, email)
    if user is None:
        verify_password_with_timing_guard(password, None)
        return None
    if not verify_password_with_timing_guard(password, user.password_hash):
        return None
    if not user.is_active:
        return None
    return user


async def authenticate_officer(
    session: AsyncSession, service_number: str, password: str
) -> User | None:
    """Authenticate an officer account using its Force Number and password."""
    user = await session.scalar(
        select(User)
        .where(
            func.upper(User.service_number) == service_number.strip().upper(),
            User.deleted_at.is_(None),
        )
        .options(_user_load_options())
    )
    if user is None:
        verify_password_with_timing_guard(password, None)
        return None
    if not verify_password_with_timing_guard(password, user.password_hash):
        return None
    if not user.is_active or RoleCode.OFFICER.value not in user.role_codes:
        return None
    linked_officer = await session.scalar(
        select(Officer.id).where(
            Officer.user_id == user.id,
            Officer.is_active.is_(True),
        )
    )
    return user if linked_officer is not None else None


async def record_login(
    session: AsyncSession, user: User, *, two_factor: bool = False
) -> None:
    user.last_login_at = datetime.now(UTC)
    suffix = " with two-factor authentication" if two_factor else ""
    log_activity(
        session,
        actor=user,
        action_type="auth.login",
        target_entity=f"User · {user.email}",
        description=f"{user.full_name} signed in to the system{suffix}.",
    )
    await session.commit()


def issue_token_response(
    user: User,
    *,
    ip: str = "",
    session_id: str | None = None,
    started_at: datetime | None = None,
) -> TokenResponse:
    settings = get_settings()
    token, _expires_at = create_access_token(
        user.id,
        sorted(user.role_codes),
        ip=ip,
        session_id=session_id,
        started_at=started_at,
    )
    return TokenResponse(
        access_token=token,
        expires_in=settings.access_token_expire_seconds,
        idle_timeout_seconds=settings.session_idle_timeout_seconds,
        two_factor_enrollment_required=enrollment_required(user),
        user=UserRead.model_validate(user),
    )


def issue_challenge(user: User, *, ip: str = "") -> tuple[str, int]:
    token, _expires_at = create_challenge_token(user.id, ip=ip)
    return token, get_settings().totp_challenge_expire_minutes * 60


def requires_two_factor(user: User) -> bool:
    return user.two_factor_enabled or role_requires_two_factor(user)


__all__ = [
    "authenticate_officer",
    "authenticate_user",
    "get_user_by_email",
    "issue_challenge",
    "issue_token_response",
    "record_login",
    "requires_two_factor",
]
