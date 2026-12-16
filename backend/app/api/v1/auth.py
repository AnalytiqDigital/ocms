"""Authentication, session, and second-factor endpoints."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser
from app.core.config import get_settings
from app.core.security import InvalidTokenError, decode_access_token, decode_challenge_token
from app.core.session import (
    SessionPolicyError,
    claim_time,
    enforce_token_address,
    resolve_client_ip,
    session_absolute_deadline,
)
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    SessionInfo,
    TokenResponse,
    TwoFactorCodeRequest,
    TwoFactorDisableRequest,
    TwoFactorLoginRequest,
    TwoFactorRequired,
    TwoFactorSetupResponse,
)
from app.schemas.user import UserRead
from app.services import two_factor as two_factor_service
from app.services.auth import (
    authenticate_officer,
    authenticate_user,
    issue_challenge,
    issue_token_response,
    record_login,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])
_settings = get_settings()

_INVALID_CREDENTIALS = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Invalid email or password.",
    headers={"WWW-Authenticate": "Bearer"},
)
_INVALID_CODE = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="That authentication code is not valid.",
    headers={"WWW-Authenticate": "Bearer"},
)


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=_settings.session_cookie_name,
        value=token,
        max_age=_settings.session_idle_timeout_seconds,
        httponly=True,
        secure=_settings.secure_session_cookie,
        samesite=_settings.session_cookie_samesite,
        path="/",
    )


def _clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=_settings.session_cookie_name,
        path="/",
        secure=_settings.secure_session_cookie,
        httponly=True,
        samesite=_settings.session_cookie_samesite,
    )


def _request_token(request: Request) -> str | None:
    authorization = request.headers.get("authorization")
    if authorization and authorization.lower().startswith("bearer "):
        return authorization.split(" ", 1)[1].strip()
    return request.cookies.get(_settings.session_cookie_name)


def _token_payload(request: Request) -> dict[str, object]:
    token = _request_token(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        return decode_access_token(token)
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def _two_factor_exception(
    exc: two_factor_service.TwoFactorError, status_code: int
) -> HTTPException:
    return HTTPException(status_code=status_code, detail=str(exc))


@router.post(
    "/login",
    response_model=TokenResponse | TwoFactorRequired,
    summary="Exchange credentials for a session or a two-factor challenge",
    responses={
        401: {"description": "Invalid credentials or inactive account"},
        403: {"description": "Account is not permitted to sign in"},
    },
)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse | TwoFactorRequired:
    if payload.service_number is not None:
        user = await authenticate_officer(
            session, payload.service_number, payload.password
        )
    else:
        assert payload.email is not None
        user = await authenticate_user(
            session, str(payload.email), payload.password
        )
    if user is None:
        raise _INVALID_CREDENTIALS

    client_ip = resolve_client_ip(request)
    if user.two_factor_enabled:
        # Do not leave a previous session cookie in place while the second
        # factor is outstanding.
        _clear_session_cookie(response)
        challenge_token, expires_in = issue_challenge(user, ip=client_ip)
        return TwoFactorRequired(challenge_token=challenge_token, expires_in=expires_in)

    await record_login(session, user)
    token_response = issue_token_response(user, ip=client_ip)
    _set_session_cookie(response, token_response.access_token)
    return token_response


@router.post(
    "/login/2fa",
    response_model=TokenResponse,
    summary="Complete a sign-in with the authenticator code",
    responses={401: {"description": "The challenge expired or the code is invalid"}},
)
async def login_two_factor(
    payload: TwoFactorLoginRequest,
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse:
    try:
        challenge = decode_challenge_token(payload.challenge_token)
        enforce_token_address(challenge, request)
    except (InvalidTokenError, SessionPolicyError) as exc:
        detail = exc.message if isinstance(exc, SessionPolicyError) else str(exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail or "The verification window has closed. Sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = await session.get(User, _challenge_subject(challenge))
    if user is None or not user.is_active or user.deleted_at is not None:
        raise _INVALID_CREDENTIALS

    try:
        await two_factor_service.verify_login_code(session, user, payload.code)
    except two_factor_service.TwoFactorVerificationError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    await record_login(session, user, two_factor=True)
    token_response = issue_token_response(user, ip=resolve_client_ip(request))
    _set_session_cookie(response, token_response.access_token)
    return token_response


def _challenge_subject(challenge: dict[str, object]) -> uuid.UUID:
    try:
        return uuid.UUID(str(challenge["sub"]))
    except (KeyError, ValueError) as exc:
        raise _INVALID_CODE from exc


@router.get("/me", response_model=UserRead, summary="Get the current session user")
async def read_current_user(current_user: CurrentUser) -> UserRead:
    return UserRead.model_validate(current_user)


@router.get(
    "/session",
    response_model=SessionInfo,
    summary="Describe the current session's security policy",
)
async def read_session_info(
    request: Request, current_user: CurrentUser
) -> SessionInfo:
    payload = _token_payload(request)
    return SessionInfo(
        idle_timeout_seconds=_settings.session_idle_timeout_seconds,
        absolute_expires_at=session_absolute_deadline(payload),
        ip_binding=_settings.session_ip_binding,
        two_factor_enabled=current_user.two_factor_enabled,
        two_factor_enrollment_required=two_factor_service.enrollment_required(current_user),
    )


@router.post(
    "/session/refresh",
    response_model=TokenResponse,
    summary="Extend an active session without re-authenticating",
    responses={401: {"description": "The session can no longer be extended"}},
)
async def refresh_session(
    request: Request,
    response: Response,
    current_user: CurrentUser,
) -> TokenResponse:
    payload = _token_payload(request)
    deadline = session_absolute_deadline(payload)
    if datetime.now(UTC) >= deadline - timedelta(minutes=1):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="This session has reached its maximum lifetime. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer", "X-Session-Error": "session_absolute_expired"},
        )

    token_response = issue_token_response(
        current_user,
        ip=resolve_client_ip(request),
        session_id=str(payload.get("sid") or "") or None,
        started_at=claim_time(payload, "sst"),
    )
    _set_session_cookie(response, token_response.access_token)
    return token_response


@router.post(
    "/2fa/setup",
    response_model=TwoFactorSetupResponse,
    summary="Begin TOTP enrolment and return the authenticator QR code",
    responses={409: {"description": "Two-factor authentication is already enabled"}},
)
async def start_two_factor_setup(
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> TwoFactorSetupResponse:
    try:
        enrollment = await two_factor_service.begin_enrollment(session, current_user)
    except two_factor_service.TwoFactorConflict as exc:
        raise _two_factor_exception(exc, status.HTTP_409_CONFLICT) from exc
    return TwoFactorSetupResponse(
        secret=enrollment.secret,
        otpauth_uri=enrollment.otpauth_uri,
        qr_code=enrollment.qr_code,
    )


@router.post(
    "/2fa/enable",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Confirm the authenticator code and activate two-factor authentication",
    responses={400: {"description": "The code is not valid"}, 409: {"description": "Conflict"}},
)
async def enable_two_factor(
    payload: TwoFactorCodeRequest,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    try:
        await two_factor_service.confirm_enrollment(
            session, current_user, payload.code, actor=current_user
        )
    except two_factor_service.TwoFactorVerificationError as exc:
        raise _two_factor_exception(exc, status.HTTP_400_BAD_REQUEST) from exc
    except two_factor_service.TwoFactorConflict as exc:
        raise _two_factor_exception(exc, status.HTTP_409_CONFLICT) from exc


@router.post(
    "/2fa/disable",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Disable two-factor authentication for the current account",
    responses={400: {"description": "The password or code is not valid"}},
)
async def disable_two_factor(
    payload: TwoFactorDisableRequest,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    try:
        await two_factor_service.disable(
            session,
            current_user,
            password=payload.password,
            code=payload.code,
            actor=current_user,
        )
    except two_factor_service.TwoFactorVerificationError as exc:
        raise _two_factor_exception(exc, status.HTTP_400_BAD_REQUEST) from exc
    except two_factor_service.TwoFactorConflict as exc:
        raise _two_factor_exception(exc, status.HTTP_409_CONFLICT) from exc


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="End the browser session",
)
async def logout(response: Response) -> None:
    _clear_session_cookie(response)
