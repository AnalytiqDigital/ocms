"""Session policy: client address resolution and token lifetime enforcement.

Access tokens carry three session claims:

* ``sid`` — a session identifier that survives refreshes;
* ``sst`` — when the session started (anchors the absolute lifetime);
* ``ip``  — the client address the session is bound to.

``iat`` is re-stamped by ``/auth/session/refresh`` and anchors the idle window,
so an active user keeps their session while an abandoned browser loses it.
"""

from __future__ import annotations

import hmac
import ipaddress
from datetime import UTC, datetime, timedelta

from fastapi import Request

from app.core.config import get_settings

UNKNOWN_ADDRESS = "unknown"


class SessionPolicyError(Exception):
    """A session-level policy violation that invalidates the token."""

    def __init__(self, message: str, *, code: str) -> None:
        super().__init__(message)
        self.message = message
        self.code = code


def normalize_address(value: str) -> str:
    raw = value.strip()
    if not raw:
        return UNKNOWN_ADDRESS
    if raw.startswith("["):  # bracketed IPv6, optionally with a port
        raw = raw[1 : raw.index("]")]
    elif raw.count(":") == 1 and "." in raw:  # IPv4 with a port
        raw = raw.split(":", 1)[0]
    try:
        address = ipaddress.ip_address(raw)
    except ValueError:
        return raw
    mapped = getattr(address, "ipv4_mapped", None)
    return str(mapped) if mapped is not None else str(address)


def resolve_client_ip(request: Request) -> str:
    """Return the address the session is bound to.

    ``X-Forwarded-For`` is only honoured when the deployment opts in, because a
    client can send that header freely unless a trusted proxy overwrites it.
    """
    settings = get_settings()
    if settings.trust_forwarded_for:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            first = forwarded.split(",", 1)[0].strip()
            if first:
                return normalize_address(first)
    client = request.client
    return normalize_address(client.host) if client and client.host else UNKNOWN_ADDRESS


def _claim_time(payload: dict[str, object], claim: str) -> datetime:
    value = payload.get(claim)
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if isinstance(value, int | float):
        return datetime.fromtimestamp(float(value), UTC)
    return datetime.now(UTC)


def claim_time(payload: dict[str, object], claim: str) -> datetime:
    """Public accessor for a numeric-or-datetime JWT claim."""
    return _claim_time(payload, claim)


def enforce_token_address(payload: dict[str, object], request: Request) -> None:
    if not get_settings().session_ip_binding:
        return
    bound = normalize_address(str(payload.get("ip") or ""))
    actual = resolve_client_ip(request)
    if bound == UNKNOWN_ADDRESS or not hmac.compare_digest(bound, actual):
        raise SessionPolicyError(
            "This session is bound to a different network address. Please sign in again.",
            code="session_ip_mismatch",
        )


def enforce_session_policy(payload: dict[str, object], request: Request) -> None:
    settings = get_settings()
    now = datetime.now(UTC)

    started_at = _claim_time(payload, "sst")
    if now >= started_at + timedelta(minutes=settings.session_absolute_timeout_minutes):
        raise SessionPolicyError(
            "This session has reached its maximum lifetime. Please sign in again.",
            code="session_absolute_expired",
        )

    issued_at = _claim_time(payload, "iat")
    if now >= issued_at + timedelta(minutes=settings.session_idle_timeout_minutes):
        raise SessionPolicyError(
            "Your session expired after a period of inactivity. Please sign in again.",
            code="session_idle_expired",
        )

    enforce_token_address(payload, request)


def session_absolute_deadline(payload: dict[str, object]) -> datetime:
    return _claim_time(payload, "sst") + timedelta(
        minutes=get_settings().session_absolute_timeout_minutes
    )


__all__ = [
    "UNKNOWN_ADDRESS",
    "SessionPolicyError",
    "claim_time",
    "enforce_session_policy",
    "enforce_token_address",
    "normalize_address",
    "resolve_client_ip",
    "session_absolute_deadline",
]
