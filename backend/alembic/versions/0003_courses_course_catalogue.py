"""course catalogue and officer types

Revision ID: 0003_courses
Revises: 0002_personnel
Create Date: 2026-11-11 19:05:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_courses"
down_revision: str | None = "0002_personnel"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATUS_CHECK = (
    "status IN ('draft', 'published', 'upcoming', 'open_for_nomination', "
    "'nomination_closed', 'awaiting_attendance', 'on_course', 'completed', "
    "'deferred', 'cancelled', 'archived')"
)
MATERIAL_CHECK = "material_type IN ('syllabus', 'manual', 'reading', 'form', 'link')"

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
        "officer_types",
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_officer_types")),
        sa.UniqueConstraint("code", name=op.f("uq_officer_types_code")),
    )

    op.add_column("officers", sa.Column("officer_type_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_officers_officer_type_id_officer_types"),
        "officers",
        "officer_types",
        ["officer_type_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        op.f("ix_officers_officer_type_id"), "officers", ["officer_type_id"], unique=False
    )

    op.create_table(
        "course_categories",
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_course_categories")),
        sa.UniqueConstraint("code", name=op.f("uq_course_categories_code")),
    )

    op.create_table(
        "courses",
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("legacy_number", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("organising_body", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=30), server_default="draft", nullable=False),
        sa.Column("nomination_open_date", sa.Date(), nullable=True),
        sa.Column("nomination_close_date", sa.Date(), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("slots", sa.Integer(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(STATUS_CHECK, name=op.f("ck_courses_status_valid")),
        sa.CheckConstraint(
            "nomination_open_date IS NULL OR nomination_close_date IS NULL "
            "OR nomination_close_date >= nomination_open_date",
            name=op.f("ck_courses_nomination_dates_valid"),
        ),
        sa.CheckConstraint(
            "start_date IS NULL OR end_date IS NULL OR end_date >= start_date",
            name=op.f("ck_courses_course_dates_valid"),
        ),
        sa.CheckConstraint(
            "nomination_close_date IS NULL OR start_date IS NULL "
            "OR nomination_close_date <= start_date",
            name=op.f("ck_courses_nominations_close_before_start"),
        ),
        sa.CheckConstraint(
            "slots IS NULL OR slots > 0", name=op.f("ck_courses_slots_positive")
        ),
        sa.CheckConstraint(
            "legacy_number IS NULL OR legacy_number > 0",
            name=op.f("ck_courses_legacy_number_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["course_categories.id"],
            name=op.f("fk_courses_category_id_course_categories"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_courses")),
    )
    op.create_index(op.f("ix_courses_code"), "courses", ["code"], unique=True)
    op.create_index(
        op.f("ix_courses_legacy_number"), "courses", ["legacy_number"], unique=True
    )
    op.create_index(op.f("ix_courses_title"), "courses", ["title"], unique=False)
    op.create_index(op.f("ix_courses_category_id"), "courses", ["category_id"], unique=False)
    op.create_index(op.f("ix_courses_status"), "courses", ["status"], unique=False)
    op.create_index(
        "ix_courses_status_start", "courses", ["status", "start_date"], unique=False
    )
    op.create_index(
        "ix_courses_category_status",
        "courses",
        ["category_id", "status"],
        unique=False,
    )

    op.create_table(
        "course_eligibility_rules",
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column(
            "min_time_in_rank_months",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "min_years_of_service", sa.Integer(), server_default="0", nullable=False
        ),
        sa.Column("additional_requirements", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "min_time_in_rank_months >= 0",
            name=op.f("ck_course_eligibility_rules_min_time_in_rank_non_negative"),
        ),
        sa.CheckConstraint(
            "min_years_of_service >= 0",
            name=op.f("ck_course_eligibility_rules_min_years_service_non_negative"),
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("fk_course_eligibility_rules_course_id_courses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_course_eligibility_rules")),
    )
    op.create_index(
        op.f("ix_course_eligibility_rules_course_id"),
        "course_eligibility_rules",
        ["course_id"],
        unique=True,
    )

    op.create_table(
        "course_eligible_ranks",
        sa.Column("eligibility_rule_id", sa.Uuid(), nullable=False),
        sa.Column("rank_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["eligibility_rule_id"],
            ["course_eligibility_rules.id"],
            name=op.f("fk_course_eligible_ranks_eligibility_rule_id_course_eligibility_rules"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["rank_id"],
            ["ranks.id"],
            name=op.f("fk_course_eligible_ranks_rank_id_ranks"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "eligibility_rule_id", "rank_id", name=op.f("pk_course_eligible_ranks")
        ),
    )
    op.create_table(
        "course_eligible_corps",
        sa.Column("eligibility_rule_id", sa.Uuid(), nullable=False),
        sa.Column("corps_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["eligibility_rule_id"],
            ["course_eligibility_rules.id"],
            name=op.f("fk_course_eligible_corps_eligibility_rule_id_course_eligibility_rules"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["corps_id"],
            ["corps.id"],
            name=op.f("fk_course_eligible_corps_corps_id_corps"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "eligibility_rule_id", "corps_id", name=op.f("pk_course_eligible_corps")
        ),
    )
    op.create_table(
        "course_eligible_officer_types",
        sa.Column("eligibility_rule_id", sa.Uuid(), nullable=False),
        sa.Column("officer_type_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["eligibility_rule_id"],
            ["course_eligibility_rules.id"],
            name=op.f(
                "fk_course_eligible_officer_types_eligibility_rule_id_course_eligibility_rules"
            ),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["officer_type_id"],
            ["officer_types.id"],
            name=op.f("fk_course_eligible_officer_types_officer_type_id_officer_types"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "eligibility_rule_id",
            "officer_type_id",
            name=op.f("pk_course_eligible_officer_types"),
        ),
    )

    op.create_table(
        "course_prerequisites",
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("prerequisite_course_id", sa.Uuid(), nullable=True),
        sa.Column("requirement", sa.String(length=250), nullable=False),
        sa.Column("is_mandatory", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "prerequisite_course_id IS NOT NULL OR length(trim(requirement)) > 0",
            name=op.f("ck_course_prerequisites_prerequisite_defined"),
        ),
        sa.CheckConstraint(
            "prerequisite_course_id IS NULL OR prerequisite_course_id <> course_id",
            name=op.f("ck_course_prerequisites_prerequisite_not_self"),
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("fk_course_prerequisites_course_id_courses"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["prerequisite_course_id"],
            ["courses.id"],
            name=op.f("fk_course_prerequisites_prerequisite_course_id_courses"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_course_prerequisites")),
        sa.UniqueConstraint(
            "course_id",
            "prerequisite_course_id",
            name="course_prerequisite_unique",
        ),
    )
    op.create_index(
        op.f("ix_course_prerequisites_course_id"),
        "course_prerequisites",
        ["course_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_prerequisites_prerequisite_course_id"),
        "course_prerequisites",
        ["prerequisite_course_id"],
        unique=False,
    )

    op.create_table(
        "course_materials",
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column(
            "material_type", sa.String(length=30), server_default="syllabus", nullable=False
        ),
        sa.Column("reference", sa.String(length=300), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("is_required", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("display_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            MATERIAL_CHECK, name=op.f("ck_course_materials_material_type_valid")
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("fk_course_materials_course_id_courses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_course_materials")),
    )
    op.create_index(
        op.f("ix_course_materials_course_id"),
        "course_materials",
        ["course_id"],
        unique=False,
    )
    op.create_index(
        "ix_course_materials_course_order",
        "course_materials",
        ["course_id", "display_order"],
        unique=False,
    )

    op.create_table(
        "course_financial_records",
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column(
            "fee_amount", sa.Numeric(precision=12, scale=2), server_default="0", nullable=False
        ),
        sa.Column(
            "allowance_amount",
            sa.Numeric(precision=12, scale=2),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "currency", sa.String(length=3), server_default="NGN", nullable=False
        ),
        sa.Column("funding_source", sa.String(length=150), nullable=False),
        sa.Column("budget_code", sa.String(length=60), nullable=True),
        sa.Column("remarks", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "fee_amount >= 0", name=op.f("ck_course_financial_records_fee_non_negative")
        ),
        sa.CheckConstraint(
            "allowance_amount >= 0",
            name=op.f("ck_course_financial_records_allowance_non_negative"),
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("fk_course_financial_records_course_id_courses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_course_financial_records")),
    )
    op.create_index(
        op.f("ix_course_financial_records_course_id"),
        "course_financial_records",
        ["course_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_course_financial_records_course_id"),
        table_name="course_financial_records",
    )
    op.drop_table("course_financial_records")
    op.drop_index("ix_course_materials_course_order", table_name="course_materials")
    op.drop_index(op.f("ix_course_materials_course_id"), table_name="course_materials")
    op.drop_table("course_materials")
    op.drop_index(
        op.f("ix_course_prerequisites_prerequisite_course_id"),
        table_name="course_prerequisites",
    )
    op.drop_index(
        op.f("ix_course_prerequisites_course_id"), table_name="course_prerequisites"
    )
    op.drop_table("course_prerequisites")
    op.drop_table("course_eligible_officer_types")
    op.drop_table("course_eligible_corps")
    op.drop_table("course_eligible_ranks")
    op.drop_index(
        op.f("ix_course_eligibility_rules_course_id"),
        table_name="course_eligibility_rules",
    )
    op.drop_table("course_eligibility_rules")
    op.drop_index("ix_courses_category_status", table_name="courses")
    op.drop_index("ix_courses_status_start", table_name="courses")
    op.drop_index(op.f("ix_courses_status"), table_name="courses")
    op.drop_index(op.f("ix_courses_category_id"), table_name="courses")
    op.drop_index(op.f("ix_courses_title"), table_name="courses")
    op.drop_index(op.f("ix_courses_legacy_number"), table_name="courses")
    op.drop_index(op.f("ix_courses_code"), table_name="courses")
    op.drop_table("courses")
    op.drop_table("course_categories")
    op.drop_index(op.f("ix_officers_officer_type_id"), table_name="officers")
    op.drop_constraint(
        op.f("fk_officers_officer_type_id_officer_types"), "officers", type_="foreignkey"
    )
    op.drop_column("officers", "officer_type_id")
    op.drop_table("officer_types")
