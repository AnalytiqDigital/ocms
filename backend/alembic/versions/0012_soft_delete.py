"""soft-delete column on every mutable table

Revision ID: 0012_soft_delete
Revises: 0011_two_factor
Create Date: 2026-11-14 14:30:00.000000

``TimestampMixin`` now carries ``deleted_at``, so every domain table gains the
column. ``audit_logs`` is deliberately excluded: the trail is append-only and is
never deleted. Rows are only ever stamped, never removed, which is what keeps
historical personnel data intact.
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0012_soft_delete"
down_revision: str | None = "0011_two_factor"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLES = (
    "corps",
    "course_assignments",
    "course_attendance",
    "course_categories",
    "course_eligibility_evaluations",
    "course_eligibility_exceptions",
    "course_eligibility_rules",
    "course_financial_records",
    "course_grades",
    "course_materials",
    "course_nominations",
    "course_prerequisites",
    "courses",
    "departments",
    "feedback_publication_records",
    "feedback_questionnaire_templates",
    "feedback_requests",
    "feedback_responses",
    "nomination_approval_history",
    "officer_course_records",
    "officer_types",
    "officers",
    "permissions",
    "posting_history",
    "promotion_history",
    "qualifications",
    "rank_history",
    "ranks",
    "roles",
    "units",
    "users",
)


def upgrade() -> None:
    for table in _TABLES:
        op.add_column(
            table, sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True)
        )


def downgrade() -> None:
    for table in reversed(_TABLES):
        op.drop_column(table, "deleted_at")
