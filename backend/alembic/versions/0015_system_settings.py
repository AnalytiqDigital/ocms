"""Persist organization and feedback defaults.

Revision ID: 0015_system_settings
Revises: 0014_course_history_attendance
Create Date: 2026-12-18 00:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0015_system_settings"
down_revision: str | None = "0014_course_history_attendance"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "system_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("organization_name", sa.String(length=200), nullable=False),
        sa.Column("contact_email", sa.String(length=254), nullable=True),
        sa.Column("contact_phone", sa.String(length=50), nullable=True),
        sa.Column("feedback_link_expire_hours", sa.Integer(), nullable=False),
        sa.Column("feedback_default_instructions", sa.Text(), nullable=False),
        sa.Column("feedback_default_questions", sa.JSON(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("id = 1", name="ck_system_settings_singleton"),
        sa.CheckConstraint(
            "feedback_link_expire_hours BETWEEN 1 AND 720",
            name="ck_system_settings_feedback_expiry_range",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_system_settings"),
    )


def downgrade() -> None:
    op.drop_table("system_settings")
