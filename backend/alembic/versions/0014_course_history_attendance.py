"""Connect attendance records to eligibility course history.

Revision ID: 0014_course_history_attendance
Revises: 0013_ocr_gap_analysis
Create Date: 2026-12-14 11:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0014_course_history_attendance"
down_revision: str | None = "0013_ocr_gap_analysis"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("officer_course_records") as batch_op:
        batch_op.add_column(
            sa.Column(
                "source",
                sa.String(length=30),
                nullable=False,
                server_default="manual",
            )
        )
        batch_op.add_column(
            sa.Column("source_attendance_id", sa.Uuid(), nullable=True)
        )
        batch_op.create_check_constraint(
            "source_valid",
            "source IN ('onboarding', 'attendance', 'legacy_certificate', "
            "'manual', 'imported')",
        )
        batch_op.create_foreign_key(
            "fk_officer_course_records_attendance",
            "course_attendance",
            ["source_attendance_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_unique_constraint(
            "course_record_source_attendance_unique", ["source_attendance_id"]
        )


def downgrade() -> None:
    with op.batch_alter_table("officer_course_records") as batch_op:
        batch_op.drop_constraint(
            "course_record_source_attendance_unique", type_="unique"
        )
        batch_op.drop_constraint(
            "fk_officer_course_records_attendance",
            type_="foreignkey",
        )
        batch_op.drop_constraint("source_valid", type_="check")
        batch_op.drop_column("source_attendance_id")
        batch_op.drop_column("source")
