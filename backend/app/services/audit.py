"""System activity audit trail: write helper and reporting queries."""

from __future__ import annotations

import csv
import io
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog
from app.models.user import User


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def actor_role_label(actor: User | None) -> str:
    if actor is None:
        return "System"
    labels = sorted(role.name for role in actor.roles)
    return ", ".join(labels) if labels else "No role assigned"


def log_activity(
    session: AsyncSession,
    *,
    actor: User | None,
    action_type: str,
    target_entity: str,
    description: str,
    timestamp: datetime | None = None,
) -> AuditLog:
    """Queue an audit entry in the caller's transaction.

    The entry is committed together with the business change, so a failed
    operation never leaves an orphaned trail and a successful one always does.
    """
    entry = AuditLog(
        user_id=actor.id if actor is not None else None,
        actor_name=actor.full_name if actor is not None else "System",
        actor_role=actor_role_label(actor),
        action_type=action_type,
        target_entity=target_entity[:200],
        description=description,
        timestamp=timestamp or datetime.now(UTC),
    )
    session.add(entry)
    return entry


@dataclass(frozen=True, slots=True)
class AuditFilters:
    q: str | None = None
    action_type: str | None = None
    user_id: uuid.UUID | None = None
    date_from: date | None = None
    date_to: date | None = None


def _filtered_statement(filters: AuditFilters):
    statement = select(AuditLog).join(User, User.id == AuditLog.user_id, isouter=True)
    if filters.action_type:
        statement = statement.where(AuditLog.action_type == filters.action_type)
    if filters.user_id is not None:
        statement = statement.where(AuditLog.user_id == filters.user_id)
    if filters.date_from is not None:
        statement = statement.where(
            AuditLog.timestamp >= datetime.combine(
                filters.date_from, time.min, tzinfo=UTC
            )
        )
    if filters.date_to is not None:
        statement = statement.where(
            AuditLog.timestamp
            < datetime.combine(filters.date_to + timedelta(days=1), time.min, tzinfo=UTC)
        )
    if filters.q:
        for term in filters.q.split():
            pattern = f"%{_escape_like(term)}%"
            statement = statement.where(
                or_(
                    AuditLog.action_type.ilike(pattern, escape="\\"),
                    AuditLog.target_entity.ilike(pattern, escape="\\"),
                    AuditLog.description.ilike(pattern, escape="\\"),
                    AuditLog.actor_name.ilike(pattern, escape="\\"),
                    User.email.ilike(pattern, escape="\\"),
                )
            )
    return statement


async def list_audit_logs(
    session: AsyncSession,
    filters: AuditFilters,
    *,
    page: int,
    page_size: int,
) -> tuple[list[AuditLog], int, int]:
    statement = _filtered_statement(filters)
    total = await session.scalar(
        select(func.count()).select_from(statement.order_by(None).subquery())
    )
    total = total or 0
    rows = (
        await session.scalars(
            statement.order_by(AuditLog.timestamp.desc(), AuditLog.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    pages = (total + page_size - 1) // page_size if total else 0
    return list(rows), total, pages


async def export_audit_logs(
    session: AsyncSession,
    filters: AuditFilters,
    *,
    limit: int = 5000,
) -> tuple[list[AuditLog], int]:
    statement = _filtered_statement(filters)
    total = await session.scalar(
        select(func.count()).select_from(statement.order_by(None).subquery())
    )
    rows = (
        await session.scalars(
            statement.order_by(AuditLog.timestamp.desc(), AuditLog.id.desc()).limit(limit)
        )
    ).all()
    return list(rows), total or 0


async def action_type_counts(session: AsyncSession) -> list[tuple[str, int]]:
    rows = (
        await session.execute(
            select(AuditLog.action_type, func.count())
            .group_by(AuditLog.action_type)
            .order_by(AuditLog.action_type)
        )
    ).all()
    return [(action_type, count) for action_type, count in rows]


AUDIT_CSV_HEADERS = (
    "Timestamp",
    "Action",
    "Actor",
    "Actor role",
    "Target",
    "Description",
)


def audit_csv(rows: list[AuditLog]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(AUDIT_CSV_HEADERS)
    for row in rows:
        writer.writerow(
            [
                row.timestamp.isoformat(timespec="seconds"),
                row.action_type,
                row.actor_name,
                row.actor_role,
                row.target_entity,
                row.description,
            ]
        )
    return buffer.getvalue()


def audit_table_rows(rows: list[AuditLog]) -> list[list[str]]:
    return [
        [
            row.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            row.action_type,
            row.actor_name,
            row.actor_role,
            row.target_entity,
            row.description,
        ]
        for row in rows
    ]


__all__ = [
    "AUDIT_CSV_HEADERS",
    "AuditFilters",
    "action_type_counts",
    "actor_role_label",
    "audit_csv",
    "audit_table_rows",
    "export_audit_logs",
    "list_audit_logs",
    "log_activity",
]
