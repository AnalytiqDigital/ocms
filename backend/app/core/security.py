"""Password hashing and JSON Web Token primitives."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings

JWT_ISSUER = "ocms-api"
_SESSION_PURPOSE = "access"
_CHALLENGE_PURPOSE = "2fa"
_DUMMY_PASSWORD = "ocms-timing-equalisation-placeholder"

_password_hasher = PasswordHash.recommended()
_DUMMY_HASH = _password_hasher.hash(_DUMMY_PASSWORD)


class InvalidTokenError(Exception):
    """Raised when a token is malformed, expired, or not an access token."""


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(password, password_hash)
    except (ValueError, TypeError):
        return False


def verify_password_with_timing_guard(password: str, password_hash: str | None) -> bool:
    """Verify against a dummy hash when the account is absent to reduce user enumeration."""
    if password_hash is None:
        _password_hasher.verify(password, _DUMMY_HASH)
        return False
    return verify_password(password, password_hash)


def create_access_token(
    subject: UUID,
    role_codes: Sequence[str],
    *,
    expires_delta: timedelta | None = None,
    ip: str = "",
    session_id: str | None = None,
    started_at: datetime | None = None,
    issued_at: datetime | None = None,
) -> tuple[str, datetime]:
    settings = get_settings()
    now = issued_at or datetime.now(UTC)
    expires_at = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.access_token_expire_minutes)
    )
    payload = {
        "sub": str(subject),
        "type": _SESSION_PURPOSE,
        "roles": list(role_codes),
        "iss": JWT_ISSUER,
        "iat": now,
        "exp": expires_at,
        # The session is pinned to the address and the client that created it;
        # `sst` anchors the absolute lifetime, `iat` the idle window.
        "sid": session_id or str(uuid4()),
        # PyJWT only coerces exp/iat/nbf, so encode this anchor explicitly.
        "sst": int((started_at or now).timestamp()),
        "ip": ip,
        "jti": str(uuid4()),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, expires_at


def decode_access_token(token: str) -> dict[str, object]:
    return _decode(token, _SESSION_PURPOSE, "Invalid or expired session token.")


def create_challenge_token(subject: UUID, *, ip: str = "") -> tuple[str, datetime]:
    """Short-lived proof that the password step succeeded, pending the TOTP code."""
    settings = get_settings()
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.totp_challenge_expire_minutes)
    payload = {
        "sub": str(subject),
        "type": _CHALLENGE_PURPOSE,
        "iss": JWT_ISSUER,
        "iat": now,
        "exp": expires_at,
        "ip": ip,
        "jti": str(uuid4()),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, expires_at


def decode_challenge_token(token: str) -> dict[str, object]:
    return _decode(
        token, _CHALLENGE_PURPOSE, "The verification window has closed. Sign in again."
    )


def _decode(token: str, purpose: str, error_message: str) -> dict[str, object]:
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            issuer=JWT_ISSUER,
            options={"require": ["exp", "iat", "sub", "jti", "type"]},
        )
    except jwt.PyJWTError as exc:
        raise InvalidTokenError(error_message) from exc

    if payload.get("type") != purpose:
        raise InvalidTokenError(error_message)
    return payload
