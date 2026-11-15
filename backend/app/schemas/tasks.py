"""Schemas for asynchronous background task acceptance and status."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel


class TaskAccepted(BaseModel):
    task_id: str
    status: Literal["queued"] = "queued"
    status_url: str


class TaskStatusRead(BaseModel):
    task_id: str
    status: str
    ready: bool
    successful: bool
    result: Any | None = None
    error: str | None = None
