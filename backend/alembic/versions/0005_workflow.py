"""nomination and assignment workflow

Revision ID: 0005_workflow
Revises: 0004_eligibility
Create Date: 2026-11-12 14:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005_workflow"
down_revision: str | None = "0004_eligibility"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NOMINATION_STATUS_CHECK = (
    "status IN ('draft', 'submitted', 'under_review', 'recommended', 'approved', "
    "'rejected', 'returned_for_correction', 'withdrawn')"
)
NOMINATION_ACTION_CHECK = (
    "action IN ('created', 'submitted', 'review_started', 'recommended', "
    "'approved', 'rejected', 'returned', 'withdrawn')"
)
ACTIVE_NOMINATION_STATUS_SQL = (
    "status IN ('draft', 'submitted', 'under_review', 'recommended', "
    "'returned_for_correction', 'approved')"
)
ASSIGNMENT_STATUS_CHECK = "status IN ('assigned', 'completed', 'cancelled')"


def _timestamps() -> tuple[sa.Column, ...]:
    return (
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )


def upgrade() -> None:
    op.create_table(
        "course_nominations",
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("officer_id", sa.Uuid(), nullable=False),
        sa.Column("nominated_by_id", sa.Uuid(), nullable=True),
        sa.Column("approved_by_id", sa.Uuid(), nullable=True),
        sa.Column(
            "status", sa.String(length=30), server_default="draft", nullable=False
        ),
        sa.Column("justification", sa.Text(), nullable=False),
        sa.Column("decision_comment", sa.Text(), nullable=True),
        sa.Column("eligibility_category", sa.String(length=30), nullable=False),
        sa.Column("eligibility_reason", sa.Text(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            NOMINATION_STATUS_CHECK,
            name=op.f("ck_course_nominations_status_valid"),
        ),
        sa.CheckConstraint(
            "length(trim(justification)) >= 10",
            name=op.f("ck_course_nominations_justification_min_length"),
        ),
        sa.CheckConstraint(
            "eligibility_category IN ('eligible', 'exception_approved')",
            name=op.f("ck_course_nominations_eligibility_snapshot_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["approved_by_id"],
            ["users.id"],
            name=op.f("fk_course_nominations_approved_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("fk_course_nominations_course_id_courses"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["nominated_by_id"],
            ["users.id"],
            name=op.f("fk_course_nominations_nominated_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["officer_id"],
            ["officers.id"],
            name=op.f("fk_course_nominations_officer_id_officers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_course_nominations")),
    )
    op.create_index(
        op.f("ix_course_nominations_course_id"),
        "course_nominations",
        ["course_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_nominations_officer_id"),
        "course_nominations",
        ["officer_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_nominations_nominated_by_id"),
        "course_nominations",
        ["nominated_by_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_nominations_approved_by_id"),
        "course_nominations",
        ["approved_by_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_nominations_status"),
        "course_nominations",
        ["status"],
        unique=False,
    )
    op.create_index(
        "ix_course_nominations_course_status",
        "course_nominations",
        ["course_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_course_nominations_officer_status",
        "course_nominations",
        ["officer_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_course_nominations_status_updated",
        "course_nominations",
        ["status", "updated_at"],
        unique=False,
    )
    op.create_index(
        "uq_course_nominations_active",
        "course_nominations",
        ["course_id", "officer_id"],
        unique=True,
        postgresql_where=sa.text(ACTIVE_NOMINATION_STATUS_SQL),
    )

    op.create_table(
        "nomination_approval_history",
        sa.Column("nomination_id", sa.Uuid(), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=30), nullable=False),
        sa.Column("from_status", sa.String(length=30), nullable=True),
        sa.Column("to_status", sa.String(length=30), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("actor_name", sa.String(length=150), nullable=False),
        sa.Column("actor_role", sa.String(length=120), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            NOMINATION_ACTION_CHECK,
            name=op.f("ck_nomination_approval_history_action_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["users.id"],
            name=op.f("fk_nomination_approval_history_actor_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["nomination_id"],
            ["course_nominations.id"],
            name=op.f(
                "fk_nomination_approval_history_nomination_id_course_nominations"
            ),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_nomination_approval_history")),
        sa.UniqueConstraint(
            "nomination_id",
            "sequence",
            name="nomination_history_sequence_unique",
        ),
    )
    op.create_index(
        op.f("ix_nomination_approval_history_nomination_id"),
        "nomination_approval_history",
        ["nomination_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_nomination_approval_history_action"),
        "nomination_approval_history",
        ["action"],
        unique=False,
    )
    op.create_index(
        op.f("ix_nomination_approval_history_actor_id"),
        "nomination_approval_history",
        ["actor_id"],
        unique=False,
    )
    op.create_index(
        "ix_nomination_history_nomination_sequence",
        "nomination_approval_history",
        ["nomination_id", "sequence"],
        unique=False,
    )

    op.create_table(
        "course_assignments",
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("officer_id", sa.Uuid(), nullable=False),
        sa.Column("nomination_id", sa.Uuid(), nullable=True),
        sa.Column("assigned_by_id", sa.Uuid(), nullable=True),
        sa.Column(
            "status", sa.String(length=20), server_default="assigned", nullable=False
        ),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("remarks", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            ASSIGNMENT_STATUS_CHECK,
            name=op.f("ck_course_assignments_status_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["assigned_by_id"],
            ["users.id"],
            name=op.f("fk_course_assignments_assigned_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("fk_course_assignments_course_id_courses"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["nomination_id"],
            ["course_nominations.id"],
            name=op.f("fk_course_assignments_nomination_id_course_nominations"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["officer_id"],
            ["officers.id"],
            name=op.f("fk_course_assignments_officer_id_officers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_course_assignments")),
        sa.UniqueConstraint(
            "course_id", "officer_id", name="course_assignment_unique"
        ),
    )
    op.create_index(
        op.f("ix_course_assignments_course_id"),
        "course_assignments",
        ["course_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_assignments_officer_id"),
        "course_assignments",
        ["officer_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_assignments_nomination_id"),
        "course_assignments",
        ["nomination_id"],
        unique=True,
    )
    op.create_index(
        op.f("ix_course_assignments_assigned_by_id"),
        "course_assignments",
        ["assigned_by_id"],
        unique=False,
    )
    op.create_index(
        "ix_course_assignments_course_status",
        "course_assignments",
        ["course_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_course_assignments_officer_status",
        "course_assignments",
        ["officer_id", "status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_course_assignments_officer_status", table_name="course_assignments"
    )
    op.drop_index(
        "ix_course_assignments_course_status", table_name="course_assignments"
    )
    op.drop_index(
        op.f("ix_course_assignments_assigned_by_id"),
        table_name="course_assignments",
    )
    op.drop_index(
        op.f("ix_course_assignments_nomination_id"), table_name="course_assignments"
    )
    op.drop_index(
        op.f("ix_course_assignments_officer_id"), table_name="course_assignments"
    )
    op.drop_index(
        op.f("ix_course_assignments_course_id"), table_name="course_assignments"
    )
    op.drop_table("course_assignments")

    op.drop_index(
        "ix_nomination_history_nomination_sequence",
        table_name="nomination_approval_history",
    )
    op.drop_index(
        op.f("ix_nomination_approval_history_actor_id"),
        table_name="nomination_approval_history",
    )
    op.drop_index(
        op.f("ix_nomination_approval_history_action"),
        table_name="nomination_approval_history",
    )
    op.drop_index(
        op.f("ix_nomination_approval_history_nomination_id"),
        table_name="nomination_approval_history",
    )
    op.drop_table("nomination_approval_history")

    op.drop_index("uq_course_nominations_active", table_name="course_nominations")
    op.drop_index(
        "ix_course_nominations_status_updated", table_name="course_nominations"
    )
    op.drop_index(
        "ix_course_nominations_officer_status", table_name="course_nominations"
    )
    op.drop_index(
        "ix_course_nominations_course_status", table_name="course_nominations"
    )
    op.drop_index(
        op.f("ix_course_nominations_status"), table_name="course_nominations"
    )
    op.drop_index(
        op.f("ix_course_nominations_approved_by_id"), table_name="course_nominations"
    )
    op.drop_index(
        op.f("ix_course_nominations_nominated_by_id"), table_name="course_nominations"
    )
    op.drop_index(
        op.f("ix_course_nominations_officer_id"), table_name="course_nominations"
    )
    op.drop_index(
        op.f("ix_course_nominations_course_id"), table_name="course_nominations"
    )
    op.drop_table("course_nominations")
