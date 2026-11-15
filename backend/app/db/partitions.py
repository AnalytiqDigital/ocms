"""Monthly PostgreSQL partitions for the append-only audit trail.

The audit table is declaratively partitioned by month. A ``DEFAULT`` partition
catches writes for months that have not been provisioned yet, so an insert can
never fail because maintenance has not run. The maintenance job below only ever
adds partitions; it never drops history.

All helpers are no-ops on SQLite so the test suite and local tooling keep
working without PostgreSQL-specific DDL.
"""

from __future__ import annotations

import logging
from datetime import date

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import local_today

logger = logging.getLogger("ocms.partitions")

AUDIT_TABLE = "audit_logs"
DEFAULT_PARTITION = "audit_logs_default"


def month_bounds(year: int, month: int) -> tuple[date, date]:
    start = date(year, month, 1)
    end = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    return start, end


def partition_name(year: int, month: int) -> str:
    return f"audit_logs_{year:04d}_{month:02d}"


def partition_plan(
    months_ahead: int, *, start: date | None = None
) -> list[tuple[str, str, str]]:
    """Return ``(name, lower_bound, upper_bound)`` for the months to provision."""
    current = start or local_today()
    plan: list[tuple[str, str, str]] = []
    year, month = current.year, current.month
    for _ in range(months_ahead + 1):
        lower, upper = month_bounds(year, month)
        plan.append((partition_name(year, month), lower.isoformat(), upper.isoformat()))
        month += 1
        if month == 13:
            year += 1
            month = 1
    return plan


async def _audit_table_is_partitioned(session: AsyncSession) -> bool:
    found = await session.scalar(
        text(
            "SELECT EXISTS ("
            "  SELECT 1 FROM pg_partitioned_table pt"
            "  JOIN pg_class c ON c.oid = pt.partrelid"
            "  WHERE c.relname = :table"
            ")"
        ),
        {"table": AUDIT_TABLE},
    )
    return bool(found)


async def _partition_exists(session: AsyncSession, name: str) -> bool:
    found = await session.scalar(
        text("SELECT to_regclass(:qualified)"), {"qualified": f"public.{name}"}
    )
    return found is not None


async def ensure_audit_partitions(
    session: AsyncSession, *, months_ahead: int = 6, today: date | None = None
) -> list[str]:
    """Create missing monthly partitions, oldest first.

    Existing rows that landed in the ``DEFAULT`` partition are moved into the
    new month partition before it is attached, otherwise PostgreSQL refuses to
    attach a partition whose range overlaps rows already in ``DEFAULT``.
    """
    if session.get_bind().dialect.name != "postgresql":
        return []
    if not await _audit_table_is_partitioned(session):
        logger.warning(
            "audit_logs is not partitioned; run the audit partitioning migration first."
        )
        return []

    created: list[str] = []
    for name, lower, upper in partition_plan(months_ahead, start=today):
        if await _partition_exists(session, name):
            continue
        overlap = await session.scalar(
            text(
                "SELECT EXISTS ("
                f"  SELECT 1 FROM {DEFAULT_PARTITION}"
                f"  WHERE timestamp >= '{lower}' AND timestamp < '{upper}'"
                ")"
            )
        )
        if overlap:
            await session.execute(
                text(f"ALTER TABLE {AUDIT_TABLE} DETACH PARTITION {DEFAULT_PARTITION}")
            )
            await session.execute(
                text(
                    f'CREATE TABLE "{name}" PARTITION OF {AUDIT_TABLE} '
                    f"FOR VALUES FROM ('{lower}') TO ('{upper}')"
                )
            )
            await session.execute(
                text(
                    f'INSERT INTO "{name}" SELECT * FROM {DEFAULT_PARTITION} '
                    f"WHERE timestamp >= '{lower}' AND timestamp < '{upper}'"
                )
            )
            await session.execute(
                text(
                    f"DELETE FROM {DEFAULT_PARTITION} "
                    f"WHERE timestamp >= '{lower}' AND timestamp < '{upper}'"
                )
            )
            await session.execute(
                text(f"ALTER TABLE {AUDIT_TABLE} ATTACH PARTITION {DEFAULT_PARTITION} DEFAULT")
            )
        else:
            await session.execute(
                text(
                    f'CREATE TABLE IF NOT EXISTS "{name}" PARTITION OF {AUDIT_TABLE} '
                    f"FOR VALUES FROM ('{lower}') TO ('{upper}')"
                )
            )
        created.append(name)
        logger.info("Provisioned audit partition %s [%s, %s)", name, lower, upper)
    return created


__all__ = [
    "AUDIT_TABLE",
    "DEFAULT_PARTITION",
    "ensure_audit_partitions",
    "month_bounds",
    "partition_name",
    "partition_plan",
]
