"""partition the audit trail by month on PostgreSQL

Revision ID: 0010_audit_partitions
Revises: 0009_query_indexes
Create Date: 2026-11-14 09:30:00.000000

PostgreSQL cannot convert a regular table into a partitioned one in place, so
this migration rebuilds ``audit_logs``:

1. rename the existing table to ``audit_logs_legacy``;
2. create a partitioned parent with a composite primary key
   ``(id, timestamp)`` — every unique constraint on a partitioned table must
   include the partition key;
3. create one partition per month from the oldest existing row through six
   months ahead, plus a ``DEFAULT`` partition so writes never fail before
   maintenance runs;
4. copy the history, drop the legacy table, and recreate the query indexes on
   the parent (partitioned indexes).

The migration is a no-op on SQLite. Downgrade rebuilds the original shape.

This file only defines the schema change. Apply it with your normal release
process; it has not been executed against any database.
"""
from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime

import sqlalchemy as sa

from alembic import op

revision: str = "0010_audit_partitions"
down_revision: str | None = "0009_query_indexes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COLUMNS = (
    "id",
    "user_id",
    "actor_name",
    "actor_role",
    "action_type",
    "target_entity",
    "description",
    "timestamp",
)
_COLUMN_LIST = ", ".join(_COLUMNS)
_MONTHS_AHEAD = 6


def _month_bounds(year: int, month: int) -> tuple[date, date]:
    start = date(year, month, 1)
    end = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    return start, end


def _is_postgres() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def upgrade() -> None:
    if not _is_postgres():
        return

    bind = op.get_bind()
    oldest = bind.execute(sa.text("SELECT MIN(timestamp) FROM audit_logs")).scalar()
    cursor = (oldest or datetime.now(UTC)).date().replace(day=1)
    horizon = datetime.now(UTC).date()
    horizon = date(horizon.year + (horizon.month - 1 + _MONTHS_AHEAD) // 12,
                   (horizon.month - 1 + _MONTHS_AHEAD) % 12 + 1, 1)

    op.execute("ALTER TABLE audit_logs RENAME TO audit_logs_legacy")
    op.execute(
        "ALTER TABLE audit_logs_legacy RENAME CONSTRAINT pk_audit_logs TO pk_audit_logs_legacy"
    )
    op.execute(
        """
        CREATE TABLE audit_logs (
            id UUID NOT NULL,
            user_id UUID,
            actor_name VARCHAR(150) NOT NULL,
            actor_role VARCHAR(120) NOT NULL,
            action_type VARCHAR(60) NOT NULL,
            target_entity VARCHAR(200) NOT NULL,
            description TEXT NOT NULL,
            timestamp TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT pk_audit_logs PRIMARY KEY (id, timestamp),
            CONSTRAINT fk_audit_logs_user_id_users
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
        ) PARTITION BY RANGE (timestamp)
        """
    )
    while cursor <= horizon:
        lower, upper = _month_bounds(cursor.year, cursor.month)
        name = f"audit_logs_{lower.year:04d}_{lower.month:02d}"
        op.execute(
            f"CREATE TABLE {name} PARTITION OF audit_logs "
            f"FOR VALUES FROM ('{lower.isoformat()}') TO ('{upper.isoformat()}')"
        )
        cursor = upper
    op.execute(
        "CREATE TABLE audit_logs_default PARTITION OF audit_logs DEFAULT"
    )

    op.execute(
        f"INSERT INTO audit_logs ({_COLUMN_LIST}) "
        f"SELECT {_COLUMN_LIST} FROM audit_logs_legacy"
    )
    op.execute("DROP TABLE audit_logs_legacy")

    op.create_index("ix_audit_logs_timestamp", "audit_logs", ["timestamp"])
    op.create_index(
        "ix_audit_logs_action_timestamp", "audit_logs", ["action_type", "timestamp"]
    )
    op.create_index(
        "ix_audit_logs_user_timestamp", "audit_logs", ["user_id", "timestamp"]
    )


def downgrade() -> None:
    if not _is_postgres():
        return

    op.execute(
        """
        CREATE TABLE audit_logs_restored (
            id UUID NOT NULL,
            user_id UUID,
            actor_name VARCHAR(150) NOT NULL,
            actor_role VARCHAR(120) NOT NULL,
            action_type VARCHAR(60) NOT NULL,
            target_entity VARCHAR(200) NOT NULL,
            description TEXT NOT NULL,
            timestamp TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT pk_audit_logs PRIMARY KEY (id),
            CONSTRAINT fk_audit_logs_user_id_users
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
        )
        """
    )
    op.execute(
        f"INSERT INTO audit_logs_restored ({_COLUMN_LIST}) "
        f"SELECT {_COLUMN_LIST} FROM audit_logs"
    )
    op.execute("DROP TABLE audit_logs")
    op.execute("ALTER TABLE audit_logs_restored RENAME TO audit_logs")

    op.create_index("ix_audit_logs_timestamp", "audit_logs", ["timestamp"])
    op.create_index(
        "ix_audit_logs_action_timestamp", "audit_logs", ["action_type", "timestamp"]
    )
    op.create_index(
        "ix_audit_logs_user_timestamp", "audit_logs", ["user_id", "timestamp"]
    )
