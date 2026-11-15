"""Dispatch helpers for endpoints that can hand work to a Celery worker."""

from __future__ import annotations

from celery.exceptions import CeleryError
from kombu.exceptions import KombuError


class BackgroundDispatchError(Exception):
    """The broker is unreachable or refused the job."""


def dispatch_task(task_name: str, *args: object) -> str:
    """Queue a registered task and return its id.

    ``apply_async`` is used instead of ``send_task`` so a worker running with
    ``task_always_eager`` (tests, local demos) executes the job inline and still
    returns a result id.
    """
    from app.worker import celery_app

    task = celery_app.tasks.get(task_name)
    try:
        if task is not None:
            result = task.apply_async(args=list(args))
        else:
            result = celery_app.send_task(task_name, args=list(args))
    except (CeleryError, KombuError, OSError) as exc:
        raise BackgroundDispatchError(
            "Background processing is unavailable right now. "
            "Retry shortly or use the synchronous action."
        ) from exc
    return str(result.id)


__all__ = ["BackgroundDispatchError", "dispatch_task"]
