"""Officer course history and automated eligibility assessment records."""

from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.courses import Course
from app.models.personnel import Officer
from app.models.user import User

OFFICER_COURSE_STATUSES = ("completed", "in_progress", "failed", "withdrawn")

ELIGIBILITY_CATEGORIES = (
    "eligible",
    "not_eligible",
    "pending_verification",
    "exception_approved",
)

ELIGIBILITY_CHECK_STATUSES = ("pass", "fail", "pending", "info")

_COURSE_STATUS_SQL = ", ".join(f"'{value}'" for value in OFFICER_COURSE_STATUSES)
_CATEGORY_SQL = ", ".join(f"'{value}'" for value in ELIGIBILITY_CATEGORIES)


class OfficerCourseRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Attendance and completion history used to verify prerequisites."""

    __tablename__ = "officer_course_records"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({_COURSE_STATUS_SQL})", name="status_valid"
        ),
        CheckConstraint(
            "source IN ('onboarding', 'attendance', 'legacy_certificate', 'manual', 'imported')",
            name="source_valid",
        ),
        CheckConstraint(
            "status <> 'completed' OR completion_date IS NOT NULL",
            name="completion_date_required",
        ),
        UniqueConstraint(
            "source_attendance_id",
            name="course_record_source_attendance_unique",
        ),
        Index(
            "ix_officer_course_records_officer_course", "officer_id", "course_id"
        ),
        Index("ix_officer_course_records_course_status", "course_id", "status"),
    )

    officer_id: Mapped[UUID] = mapped_column(
        ForeignKey("officers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    source: Mapped[str] = mapped_column(
        String(30), nullable=False, default="manual", server_default="manual"
    )
    source_attendance_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(
            "course_attendance.id",
            name="fk_officer_course_records_attendance",
            ondelete="SET NULL",
        ),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="completed", server_default="completed"
    )
    completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    grade: Mapped[str | None] = mapped_column(String(20), nullable=True)
    remarks: Mapped[str] = mapped_column(Text, nullable=False, default="")

    officer: Mapped[Officer] = relationship(lazy="selectin")
    course: Mapped[Course] = relationship(lazy="selectin")

    def __repr__(self) -> str:
        return f"<OfficerCourseRecord {self.officer_id}:{self.course_id} {self.status}>"


class CourseEligibilityEvaluation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Latest persisted outcome of the rules engine for one officer and course."""

    __tablename__ = "course_eligibility_evaluations"
    __table_args__ = (
        UniqueConstraint("course_id", "officer_id", name="course_evaluation_unique"),
        CheckConstraint(f"category IN ({_CATEGORY_SQL})", name="category_valid"),
        CheckConstraint(
            "length(trim(decision_reason)) > 0", name="decision_reason_present"
        ),
        Index(
            "ix_course_evaluations_course_category", "course_id", "category"
        ),
    )

    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    officer_id: Mapped[UUID] = mapped_column(
        ForeignKey("officers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    decision_reason: Mapped[str] = mapped_column(Text, nullable=False)
    exception_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    exception_approved_by: Mapped[str | None] = mapped_column(String(150), nullable=True)
    exception_approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    checks: Mapped[list[dict[str, str]]] = mapped_column(JSON, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    evaluated_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    officer: Mapped[Officer] = relationship(lazy="selectin")
    evaluated_by: Mapped[User | None] = relationship(lazy="selectin")

    def __repr__(self) -> str:
        return f"<CourseEligibilityEvaluation {self.officer_id} {self.category}>"


class CourseEligibilityException(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Append-only audit record of an authorised eligibility waiver."""

    __tablename__ = "course_eligibility_exceptions"
    __table_args__ = (
        CheckConstraint("length(trim(reason)) >= 10", name="reason_min_length"),
        Index(
            "ix_course_exceptions_course_officer", "course_id", "officer_id"
        ),
    )

    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    officer_id: Mapped[UUID] = mapped_column(
        ForeignKey("officers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    approved_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    course: Mapped[Course] = relationship(lazy="selectin")
    officer: Mapped[Officer] = relationship(lazy="selectin")
    approved_by: Mapped[User | None] = relationship(lazy="selectin")

    def __repr__(self) -> str:
        return f"<CourseEligibilityException {self.officer_id}>"


__all__ = [
    "ELIGIBILITY_CATEGORIES",
    "ELIGIBILITY_CHECK_STATUSES",
    "OFFICER_COURSE_STATUSES",
    "CourseEligibilityEvaluation",
    "CourseEligibilityException",
    "OfficerCourseRecord",
]
