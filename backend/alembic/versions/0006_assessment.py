"""attendance, feedback, publication, and grades

Revision ID: 0006_assessment
Revises: 0005_workflow
Create Date: 2026-11-12 18:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006_assessment"
down_revision: str | None = "0005_workflow"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ATTENDANCE_STATUS_CHECK = (
    "attendance_status IN ('pending', 'present', 'absent', 'excused')"
)
COMPLETION_STATUS_CHECK = (
    "completion_status IN ('in_progress', 'completed', 'incomplete', 'withdrawn')"
)
REQUEST_STATUS_CHECK = "status IN ('pending', 'submitted', 'revoked')"
RESPONSE_STATUS_CHECK = "status IN ('submitted', 'under_review', 'published')"
PUBLICATION_ACTION_CHECK = (
    "action IN ('review_started', 'remarks_updated', 'published')"
)
GRADE_CHECK = "grade IN ('distinction', 'merit', 'pass', 'fail', 'incomplete')"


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
        "feedback_questionnaire_templates",
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_id", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("questions", sa.JSON(), nullable=False),
        sa.Column(
            "status", sa.String(length=20), server_default="draft", nullable=False
        ),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "status IN ('draft', 'active', 'archived')",
            name=op.f("ck_feedback_questionnaire_templates_status_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f(
                "fk_feedback_questionnaire_templates_course_id_courses"
            ),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            name=op.f(
                "fk_feedback_questionnaire_templates_created_by_id_users"
            ),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint(
            "id", name=op.f("pk_feedback_questionnaire_templates")
        ),
        sa.UniqueConstraint(
            "course_id",
            "version",
            name="feedback_template_version_unique",
        ),
    )
    op.create_index(
        op.f("ix_feedback_questionnaire_templates_course_id"),
        "feedback_questionnaire_templates",
        ["course_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feedback_questionnaire_templates_created_by_id"),
        "feedback_questionnaire_templates",
        ["created_by_id"],
        unique=False,
    )
    op.create_index(
        "ix_feedback_templates_course_status",
        "feedback_questionnaire_templates",
        ["course_id", "status"],
        unique=False,
    )

    op.create_table(
        "course_attendance",
        sa.Column("assignment_id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("officer_id", sa.Uuid(), nullable=False),
        sa.Column("recorded_by_id", sa.Uuid(), nullable=True),
        sa.Column(
            "attendance_status",
            sa.String(length=20),
            server_default="pending",
            nullable=False,
        ),
        sa.Column(
            "completion_status",
            sa.String(length=20),
            server_default="in_progress",
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("remarks", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            ATTENDANCE_STATUS_CHECK,
            name=op.f("ck_course_attendance_attendance_status_valid"),
        ),
        sa.CheckConstraint(
            COMPLETION_STATUS_CHECK,
            name=op.f("ck_course_attendance_completion_status_valid"),
        ),
        sa.CheckConstraint(
            "completion_status <> 'completed' OR completed_at IS NOT NULL",
            name=op.f("ck_course_attendance_completed_at_required"),
        ),
        sa.ForeignKeyConstraint(
            ["assignment_id"],
            ["course_assignments.id"],
            name=op.f("fk_course_attendance_assignment_id_course_assignments"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("fk_course_attendance_course_id_courses"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["officer_id"],
            ["officers.id"],
            name=op.f("fk_course_attendance_officer_id_officers"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by_id"],
            ["users.id"],
            name=op.f("fk_course_attendance_recorded_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_course_attendance")),
        sa.UniqueConstraint(
            "assignment_id", name="course_attendance_assignment_unique"
        ),
    )
    op.create_index(
        op.f("ix_course_attendance_assignment_id"),
        "course_attendance",
        ["assignment_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_attendance_course_id"),
        "course_attendance",
        ["course_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_attendance_officer_id"),
        "course_attendance",
        ["officer_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_attendance_recorded_by_id"),
        "course_attendance",
        ["recorded_by_id"],
        unique=False,
    )
    op.create_index(
        "ix_course_attendance_course_status",
        "course_attendance",
        ["course_id", "attendance_status"],
        unique=False,
    )
    op.create_index(
        "ix_course_attendance_course_completion",
        "course_attendance",
        ["course_id", "completion_status"],
        unique=False,
    )
    op.create_index(
        "ix_course_attendance_officer",
        "course_attendance",
        ["officer_id"],
        unique=False,
    )

    op.create_table(
        "feedback_requests",
        sa.Column("attendance_id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("officer_id", sa.Uuid(), nullable=False),
        sa.Column("template_id", sa.Uuid(), nullable=False),
        sa.Column("token", sa.Uuid(), nullable=False),
        sa.Column(
            "status", sa.String(length=20), server_default="pending", nullable=False
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            REQUEST_STATUS_CHECK,
            name=op.f("ck_feedback_requests_status_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["attendance_id"],
            ["course_attendance.id"],
            name=op.f("fk_feedback_requests_attendance_id_course_attendance"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("fk_feedback_requests_course_id_courses"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["officer_id"],
            ["officers.id"],
            name=op.f("fk_feedback_requests_officer_id_officers"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["template_id"],
            ["feedback_questionnaire_templates.id"],
            name=op.f(
                "fk_feedback_requests_template_id_feedback_questionnaire_templates"
            ),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_feedback_requests")),
        sa.UniqueConstraint("attendance_id", name="feedback_request_attendance_unique"),
        sa.UniqueConstraint("token"),
    )
    op.create_index(
        op.f("ix_feedback_requests_attendance_id"),
        "feedback_requests",
        ["attendance_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feedback_requests_course_id"),
        "feedback_requests",
        ["course_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feedback_requests_officer_id"),
        "feedback_requests",
        ["officer_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feedback_requests_template_id"),
        "feedback_requests",
        ["template_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feedback_requests_token"),
        "feedback_requests",
        ["token"],
        unique=True,
    )
    op.create_index(
        "ix_feedback_requests_course_status",
        "feedback_requests",
        ["course_id", "status"],
        unique=False,
    )

    op.create_table(
        "feedback_responses",
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("officer_id", sa.Uuid(), nullable=False),
        sa.Column("template_id", sa.Uuid(), nullable=False),
        sa.Column("reviewed_by_id", sa.Uuid(), nullable=True),
        sa.Column("published_by_id", sa.Uuid(), nullable=True),
        sa.Column("answers", sa.JSON(), nullable=False),
        sa.Column(
            "status", sa.String(length=20), server_default="submitted", nullable=False
        ),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("internal_remarks", sa.Text(), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            RESPONSE_STATUS_CHECK,
            name=op.f("ck_feedback_responses_status_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("fk_feedback_responses_course_id_courses"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["officer_id"],
            ["officers.id"],
            name=op.f("fk_feedback_responses_officer_id_officers"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["published_by_id"],
            ["users.id"],
            name=op.f("fk_feedback_responses_published_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["feedback_requests.id"],
            name=op.f("fk_feedback_responses_request_id_feedback_requests"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by_id"],
            ["users.id"],
            name=op.f("fk_feedback_responses_reviewed_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["template_id"],
            ["feedback_questionnaire_templates.id"],
            name=op.f(
                "fk_feedback_responses_template_id_feedback_questionnaire_templates"
            ),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_feedback_responses")),
        sa.UniqueConstraint("request_id", name="feedback_response_request_unique"),
    )
    op.create_index(
        op.f("ix_feedback_responses_request_id"),
        "feedback_responses",
        ["request_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feedback_responses_course_id"),
        "feedback_responses",
        ["course_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feedback_responses_officer_id"),
        "feedback_responses",
        ["officer_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feedback_responses_template_id"),
        "feedback_responses",
        ["template_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feedback_responses_reviewed_by_id"),
        "feedback_responses",
        ["reviewed_by_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feedback_responses_published_by_id"),
        "feedback_responses",
        ["published_by_id"],
        unique=False,
    )
    op.create_index(
        "ix_feedback_responses_course_status",
        "feedback_responses",
        ["course_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_feedback_responses_officer",
        "feedback_responses",
        ["officer_id"],
        unique=False,
    )

    op.create_table(
        "feedback_publication_records",
        sa.Column("response_id", sa.Uuid(), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=30), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("actor_name", sa.String(length=150), nullable=False),
        sa.Column("actor_role", sa.String(length=120), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            PUBLICATION_ACTION_CHECK,
            name=op.f("ck_feedback_publication_records_action_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["users.id"],
            name=op.f("fk_feedback_publication_records_actor_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["response_id"],
            ["feedback_responses.id"],
            name=op.f(
                "fk_feedback_publication_records_response_id_feedback_responses"
            ),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "id", name=op.f("pk_feedback_publication_records")
        ),
        sa.UniqueConstraint(
            "response_id",
            "sequence",
            name="feedback_publication_sequence_unique",
        ),
    )
    op.create_index(
        op.f("ix_feedback_publication_records_response_id"),
        "feedback_publication_records",
        ["response_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feedback_publication_records_action"),
        "feedback_publication_records",
        ["action"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feedback_publication_records_actor_id"),
        "feedback_publication_records",
        ["actor_id"],
        unique=False,
    )
    op.create_index(
        "ix_feedback_publication_response_sequence",
        "feedback_publication_records",
        ["response_id", "sequence"],
        unique=False,
    )

    op.create_table(
        "course_grades",
        sa.Column("assignment_id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("officer_id", sa.Uuid(), nullable=False),
        sa.Column("verified_by_id", sa.Uuid(), nullable=True),
        sa.Column("grade", sa.String(length=20), nullable=False),
        sa.Column("score", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("remarks", sa.Text(), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(GRADE_CHECK, name=op.f("ck_course_grades_grade_valid")),
        sa.CheckConstraint(
            "score IS NULL OR (score >= 0 AND score <= 100)",
            name=op.f("ck_course_grades_score_range"),
        ),
        sa.ForeignKeyConstraint(
            ["assignment_id"],
            ["course_assignments.id"],
            name=op.f("fk_course_grades_assignment_id_course_assignments"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("fk_course_grades_course_id_courses"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["officer_id"],
            ["officers.id"],
            name=op.f("fk_course_grades_officer_id_officers"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["verified_by_id"],
            ["users.id"],
            name=op.f("fk_course_grades_verified_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_course_grades")),
        sa.UniqueConstraint("course_id", "officer_id", name="course_grade_unique"),
        sa.UniqueConstraint("assignment_id", name="course_grade_assignment_unique"),
    )
    op.create_index(
        op.f("ix_course_grades_assignment_id"),
        "course_grades",
        ["assignment_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_grades_course_id"),
        "course_grades",
        ["course_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_grades_officer_id"),
        "course_grades",
        ["officer_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_grades_verified_by_id"),
        "course_grades",
        ["verified_by_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_grades_grade"), "course_grades", ["grade"], unique=False
    )
    op.create_index(
        "ix_course_grades_course_grade",
        "course_grades",
        ["course_id", "grade"],
        unique=False,
    )
    op.create_index(
        "ix_course_grades_officer", "course_grades", ["officer_id"], unique=False
    )

    # Existing Phase 5 assignments receive a pending attendance record so the
    # roster is complete immediately after deployment.
    op.execute(
        """
        INSERT INTO course_attendance (
            id, assignment_id, course_id, officer_id, attendance_status,
            completion_status, remarks, created_at, updated_at
        )
        SELECT gen_random_uuid(), ca.id, ca.course_id, ca.officer_id, 'pending',
               'in_progress', '', now(), now()
        FROM course_assignments ca
        WHERE NOT EXISTS (
            SELECT 1 FROM course_attendance a WHERE a.assignment_id = ca.id
        )
        """
    )


def downgrade() -> None:
    op.drop_index("ix_course_grades_officer", table_name="course_grades")
    op.drop_index("ix_course_grades_course_grade", table_name="course_grades")
    op.drop_index(op.f("ix_course_grades_grade"), table_name="course_grades")
    op.drop_index(op.f("ix_course_grades_verified_by_id"), table_name="course_grades")
    op.drop_index(op.f("ix_course_grades_officer_id"), table_name="course_grades")
    op.drop_index(op.f("ix_course_grades_course_id"), table_name="course_grades")
    op.drop_index(op.f("ix_course_grades_assignment_id"), table_name="course_grades")
    op.drop_table("course_grades")

    op.drop_index(
        "ix_feedback_publication_response_sequence",
        table_name="feedback_publication_records",
    )
    op.drop_index(
        op.f("ix_feedback_publication_records_actor_id"),
        table_name="feedback_publication_records",
    )
    op.drop_index(
        op.f("ix_feedback_publication_records_action"),
        table_name="feedback_publication_records",
    )
    op.drop_index(
        op.f("ix_feedback_publication_records_response_id"),
        table_name="feedback_publication_records",
    )
    op.drop_table("feedback_publication_records")

    op.drop_index("ix_feedback_responses_officer", table_name="feedback_responses")
    op.drop_index(
        "ix_feedback_responses_course_status", table_name="feedback_responses"
    )
    op.drop_index(
        op.f("ix_feedback_responses_published_by_id"), table_name="feedback_responses"
    )
    op.drop_index(
        op.f("ix_feedback_responses_reviewed_by_id"), table_name="feedback_responses"
    )
    op.drop_index(
        op.f("ix_feedback_responses_template_id"), table_name="feedback_responses"
    )
    op.drop_index(
        op.f("ix_feedback_responses_officer_id"), table_name="feedback_responses"
    )
    op.drop_index(
        op.f("ix_feedback_responses_course_id"), table_name="feedback_responses"
    )
    op.drop_index(
        op.f("ix_feedback_responses_request_id"), table_name="feedback_responses"
    )
    op.drop_table("feedback_responses")

    op.drop_index(
        "ix_feedback_requests_course_status", table_name="feedback_requests"
    )
    op.drop_index(op.f("ix_feedback_requests_token"), table_name="feedback_requests")
    op.drop_index(
        op.f("ix_feedback_requests_template_id"), table_name="feedback_requests"
    )
    op.drop_index(
        op.f("ix_feedback_requests_officer_id"), table_name="feedback_requests"
    )
    op.drop_index(
        op.f("ix_feedback_requests_course_id"), table_name="feedback_requests"
    )
    op.drop_index(
        op.f("ix_feedback_requests_attendance_id"), table_name="feedback_requests"
    )
    op.drop_table("feedback_requests")

    op.drop_index(
        "ix_course_attendance_officer", table_name="course_attendance"
    )
    op.drop_index(
        "ix_course_attendance_course_completion", table_name="course_attendance"
    )
    op.drop_index(
        "ix_course_attendance_course_status", table_name="course_attendance"
    )
    op.drop_index(
        op.f("ix_course_attendance_recorded_by_id"), table_name="course_attendance"
    )
    op.drop_index(
        op.f("ix_course_attendance_officer_id"), table_name="course_attendance"
    )
    op.drop_index(
        op.f("ix_course_attendance_course_id"), table_name="course_attendance"
    )
    op.drop_index(
        op.f("ix_course_attendance_assignment_id"), table_name="course_attendance"
    )
    op.drop_table("course_attendance")

    op.drop_index(
        "ix_feedback_templates_course_status",
        table_name="feedback_questionnaire_templates",
    )
    op.drop_index(
        op.f("ix_feedback_questionnaire_templates_created_by_id"),
        table_name="feedback_questionnaire_templates",
    )
    op.drop_index(
        op.f("ix_feedback_questionnaire_templates_course_id"),
        table_name="feedback_questionnaire_templates",
    )
    op.drop_table("feedback_questionnaire_templates")
