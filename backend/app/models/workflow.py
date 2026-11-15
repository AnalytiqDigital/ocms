"""Nomination workflow records, audit history, and course assignments."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.courses import Course
from app.models.personnel import Officer
from app.models.user import User

NOMINATION_STATUSES = (
    "draft",
    "submitted",
    "under_review",
    "recommended",
    "approved",
    "rejected",
    "returned_for_correction",
    "withdrawn",
)

NOMINATION_ACTIONS = (
    "created",
    "submitted",
    "review_started",
    "recommended",
    "approved",
    "rejected",
    "returned",
    "withdrawn",
    "override_injected",
    "override_removed",
)

ASSIGNMENT_STATUSES = ("assigned", "completed", "cancelled")

# A rejected or withdrawn nomination frees the officer to be nominated again;
# every other status still occupies the (course, officer) pair.
ACTIVE_NOMINATION_STATUSES = (
    "draft",
    "submitted",
    "under_review",
    "recommended",
    "returned_for_correction",
    "approved",
)

_NOMINATION_STATUS_SQL = ", ".join(f"'{value}'" for value in NOMINATION_STATUSES)
_NOMINATION_ACTION_SQL = ", ".join(f"'{value}'" for value in NOMINATION_ACTIONS)
_ASSIGNMENT_STATUS_SQL = ", ".join(f"'{value}'" for value in ASSIGNMENT_STATUSES)
_ACTIVE_NOMINATION_SQL = ", ".join(
    f"'{value}'" for value in ACTIVE_NOMINATION_STATUSES
)


class CourseNomination(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A request to place one officer on one course.

    The current status is the workflow position. Every transition is appended
    to :class:`NominationApprovalHistory` so the decision trail is immutable.
    """

    __tablename__ = "course_nominations"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({_NOMINATION_STATUS_SQL})", name="status_valid"
        ),
        CheckConstraint(
            "length(trim(justification)) >= 10", name="justification_min_length"
        ),
        CheckConstraint(
            "eligibility_category IN ('eligible', 'exception_approved')",
            name="eligibility_snapshot_valid",
        ),
        Index("ix_course_nominations_course_status", "course_id", "status"),
        Index("ix_course_nominations_officer_status", "officer_id", "status"),
        Index("ix_course_nominations_status_updated", "status", "updated_at"),
        Index(
            "uq_course_nominations_active",
            "course_id",
            "officer_id",
            unique=True,
            postgresql_where=text(f"status IN ({_ACTIVE_NOMINATION_SQL})"),
            sqlite_where=text(f"status IN ({_ACTIVE_NOMINATION_SQL})"),
        ),
    )

    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    officer_id: Mapped[UUID] = mapped_column(
        ForeignKey("officers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    nominated_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    approved_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="draft", server_default="draft", index=True
    )
    justification: Mapped[str] = mapped_column(Text, nullable=False)
    decision_comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    eligibility_category: Mapped[str] = mapped_column(String(30), nullable=False)
    eligibility_reason: Mapped[str] = mapped_column(Text, nullable=False)

    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    review_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    withdrawn_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    course: Mapped[Course] = relationship(lazy="selectin")
    officer: Mapped[Officer] = relationship(lazy="selectin")
    nominated_by: Mapped[User | None] = relationship(
        foreign_keys=[nominated_by_id], lazy="selectin"
    )
    approved_by: Mapped[User | None] = relationship(
        foreign_keys=[approved_by_id], lazy="selectin"
    )
    history: Mapped[list[NominationApprovalHistory]] = relationship(
        back_populates="nomination",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="NominationApprovalHistory.sequence",
        lazy="selectin",
    )
    assignment: Mapped[CourseAssignment | None] = relationship(
        back_populates="nomination", uselist=False, lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<CourseNomination {self.course_id}:{self.officer_id} {self.status}>"


class NominationApprovalHistory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Append-only audit entry for every nomination decision or action."""

    __tablename__ = "nomination_approval_history"
    __table_args__ = (
        CheckConstraint(
            f"action IN ({_NOMINATION_ACTION_SQL})", name="action_valid"
        ),
        UniqueConstraint(
            "nomination_id", "sequence", name="nomination_history_sequence_unique"
        ),
        Index(
            "ix_nomination_history_nomination_sequence",
            "nomination_id",
            "sequence",
        ),
    )

    nomination_id: Mapped[UUID] = mapped_column(
        ForeignKey("course_nominations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    from_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    actor_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_name: Mapped[str] = mapped_column(String(150), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    comment: Mapped[str] = mapped_column(Text, nullable=False, default="")

    nomination: Mapped[CourseNomination] = relationship(back_populates="history")
    actor: Mapped[User | None] = relationship(lazy="selectin")

    def __repr__(self) -> str:
        return f"<NominationApprovalHistory {self.nomination_id} {self.action}>"


class CourseAssignment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Final roster entry created automatically when a nomination is approved."""

    __tablename__ = "course_assignments"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({_ASSIGNMENT_STATUS_SQL})", name="status_valid"
        ),
        UniqueConstraint(
            "course_id", "officer_id", name="course_assignment_unique"
        ),
        Index("ix_course_assignments_course_status", "course_id", "status"),
        Index("ix_course_assignments_officer_status", "officer_id", "status"),
    )

    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    officer_id: Mapped[UUID] = mapped_column(
        ForeignKey("officers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    nomination_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("course_nominations.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
        index=True,
    )
    assigned_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="assigned", server_default="assigned"
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    remarks: Mapped[str] = mapped_column(Text, nullable=False, default="")

    course: Mapped[Course] = relationship(lazy="selectin")
    officer: Mapped[Officer] = relationship(lazy="selectin")
    nomination: Mapped[CourseNomination | None] = relationship(
        back_populates="assignment"
    )
    assigned_by: Mapped[User | None] = relationship(lazy="selectin")

    def __repr__(self) -> str:
        return f"<CourseAssignment {self.course_id}:{self.officer_id} {self.status}>"


__all__ = [
    "ACTIVE_NOMINATION_STATUSES",
    "ASSIGNMENT_STATUSES",
    "NOMINATION_ACTIONS",
    "NOMINATION_STATUSES",
    "CourseAssignment",
    "CourseNomination",
    "NominationApprovalHistory",
]
