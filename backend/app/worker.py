"""Celery application for background processing.

Run the worker and the scheduler from the ``backend`` directory:

    celery -A app.worker.celery_app worker --loglevel=INFO
    celery -A app.worker.celery_app beat --loglevel=INFO

The broker and result store are Redis. Task payloads are JSON, and ``datetime``
values are serialised to ISO-8601 strings by the job functions.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any

from celery import Celery
from celery.schedules import crontab
from sqlalchemy.exc import OperationalError

from app.core.config import get_settings
from app.services import jobs

logger = logging.getLogger("ocms.worker")

settings = get_settings()

celery_app = Celery(
    "ocms",
    broker=settings.broker_url,
    backend=settings.result_backend_url,
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone=settings.business_timezone,
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    worker_concurrency=settings.celery_worker_concurrency,
    broker_connection_retry_on_startup=True,
    task_always_eager=settings.celery_task_always_eager,
    task_eager_propagates=settings.celery_task_eager_propagates,
    result_expires=60 * 60 * 24,
    beat_schedule={
        "ensure-audit-partitions": {
            "task": jobs.TASK_ENSURE_AUDIT_PARTITIONS,
            "schedule": crontab(hour=2, minute=15, day_of_week="mon"),
        }
    },
)


def _optional_uuid(value: str | None) -> uuid.UUID | None:
    return uuid.UUID(value) if value else None


@celery_app.task(
    name=jobs.TASK_RECALCULATE_COURSE,
    bind=True,
    autoretry_for=(OperationalError,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def recalculate_course_eligibility_task(
    self: Any, course_id: str, actor_id: str | None = None
) -> dict[str, Any]:
    return asyncio.run(
        jobs.recalculate_course_eligibility(
            uuid.UUID(course_id), _optional_uuid(actor_id)
        )
    )


@celery_app.task(
    name=jobs.TASK_RECALCULATE_ALL,
    bind=True,
    autoretry_for=(OperationalError,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 2},
)
def recalculate_all_eligibility_task(
    self: Any, actor_id: str | None = None
) -> dict[str, Any]:
    return asyncio.run(
        jobs.recalculate_all_course_eligibility(_optional_uuid(actor_id))
    )


@celery_app.task(
    name=jobs.TASK_IMPORT_OFFICERS,
    bind=True,
    autoretry_for=(OperationalError,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 2},
)
def import_officers_task(self: Any, csv_text: str) -> dict[str, Any]:
    return asyncio.run(jobs.import_officers(csv_text))


@celery_app.task(
    name=jobs.TASK_ENSURE_AUDIT_PARTITIONS,
    bind=True,
    autoretry_for=(OperationalError,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def ensure_audit_partitions_task(self: Any, months_ahead: int | None = None) -> dict[str, Any]:
    return asyncio.run(jobs.ensure_audit_partition_set(months_ahead=months_ahead))


__all__ = [
    "celery_app",
    "ensure_audit_partitions_task",
    "import_officers_task",
    "recalculate_all_eligibility_task",
    "recalculate_course_eligibility_task",
]
