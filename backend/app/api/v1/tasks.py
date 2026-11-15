"""Background task status endpoints."""

from __future__ import annotations

from typing import Any

from celery.exceptions import CeleryError
from fastapi import APIRouter
from kombu.exceptions import KombuError

from app.api.deps import CurrentUser
from app.schemas.tasks import TaskStatusRead
from app.services.background import BackgroundDispatchError

router = APIRouter(prefix="/tasks", tags=["Background tasks"])


def _json_safe(value: Any) -> Any:
    if isinstance(value, (dict, list, str, int, float, bool)) or value is None:
        return value
    return str(value)


@router.get(
    "/{task_id}",
    response_model=TaskStatusRead,
    summary="Read the progress and result of a background job",
)
async def read_task(task_id: str, _: CurrentUser) -> TaskStatusRead:
    from app.worker import celery_app

    try:
        result = celery_app.AsyncResult(task_id)
        state = result.state
        ready = result.ready()
        successful = result.successful()
    except (CeleryError, KombuError, OSError) as exc:
        raise BackgroundDispatchError(
            "Task status is unavailable; the background worker store is unreachable."
        ) from exc

    return TaskStatusRead(
        task_id=task_id,
        status=state,
        ready=ready,
        successful=successful,
        result=_json_safe(result.result) if successful else None,
        error=str(result.result) if result.failed() else None,
    )


__all__ = ["router"]
