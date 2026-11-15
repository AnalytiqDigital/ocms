"""User account schemas for authentication and administration."""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    computed_field,
    field_validator,
)

from app.schemas.role import RoleRead

SERVICE_NUMBER_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9/-]{2,49}$")
MIN_PASSWORD_LENGTH = 10


def _clean_text(value: str) -> str:
    return " ".join(value.split())


def _blank_to_none(value: object) -> object:
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned or None
    return value


def validate_password_strength(value: str) -> str:
    if len(value) < MIN_PASSWORD_LENGTH:
        raise ValueError(
            f"Passwords must be at least {MIN_PASSWORD_LENGTH} characters long."
        )
    if not any(character.isalpha() for character in value):
        raise ValueError("Passwords must include at least one letter.")
    if not any(character.isdigit() for character in value):
        raise ValueError("Passwords must include at least one number.")
    return value


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    first_name: str
    last_name: str
    rank: str | None
    service_number: str | None
    phone: str | None
    is_active: bool
    last_login_at: datetime | None
    two_factor_enabled: bool = False
    created_at: datetime
    roles: list[RoleRead]

    @computed_field
    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    @computed_field
    @property
    def permissions(self) -> list[str]:
        return sorted({permission.code for role in self.roles for permission in role.permissions})

    @field_validator("phone", "rank", "service_number", mode="before")
    @classmethod
    def empty_string_to_none(cls, value: Any) -> Any:
        return None if value == "" else value


class UserListResponse(BaseModel):
    items: list[UserRead]
    total: int
    page: int
    page_size: int
    pages: int


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=128)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    rank: str | None = Field(default=None, max_length=60)
    service_number: str | None = Field(default=None, max_length=50)
    phone: str | None = Field(default=None, max_length=30)
    role_ids: list[uuid.UUID] = Field(min_length=1, max_length=20)

    @field_validator("password")
    @classmethod
    def strong_password(cls, value: str) -> str:
        return validate_password_strength(value)

    @field_validator("first_name", "last_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return _clean_text(value)

    @field_validator("rank", "phone", "service_number", mode="before")
    @classmethod
    def empty_to_none(cls, value: object) -> object:
        return _blank_to_none(value)

    @field_validator("service_number")
    @classmethod
    def normalize_service_number(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = _clean_text(value).upper()
        if not SERVICE_NUMBER_PATTERN.fullmatch(cleaned):
            raise ValueError(
                "Service number may only contain letters, digits, slashes, and hyphens."
            )
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class UserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr | None = None
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    rank: str | None = Field(default=None, max_length=60)
    service_number: str | None = Field(default=None, max_length=50)
    phone: str | None = Field(default=None, max_length=30)
    is_active: bool | None = None
    role_ids: list[uuid.UUID] | None = Field(default=None, min_length=1, max_length=20)

    @field_validator("first_name", "last_name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        return _clean_text(value) if value is not None else None

    @field_validator("rank", "phone", "service_number", mode="before")
    @classmethod
    def empty_to_none(cls, value: object) -> object:
        return _blank_to_none(value)

    @field_validator("service_number")
    @classmethod
    def normalize_service_number(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = _clean_text(value).upper()
        if not SERVICE_NUMBER_PATTERN.fullmatch(cleaned):
            raise ValueError(
                "Service number may only contain letters, digits, slashes, and hyphens."
            )
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr | None) -> str | None:
        return str(value).strip().lower() if value else None


class PasswordReset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=128)

    @field_validator("new_password")
    @classmethod
    def strong_password(cls, value: str) -> str:
        return validate_password_strength(value)
