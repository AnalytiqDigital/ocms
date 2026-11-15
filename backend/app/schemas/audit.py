"""System activity audit log schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID | None
    actor_name: str
    actor_role: str
    action_type: str
    target_entity: str
    description: str
    timestamp: datetime


class AuditLogListResponse(BaseModel):
    items: list[AuditLogRead]
    total: int
    page: int
    page_size: int
    pages: int


class AuditActionTypeRead(BaseModel):
    action_type: str
    count: int


__all__ = ["AuditActionTypeRead", "AuditLogListResponse", "AuditLogRead"]
