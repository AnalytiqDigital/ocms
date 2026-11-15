"""compound officer index for roster and eligibility filters

Revision ID: 0009_query_indexes
Revises: 0008_audit_logs
Create Date: 2026-11-14 09:00:00.000000

The officer registry orders by rank precedence and filters by corps and active
status. A single composite index covers those predicates instead of relying on
three separate single-column indexes.

A ``(service_number, intake_number)`` index is intentionally not added:
``service_number`` is already unique, so a lookup by service number can never
benefit from appending a second column.
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0009_query_indexes"
down_revision: str | None = "0008_audit_logs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_officers_corps_rank_active",
        "officers",
        ["corps_id", "rank_id", "is_active"],
    )


def downgrade() -> None:
    op.drop_index("ix_officers_corps_rank_active", table_name="officers")
