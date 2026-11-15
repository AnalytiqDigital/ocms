"""career progression rules and legacy certificate imports

Revision ID: 0013_ocr_gap_analysis
Revises: 0012_soft_delete
Create Date: 2026-11-14 12:00:00.000000

Two new tables, no data changes:

* ``career_progression_rules`` records the mandatory course for a rank and the
  number of months allowed to complete it. The gap analysis joins this against
  officer tenure, so nothing is precomputed.
* ``legacy_document_imports`` holds one OCR pass per scanned certificate. The
  extracted course and date are a proposal until an administrator confirms
  them, at which point an ``officer_course_records`` row is written.

``document_bytes`` is deferred in the ORM; the column is required at the
database level so a row can never exist without its source scan.
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0013_ocr_gap_analysis"
down_revision: str | None = "0012_soft_delete"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "career_progression_rules",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "rank_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("ranks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "course_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("courses.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "max_time_in_rank_months",
            sa.Integer(),
            nullable=False,
            server_default="24",
        ),
        sa.Column("title", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("rationale", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "is_active", sa.Boolean(), nullable=False, server_default=sa.true()
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("rank_id", "course_id", name="career_rule_unique"),
        sa.CheckConstraint(
            "max_time_in_rank_months > 0",
            name="ck_career_progression_rules_max_time_in_rank_positive",
        ),
    )
    op.create_index(
        "ix_career_progression_rules_rank_id",
        "career_progression_rules",
        ["rank_id"],
    )
    op.create_index(
        "ix_career_progression_rules_course_id",
        "career_progression_rules",
        ["course_id"],
    )

    op.create_table(
        "legacy_document_imports",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "officer_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("officers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "uploaded_by_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "status", sa.String(length=20), nullable=False, server_default="pending_review"
        ),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=80), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("checksum", sa.String(length=64), nullable=False),
        sa.Column("document_bytes", sa.LargeBinary(), nullable=False),
        sa.Column("ocr_engine", sa.String(length=40), nullable=False, server_default="tesseract"),
        sa.Column("ocr_confidence", sa.Float(), nullable=True),
        sa.Column("raw_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("draft_warnings", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("parsed_course_title", sa.String(length=200), nullable=True),
        sa.Column("parsed_course_code", sa.String(length=40), nullable=True),
        sa.Column("parsed_completion_date", sa.Date(), nullable=True),
        sa.Column("parsed_grade", sa.String(length=40), nullable=True),
        sa.Column(
            "matched_course_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("courses.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("match_confidence", sa.Float(), nullable=True),
        sa.Column(
            "reviewed_by_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "confirmed_record_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("officer_course_records.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_legacy_document_imports_officer_id",
        "legacy_document_imports",
        ["officer_id"],
    )
    op.create_index(
        "ix_legacy_imports_officer_status",
        "legacy_document_imports",
        ["officer_id", "status"],
    )
    op.create_index(
        "ix_legacy_document_imports_status",
        "legacy_document_imports",
        ["status"],
    )
    op.create_index(
        "ix_legacy_imports_status_created",
        "legacy_document_imports",
        ["status", "created_at"],
    )
    op.create_index(
        "ix_legacy_document_imports_matched_course_id",
        "legacy_document_imports",
        ["matched_course_id"],
    )
    op.create_index(
        "ix_legacy_document_imports_confirmed_record_id",
        "legacy_document_imports",
        ["confirmed_record_id"],
    )


def downgrade() -> None:
    op.drop_table("legacy_document_imports")
    op.drop_table("career_progression_rules")
