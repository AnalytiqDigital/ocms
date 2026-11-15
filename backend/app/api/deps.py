"""FastAPI dependencies for database sessions, authentication, and permissions."""

import uuid
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.permissions import PermissionCode, RoleCode
from app.core.security import InvalidTokenError, decode_access_token
from app.core.session import SessionPolicyError, enforce_session_policy
from app.db.session import get_db
from app.models.rbac import Role
from app.models.user import User

_bearer_scheme = HTTPBearer(auto_error=False, description="Optional bearer access token.")
_settings = get_settings()

_UNAUTHENTICATED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Authentication is required.",
    headers={"WWW-Authenticate": "Bearer"},
)

# Endpoints an account may reach between proving its password and enrolling a
# second factor, so a privileged user can complete enrolment instead of being
# locked out by the policy they must satisfy.
_TWO_FACTOR_BOOTSTRAP_PATHS = frozenset(
    f"{_settings.api_v1_prefix}/auth/{suffix}"
    for suffix in (
        "me",
        "logout",
        "session",
        "session/refresh",
        "2fa/setup",
        "2fa/enable",
        "2fa/disable",
    )
)


def _route_path(request: Request) -> str:
    return request.url.path.rstrip("/") or "/"


async def get_current_user(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)] = None,
    session_cookie: Annotated[str | None, Cookie(alias=_settings.session_cookie_name)] = None,
) -> User:
    token = credentials.credentials if credentials else session_cookie
    if not token:
        raise _UNAUTHENTICATED

    try:
        payload = decode_access_token(token)
        user_id = uuid.UUID(str(payload["sub"]))
        enforce_session_policy(payload, request)
    except SessionPolicyError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=exc.message,
            headers={"WWW-Authenticate": "Bearer", "X-Session-Error": exc.code},
        ) from exc
    except (InvalidTokenError, ValueError, KeyError) as exc:
        raise _UNAUTHENTICATED from exc

    result = await session.execute(
        select(User)
        .where(User.id == user_id, User.deleted_at.is_(None))
        .options(selectinload(User.roles).selectinload(Role.permissions))
    )
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise _UNAUTHENTICATED

    required_roles = _settings.two_factor_required_role_codes
    if (
        required_roles
        and not user.two_factor_enabled
        and user.role_codes & required_roles
        and _route_path(request).rstrip("/") not in _TWO_FACTOR_BOOTSTRAP_PATHS
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Two-factor authentication enrolment is required for this account "
                "before continuing."
            ),
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_permissions(*required: PermissionCode):
    async def _permission_guard(current_user: CurrentUser) -> User:
        if RoleCode.SUPER_ADMIN.value in current_user.role_codes:
            return current_user
        missing = [code.value for code in required if not current_user.has_permission(code.value)]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return current_user

    return _permission_guard


def require_any_permission(*required: PermissionCode):
    async def _permission_guard(current_user: CurrentUser) -> User:
        if RoleCode.SUPER_ADMIN.value in current_user.role_codes:
            return current_user
        if any(current_user.has_permission(code.value) for code in required):
            return current_user
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to perform this action.",
        )

    return _permission_guard
