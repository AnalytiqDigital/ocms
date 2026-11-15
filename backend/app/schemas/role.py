"""Role response schemas."""

import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, computed_field, field_validator


class PermissionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    group_name: str
    description: str

    @field_validator("description", mode="before")
    @classmethod
    def default_description(cls, value: Any) -> str:
        return value or ""


class RoleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str
    is_system: bool
    permissions: list[PermissionRead]

    @computed_field
    @property
    def permission_codes(self) -> list[str]:
        return sorted(permission.code for permission in self.permissions)
