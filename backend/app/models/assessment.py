"""Attendance, feedback questionnaires, publication audit, and course grades."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.courses import Course
from app.models.personnel import Officer
from app.models.user import User
from app.models.workflow import CourseAssignment

ATTENDANCE_STATUSES = ("pending", "present", "absent", "excused")
COMPLETION_STATUSES = ("in_progress", "completed", "incomplete", "withdrawn")
FEEDBACK_REQUEST_STATUSES = ("pending", "submitted", "revoked")
FEEDBACK_RESPONSE_STATUSES = ("submitted", "under_review", "published")
FEEDBACK_PUBLICATION_ACTIONS = (
    "review_started",
    "remarks_updated",
    "answers_edited",
    "published",
)
FEEDBACK_QUESTION_TYPES = ("rating", "text", "choice")
COURSE_GRADES = ("distinction", "merit", "pass", "fail", "incomplete")

_ATTENDANCE_SQL = ", ".join(f"'{value}'" for value in ATTENDANCE_STATUSES)
_COMPLETION_SQL = ", ".join(f"'{value}'" for value in COMPLETION_STATUSES)
_REQUEST_STATUS_SQL = ", ".join(f"'{value}'" for value in FEEDBACK_REQUEST_STATUSES)
_RESPONSE_STATUS_SQL = ", ".join(f"'{value}'" for value in FEEDBACK_RESPONSE_STATUSES)
_PUBLICATION_ACTION_SQL = ", ".join(
    f"'{value}'" for value in FEEDBACK_PUBLICATION_ACTIONS
)
_GRADE_SQL = ", ".join(f"'{value}'" for value in COURSE_GRADES)
_QUESTION_TYPE_SQL = ", ".join(f"'{value}'" for value in FEEDBACK_QUESTION_TYPES)


class CourseAttendance(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One attendance and completion record per course assignment.

    The record is created with the assignment so the course roster is always
    complete; marking completion is what issues the feedback link.
    """

    __tablename__ = "course_attendance"
    __table_args__ = (
        UniqueConstraint("assignment_id", name="course_attendance_assignment_unique"),
        CheckConstraint(
            f"attendance_status IN ({_ATTENDANCE_SQL})",
            name="attendance_status_valid",
        ),
        CheckConstraint(
            f"completion_status IN ({_COMPLETION_SQL})",
            name="completion_status_valid",
        ),
        CheckConstraint(
            "completion_status <> 'completed' OR completed_at IS NOT NULL",
            name="completed_at_required",
        ),
        Index("ix_course_attendance_course_status", "course_id", "attendance_status"),
        Index(
            "ix_course_attendance_course_completion", "course_id", "completion_status"
        ),
        Index("ix_course_attendance_officer", "officer_id"),
    )

    assignment_id: Mapped[UUID] = mapped_column(
        ForeignKey("course_assignments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    officer_id: Mapped[UUID] = mapped_column(
        ForeignKey("officers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recorded_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    attendance_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", server_default="pending"
    )
    completion_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="in_progress", server_default="in_progress"
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    recorded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    remarks: Mapped[str] = mapped_column(Text, nullable=False, default="")

    assignment: Mapped[CourseAssignment] = relationship(lazy="selectin")
    course: Mapped[Course] = relationship(lazy="selectin")
    officer: Mapped[Officer] = relationship(lazy="selectin")
    recorded_by: Mapped[User | None] = relationship(lazy="selectin")
    feedback_request: Mapped[FeedbackRequest | None] = relationship(
        back_populates="attendance", uselist=False, lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<CourseAttendance {self.assignment_id} {self.completion_status}>"


class FeedbackQuestionnaireTemplate(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Versioned questionnaire instrument published against a course."""

    __tablename__ = "feedback_questionnaire_templates"
    __table_args__ = (
        UniqueConstraint("course_id", "version", name="feedback_template_version_unique"),
        CheckConstraint(
            "status IN ('draft', 'active', 'archived')", name="status_valid"
        ),
        Index("ix_feedback_templates_course_status", "course_id", "status"),
    )

    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    instructions: Mapped[str] = mapped_column(Text, nullable=False, default="")
    questions: Mapped[list[dict[str, object]]] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="draft", server_default="draft"
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    course: Mapped[Course] = relationship(lazy="selectin")
    created_by: Mapped[User | None] = relationship(lazy="selectin")

    def __repr__(self) -> str:
        return f"<FeedbackTemplate {self.course_id} v{self.version} {self.status}>"


class FeedbackRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Secure, time-limited, single-use feedback link issued on completion."""

    __tablename__ = "feedback_requests"
    __table_args__ = (
        UniqueConstraint("attendance_id", name="feedback_request_attendance_unique"),
        CheckConstraint(
            f"status IN ({_REQUEST_STATUS_SQL})", name="status_valid"
        ),
        Index("ix_feedback_requests_course_status", "course_id", "status"),
    )

    attendance_id: Mapped[UUID] = mapped_column(
        ForeignKey("course_attendance.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    officer_id: Mapped[UUID] = mapped_column(
        ForeignKey("officers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    template_id: Mapped[UUID] = mapped_column(
        ForeignKey("feedback_questionnaire_templates.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    token: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), nullable=False, unique=True, index=True
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", server_default="pending"
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    attendance: Mapped[CourseAttendance] = relationship(
        back_populates="feedback_request"
    )
    course: Mapped[Course] = relationship(lazy="selectin")
    officer: Mapped[Officer] = relationship(lazy="selectin")
    template: Mapped[FeedbackQuestionnaireTemplate] = relationship(lazy="selectin")
    response: Mapped[FeedbackResponse | None] = relationship(
        back_populates="request", uselist=False, lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<FeedbackRequest {self.officer_id} {self.status}>"


class FeedbackResponse(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Officer submission awaiting administrative review and publication."""

    __tablename__ = "feedback_responses"
    __table_args__ = (
        UniqueConstraint("request_id", name="feedback_response_request_unique"),
        CheckConstraint(
            f"status IN ({_RESPONSE_STATUS_SQL})", name="status_valid"
        ),
        Index("ix_feedback_responses_course_status", "course_id", "status"),
        Index("ix_feedback_responses_officer", "officer_id"),
    )

    request_id: Mapped[UUID] = mapped_column(
        ForeignKey("feedback_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    officer_id: Mapped[UUID] = mapped_column(
        ForeignKey("officers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    template_id: Mapped[UUID] = mapped_column(
        ForeignKey("feedback_questionnaire_templates.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    reviewed_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    published_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    answers: Mapped[list[dict[str, object]]] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="submitted", server_default="submitted"
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    internal_remarks: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    request: Mapped[FeedbackRequest] = relationship(back_populates="response")
    course: Mapped[Course] = relationship(lazy="selectin")
    officer: Mapped[Officer] = relationship(lazy="selectin")
    template: Mapped[FeedbackQuestionnaireTemplate] = relationship(lazy="selectin")
    reviewed_by: Mapped[User | None] = relationship(
        foreign_keys=[reviewed_by_id], lazy="selectin"
    )
    published_by: Mapped[User | None] = relationship(
        foreign_keys=[published_by_id], lazy="selectin"
    )
    publication_records: Mapped[list[FeedbackPublicationRecord]] = relationship(
        back_populates="response",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="FeedbackPublicationRecord.sequence",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<FeedbackResponse {self.officer_id} {self.status}>"


class FeedbackPublicationRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Append-only audit of review and publication actions."""

    __tablename__ = "feedback_publication_records"
    __table_args__ = (
        CheckConstraint(
            f"action IN ({_PUBLICATION_ACTION_SQL})", name="action_valid"
        ),
        UniqueConstraint(
            "response_id", "sequence", name="feedback_publication_sequence_unique"
        ),
        Index(
            "ix_feedback_publication_response_sequence",
            "response_id",
            "sequence",
        ),
    )

    response_id: Mapped[UUID] = mapped_column(
        ForeignKey("feedback_responses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    actor_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_name: Mapped[str] = mapped_column(String(150), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    comment: Mapped[str] = mapped_column(Text, nullable=False, default="")

    response: Mapped[FeedbackResponse] = relationship(back_populates="publication_records")
    actor: Mapped[User | None] = relationship(lazy="selectin")

    def __repr__(self) -> str:
        return f"<FeedbackPublicationRecord {self.response_id} {self.action}>"


class CourseGrade(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Verified final grade recorded against an officer's course assignment."""

    __tablename__ = "course_grades"
    __table_args__ = (
        UniqueConstraint("course_id", "officer_id", name="course_grade_unique"),
        UniqueConstraint("assignment_id", name="course_grade_assignment_unique"),
        CheckConstraint(f"grade IN ({_GRADE_SQL})", name="grade_valid"),
        CheckConstraint(
            "score IS NULL OR (score >= 0 AND score <= 100)", name="score_range"
        ),
        Index("ix_course_grades_course_grade", "course_id", "grade"),
        Index("ix_course_grades_officer", "officer_id"),
    )

    assignment_id: Mapped[UUID] = mapped_column(
        ForeignKey("course_assignments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    officer_id: Mapped[UUID] = mapped_column(
        ForeignKey("officers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    verified_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    grade: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    remarks: Mapped[str] = mapped_column(Text, nullable=False, default="")
    verified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    assignment: Mapped[CourseAssignment] = relationship(lazy="selectin")
    course: Mapped[Course] = relationship(lazy="selectin")
    officer: Mapped[Officer] = relationship(lazy="selectin")
    verified_by: Mapped[User | None] = relationship(lazy="selectin")

    def __repr__(self) -> str:
        return f"<CourseGrade {self.course_id}:{self.officer_id} {self.grade}>"


__all__ = [
    "ATTENDANCE_STATUSES",
    "COMPLETION_STATUSES",
    "COURSE_GRADES",
    "FEEDBACK_PUBLICATION_ACTIONS",
    "FEEDBACK_QUESTION_TYPES",
    "FEEDBACK_REQUEST_STATUSES",
    "FEEDBACK_RESPONSE_STATUSES",
    "CourseAttendance",
    "CourseGrade",
    "FeedbackPublicationRecord",
    "FeedbackQuestionnaireTemplate",
    "FeedbackRequest",
    "FeedbackResponse",
]
