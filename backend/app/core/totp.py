"""TOTP second factor: secret handling, QR provisioning, and code verification.

Secrets are encrypted at rest with Fernet. When ``TOTP_ENCRYPTION_KEY`` is not
configured the key is derived from ``JWT_SECRET_KEY`` so a deployment that
already protects its signing key does not need a second secret; rotating the
JWT key invalidates enrolled authenticators, which is the safe failure mode.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import io
from datetime import UTC, datetime

import pyotp
import qrcode
import qrcode.image.svg
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings

TOTP_DIGITS = 6
TOTP_INTERVAL_SECONDS = 30
# Accept the neighbouring step to tolerate clock drift, never more.
TOTP_VALID_WINDOW = 1


class TotpError(Exception):
    """Base class for second-factor failures."""


class TotpSecretError(TotpError):
    """Raised when a stored secret cannot be read or decrypted."""


class TotpReplayError(TotpError):
    """Raised when an already-used code is presented again."""


def _fernet() -> Fernet:
    settings = get_settings()
    configured = settings.totp_encryption_key
    if configured:
        key = configured.encode("utf-8")
    else:
        digest = hashlib.sha256(settings.jwt_secret_key.encode("utf-8")).digest()
        key = base64.urlsafe_b64encode(digest)
    try:
        return Fernet(key)
    except (ValueError, TypeError) as exc:
        raise TotpSecretError("The TOTP encryption key is not a valid Fernet key.") from exc


def generate_secret() -> str:
    return pyotp.random_base32()


def encrypt_secret(secret: str) -> str:
    return _fernet().encrypt(secret.encode("utf-8")).decode("ascii")


def decrypt_secret(ciphertext: str) -> str:
    try:
        return _fernet().decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError, TypeError) as exc:
        raise TotpSecretError("The stored authenticator secret cannot be read.") from exc


def provisioning_uri(secret: str, account_name: str) -> str:
    return pyotp.TOTP(
        secret, digits=TOTP_DIGITS, interval=TOTP_INTERVAL_SECONDS
    ).provisioning_uri(name=account_name, issuer_name=get_settings().totp_issuer)


def qr_code_data_uri(uri: str) -> str:
    """Render the provisioning URI as an inline SVG data URI for <img src>."""
    image = qrcode.make(
        uri,
        image_factory=qrcode.image.svg.SvgPathImage,
        box_size=10,
        border=2,
    )
    buffer = io.BytesIO()
    image.save(buffer)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def current_counter(now: datetime | None = None) -> int:
    moment = now or datetime.now(UTC)
    return int(moment.timestamp()) // TOTP_INTERVAL_SECONDS


def verify_code(
    secret: str,
    code: str,
    *,
    last_used_counter: int | None = None,
    now: datetime | None = None,
) -> int:
    """Return the matching time step, or raise ``TotpError``.

    A successful code may only be used once: presenting the same step again is
    rejected so a captured code cannot be replayed inside its validity window.
    """
    normalized = code.strip().replace(" ", "")
    if len(normalized) != TOTP_DIGITS or not normalized.isdigit():
        raise TotpError("Enter the six-digit code from your authenticator app.")

    totp = pyotp.TOTP(secret, digits=TOTP_DIGITS, interval=TOTP_INTERVAL_SECONDS)
    base_counter = current_counter(now)
    for offset in range(-TOTP_VALID_WINDOW, TOTP_VALID_WINDOW + 1):
        counter = base_counter + offset
        expected = totp.at(counter * TOTP_INTERVAL_SECONDS)
        if not hmac.compare_digest(expected, normalized):
            continue
        if last_used_counter is not None and counter <= last_used_counter:
            raise TotpReplayError("That code has already been used. Wait for the next one.")
        return counter

    raise TotpError("That authentication code is not valid.")


__all__ = [
    "TOTP_DIGITS",
    "TOTP_INTERVAL_SECONDS",
    "TOTP_VALID_WINDOW",
    "TotpError",
    "TotpReplayError",
    "TotpSecretError",
    "current_counter",
    "decrypt_secret",
    "encrypt_secret",
    "generate_secret",
    "provisioning_uri",
    "qr_code_data_uri",
    "verify_code",
]
