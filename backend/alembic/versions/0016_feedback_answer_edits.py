"""Allow audited administrative answer edits before feedback approval.

Revision ID: 0016_feedback_answer_edits
Revises: 0015_system_settings
Create Date: 2026-12-16 14:55:36
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0016_feedback_answer_edits"
down_revision: str | None = "0015_system_settings"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ACTION_CONSTRAINT = "ck_feedback_publication_records_action_valid"
ACTION_CHECK = (
    "action IN ('review_started', 'remarks_updated', 'answers_edited', 'published')"
)
PREVIOUS_ACTION_CHECK = (
    "action IN ('review_started', 'remarks_updated', 'published')"
)


def upgrade() -> None:
    op.drop_constraint(
        op.f(ACTION_CONSTRAINT), "feedback_publication_records", type_="check"
    )
    op.create_check_constraint(
        op.f(ACTION_CONSTRAINT),
        "feedback_publication_records",
        ACTION_CHECK,
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f(ACTION_CONSTRAINT), "feedback_publication_records", type_="check"
    )
    op.create_check_constraint(
        op.f(ACTION_CONSTRAINT),
        "feedback_publication_records",
        PREVIOUS_ACTION_CHECK,
    )
