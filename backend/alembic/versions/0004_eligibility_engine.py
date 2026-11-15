"""automated course eligibility engine

Revision ID: 0004_eligibility
Revises: 0003_courses
Create Date: 2026-11-12 10:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004_eligibility"
down_revision: str | None = "0003_courses"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COURSE_RECORD_STATUS_CHECK = (
    "status IN ('completed', 'in_progress', 'failed', 'withdrawn')"
)
CATEGORY_CHECK = (
    "category IN ('eligible', 'not_eligible', 'pending_verification', "
    "'exception_approved')"
)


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
        "officer_course_records",
        sa.Column("officer_id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status", sa.String(length=20), server_default="completed", nullable=False
        ),
        sa.Column("completion_date", sa.Date(), nullable=True),
        sa.Column("grade", sa.String(length=20), nullable=True),
        sa.Column("remarks", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            COURSE_RECORD_STATUS_CHECK,
            name=op.f("ck_officer_course_records_status_valid"),
        ),
        sa.CheckConstraint(
            "status <> 'completed' OR completion_date IS NOT NULL",
            name=op.f("ck_officer_course_records_completion_date_required"),
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("fk_officer_course_records_course_id_courses"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["officer_id"],
            ["officers.id"],
            name=op.f("fk_officer_course_records_officer_id_officers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_officer_course_records")),
    )
    op.create_index(
        op.f("ix_officer_course_records_officer_id"),
        "officer_course_records",
        ["officer_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_officer_course_records_course_id"),
        "officer_course_records",
        ["course_id"],
        unique=False,
    )
    op.create_index(
        "ix_officer_course_records_officer_course",
        "officer_course_records",
        ["officer_id", "course_id"],
        unique=False,
    )
    op.create_index(
        "ix_officer_course_records_course_status",
        "officer_course_records",
        ["course_id", "status"],
        unique=False,
    )

    op.create_table(
        "course_eligibility_evaluations",
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("officer_id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.String(length=30), nullable=False),
        sa.Column("decision_reason", sa.Text(), nullable=False),
        sa.Column("exception_reason", sa.Text(), nullable=True),
        sa.Column("exception_approved_by", sa.String(length=150), nullable=True),
        sa.Column(
            "exception_approved_at", sa.DateTime(timezone=True), nullable=True
        ),
        sa.Column("checks", sa.JSON(), nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("evaluated_by_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(CATEGORY_CHECK, name=op.f("ck_course_eligibility_evaluations_category_valid")),
        sa.CheckConstraint(
            "length(trim(decision_reason)) > 0",
            name=op.f("ck_course_eligibility_evaluations_decision_reason_present"),
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("fk_course_eligibility_evaluations_course_id_courses"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["evaluated_by_id"],
            ["users.id"],
            name=op.f("fk_course_eligibility_evaluations_evaluated_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["officer_id"],
            ["officers.id"],
            name=op.f("fk_course_eligibility_evaluations_officer_id_officers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "id", name=op.f("pk_course_eligibility_evaluations")
        ),
        sa.UniqueConstraint(
            "course_id", "officer_id", name="course_evaluation_unique"
        ),
    )
    op.create_index(
        op.f("ix_course_eligibility_evaluations_course_id"),
        "course_eligibility_evaluations",
        ["course_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_eligibility_evaluations_officer_id"),
        "course_eligibility_evaluations",
        ["officer_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_eligibility_evaluations_category"),
        "course_eligibility_evaluations",
        ["category"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_eligibility_evaluations_evaluated_by_id"),
        "course_eligibility_evaluations",
        ["evaluated_by_id"],
        unique=False,
    )
    op.create_index(
        "ix_course_evaluations_course_category",
        "course_eligibility_evaluations",
        ["course_id", "category"],
        unique=False,
    )

    op.create_table(
        "course_eligibility_exceptions",
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("officer_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("approved_by_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "length(trim(reason)) >= 10",
            name=op.f("ck_course_eligibility_exceptions_reason_min_length"),
        ),
        sa.ForeignKeyConstraint(
            ["approved_by_id"],
            ["users.id"],
            name=op.f("fk_course_eligibility_exceptions_approved_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("fk_course_eligibility_exceptions_course_id_courses"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["officer_id"],
            ["officers.id"],
            name=op.f("fk_course_eligibility_exceptions_officer_id_officers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "id", name=op.f("pk_course_eligibility_exceptions")
        ),
    )
    op.create_index(
        op.f("ix_course_eligibility_exceptions_course_id"),
        "course_eligibility_exceptions",
        ["course_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_eligibility_exceptions_officer_id"),
        "course_eligibility_exceptions",
        ["officer_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_eligibility_exceptions_approved_by_id"),
        "course_eligibility_exceptions",
        ["approved_by_id"],
        unique=False,
    )
    op.create_index(
        "ix_course_exceptions_course_officer",
        "course_eligibility_exceptions",
        ["course_id", "officer_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_course_exceptions_course_officer",
        table_name="course_eligibility_exceptions",
    )
    op.drop_index(
        op.f("ix_course_eligibility_exceptions_approved_by_id"),
        table_name="course_eligibility_exceptions",
    )
    op.drop_index(
        op.f("ix_course_eligibility_exceptions_officer_id"),
        table_name="course_eligibility_exceptions",
    )
    op.drop_index(
        op.f("ix_course_eligibility_exceptions_course_id"),
        table_name="course_eligibility_exceptions",
    )
    op.drop_table("course_eligibility_exceptions")

    op.drop_index(
        "ix_course_evaluations_course_category",
        table_name="course_eligibility_evaluations",
    )
    op.drop_index(
        op.f("ix_course_eligibility_evaluations_evaluated_by_id"),
        table_name="course_eligibility_evaluations",
    )
    op.drop_index(
        op.f("ix_course_eligibility_evaluations_category"),
        table_name="course_eligibility_evaluations",
    )
    op.drop_index(
        op.f("ix_course_eligibility_evaluations_officer_id"),
        table_name="course_eligibility_evaluations",
    )
    op.drop_index(
        op.f("ix_course_eligibility_evaluations_course_id"),
        table_name="course_eligibility_evaluations",
    )
    op.drop_table("course_eligibility_evaluations")

    op.drop_index(
        "ix_officer_course_records_course_status",
        table_name="officer_course_records",
    )
    op.drop_index(
        "ix_officer_course_records_officer_course",
        table_name="officer_course_records",
    )
    op.drop_index(
        op.f("ix_officer_course_records_course_id"),
        table_name="officer_course_records",
    )
    op.drop_index(
        op.f("ix_officer_course_records_officer_id"),
        table_name="officer_course_records",
    )
    op.drop_table("officer_course_records")
