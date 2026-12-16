"""Authentication and session schemas."""

from datetime import datetime
from typing import Literal

import re

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.schemas.user import UserRead


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr | None = None
    service_number: str | None = Field(default=None, min_length=3, max_length=50)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("service_number")
    @classmethod
    def normalize_service_number(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.split()).upper()
        if not re.fullmatch(r"[A-Z0-9][A-Z0-9/-]{2,49}", cleaned):
            raise ValueError(
                "Force Number may only contain letters, digits, slashes, and hyphens."
            )
        return cleaned

    @model_validator(mode="after")
    def require_one_login_identifier(self) -> "LoginRequest":
        if (self.email is None) == (self.service_number is None):
            raise ValueError("Provide either an email address or a Force Number.")
        return self


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    # Countdown basis for the UI; the server enforces the same window.
    idle_timeout_seconds: int = 0
    two_factor_enrollment_required: bool = False
    user: UserRead


class TwoFactorRequired(BaseModel):
    status: Literal["2fa_required"] = "2fa_required"
    challenge_token: str
    expires_in: int


class TwoFactorLoginRequest(BaseModel):
    challenge_token: str = Field(min_length=20, max_length=4096)
    code: str = Field(min_length=6, max_length=12)


class TwoFactorCodeRequest(BaseModel):
    code: str = Field(min_length=6, max_length=12)


class TwoFactorDisableRequest(BaseModel):
    password: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=6, max_length=12)


class TwoFactorSetupResponse(BaseModel):
    secret: str
    otpauth_uri: str
    qr_code: str


class SessionInfo(BaseModel):
    idle_timeout_seconds: int
    absolute_expires_at: datetime
    ip_binding: bool
    two_factor_enabled: bool
    two_factor_enrollment_required: bool
