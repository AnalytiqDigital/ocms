"""officer intake number and manual nomination override audit actions

Revision ID: 0007_phase_gaps
Revises: 0006_assessment
Create Date: 2026-11-12 19:30:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0007_phase_gaps"
down_revision: str | None = "0006_assessment"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NOMINATION_ACTION_CHECK = (
    "action IN ('created', 'submitted', 'review_started', 'recommended', "
    "'approved', 'rejected', 'returned', 'withdrawn', 'override_injected', "
    "'override_removed')"
)
LEGACY_ACTION_CHECK = (
    "action IN ('created', 'submitted', 'review_started', 'recommended', "
    "'approved', 'rejected', 'returned', 'withdrawn')"
)
ACTION_CONSTRAINT = "ck_nomination_approval_history_action_valid"


def upgrade() -> None:
    op.add_column(
        "officers",
        sa.Column("intake_number", sa.String(length=50), nullable=True),
    )
    op.execute("UPDATE officers SET intake_number = 'LEGACY' WHERE intake_number IS NULL")
    op.alter_column("officers", "intake_number", nullable=False)
    op.create_index(
        op.f("ix_officers_intake_number"),
        "officers",
        ["intake_number"],
        unique=False,
    )

    op.drop_constraint(
        op.f(ACTION_CONSTRAINT), "nomination_approval_history", type_="check"
    )
    op.create_check_constraint(
        op.f(ACTION_CONSTRAINT),
        "nomination_approval_history",
        NOMINATION_ACTION_CHECK,
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f(ACTION_CONSTRAINT), "nomination_approval_history", type_="check"
    )
    op.create_check_constraint(
        op.f(ACTION_CONSTRAINT),
        "nomination_approval_history",
        LEGACY_ACTION_CHECK,
    )

    op.drop_index(op.f("ix_officers_intake_number"), table_name="officers")
    op.drop_column("officers", "intake_number")
