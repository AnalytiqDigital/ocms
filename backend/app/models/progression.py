"""Mandatory career-progression rules and cohort gap analysis inputs.

A rule states that an officer holding a rank must complete a particular course
within a number of months of reaching that rank. The gap analysis compares the
rule against the officer's tenure, so ``time_in_rank`` is derived from
``Officer.date_of_last_promotion`` (falling back to the most recent rank-history
entry, then the commissioning date) rather than stored.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.courses import Course
from app.models.personnel import Rank


class CareerProgressionRule(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """The mandatory course an officer must hold at each rank, and by when."""

    __tablename__ = "career_progression_rules"
    __table_args__ = (
        UniqueConstraint("rank_id", "course_id", name="career_rule_unique"),
        CheckConstraint(
            "max_time_in_rank_months > 0", name="max_time_in_rank_positive"
        ),
    )

    rank_id: Mapped[UUID] = mapped_column(
        ForeignKey("ranks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    max_time_in_rank_months: Mapped[int] = mapped_column(
        Integer, nullable=False, default=24, server_default="24"
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )

    rank: Mapped[Rank] = relationship(lazy="selectin")
    course: Mapped[Course] = relationship(lazy="selectin")

    def __repr__(self) -> str:
        return f"<CareerProgressionRule {self.rank_id}:{self.course_id}>"


__all__ = ["CareerProgressionRule"]
