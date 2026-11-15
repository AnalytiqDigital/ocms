"""Authentication and session schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.schemas.user import UserRead


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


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
