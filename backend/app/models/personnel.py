"""Personnel reference data, officer records, and career history."""

from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

RANK_CATEGORIES = ("commissioned", "non_commissioned")
PROMOTION_TYPES = ("substantive", "acting", "brevet")


class Rank(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ranks"
    __table_args__ = (
        CheckConstraint(
            "category IN ('commissioned', 'non_commissioned')",
            name="category_valid",
        ),
    )

    code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    abbreviation: Mapped[str] = mapped_column(String(20), nullable=False)
    category: Mapped[str] = mapped_column(String(30), nullable=False, default="commissioned")
    precedence: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)

    def __repr__(self) -> str:
        return f"<Rank {self.code}>"


class Corps(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "corps"

    code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")

    def __repr__(self) -> str:
        return f"<Corps {self.code}>"


class Department(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "departments"

    code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")

    def __repr__(self) -> str:
        return f"<Department {self.code}>"


class Unit(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Formation, unit, or training institution in the Army order of battle."""

    __tablename__ = "units"

    code: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    unit_type: Mapped[str] = mapped_column(String(40), nullable=False)
    location: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    parent_unit_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("units.id", ondelete="RESTRICT"), nullable=True, index=True
    )

    parent: Mapped[Unit | None] = relationship(
        remote_side="Unit.id", back_populates="children", lazy="joined"
    )
    children: Mapped[list[Unit]] = relationship(back_populates="parent")

    def __repr__(self) -> str:
        return f"<Unit {self.code}>"


class OfficerType(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Commissioning or entry category for an officer, including legacy types."""

    __tablename__ = "officer_types"

    code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )

    def __repr__(self) -> str:
        return f"<OfficerType {self.code}>"


class Officer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "officers"
    __table_args__ = (
        CheckConstraint(
            "gender IS NULL OR gender IN ('male', 'female')",
            name="gender_valid",
        ),
        Index("ix_officers_rank_corps", "rank_id", "corps_id"),
        Index("ix_officers_corps_rank_active", "corps_id", "rank_id", "is_active"),
        Index("ix_officers_active_last_name", "is_active", "last_name"),
    )

    service_number: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, index=True)
    intake_number: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    middle_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)

    email: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=True, index=True)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    gender: Mapped[str | None] = mapped_column(String(20), nullable=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    state_of_origin: Mapped[str | None] = mapped_column(String(60), nullable=True)
    nationality: Mapped[str] = mapped_column(
        String(60), nullable=False, default="Nigerian", server_default="Nigerian"
    )

    rank_id: Mapped[UUID] = mapped_column(
        ForeignKey("ranks.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    corps_id: Mapped[UUID] = mapped_column(
        ForeignKey("corps.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    department_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    unit_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("units.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    officer_type_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("officer_types.id", ondelete="SET NULL"), nullable=True, index=True
    )
    current_appointment: Mapped[str | None] = mapped_column(String(150), nullable=True)

    date_commissioned: Mapped[date | None] = mapped_column(Date, nullable=True)
    date_of_last_promotion: Mapped[date | None] = mapped_column(Date, nullable=True)

    user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
        index=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    rank: Mapped[Rank] = relationship(lazy="selectin")
    corps: Mapped[Corps] = relationship(lazy="selectin")
    department: Mapped[Department | None] = relationship(lazy="selectin")
    unit: Mapped[Unit | None] = relationship(lazy="selectin")
    officer_type: Mapped[OfficerType | None] = relationship(lazy="selectin")

    rank_history: Mapped[list[RankHistory]] = relationship(
        back_populates="officer",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="RankHistory.effective_date.desc()",
    )
    promotion_history: Mapped[list[PromotionHistory]] = relationship(
        back_populates="officer",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="PromotionHistory.effective_date.desc()",
    )
    posting_history: Mapped[list[PostingHistory]] = relationship(
        back_populates="officer",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="PostingHistory.start_date.desc()",
    )
    qualifications: Mapped[list[Qualification]] = relationship(
        back_populates="officer",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Qualification.year_obtained.desc()",
    )

    @property
    def full_name(self) -> str:
        parts = [self.first_name, self.middle_name, self.last_name]
        return " ".join(part for part in parts if part).strip()

    def __repr__(self) -> str:
        return f"<Officer {self.service_number}>"


class RankHistory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Append-only record of every rank an officer has held."""

    __tablename__ = "rank_history"
    __table_args__ = (Index("ix_rank_history_officer_effective", "officer_id", "effective_date"),)

    officer_id: Mapped[UUID] = mapped_column(
        ForeignKey("officers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rank_id: Mapped[UUID] = mapped_column(
        ForeignKey("ranks.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    reference: Mapped[str | None] = mapped_column(String(150), nullable=True)
    remarks: Mapped[str] = mapped_column(Text, nullable=False, default="")

    officer: Mapped[Officer] = relationship(back_populates="rank_history")
    rank: Mapped[Rank] = relationship(lazy="selectin")


class PromotionHistory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Append-only promotion events with their authority and type."""

    __tablename__ = "promotion_history"
    __table_args__ = (
        CheckConstraint(
            "promotion_type IN ('substantive', 'acting', 'brevet')",
            name="promotion_type_valid",
        ),
        Index("ix_promotion_history_officer_effective", "officer_id", "effective_date"),
    )

    officer_id: Mapped[UUID] = mapped_column(
        ForeignKey("officers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_rank_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("ranks.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    to_rank_id: Mapped[UUID] = mapped_column(
        ForeignKey("ranks.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    promotion_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="substantive", server_default="substantive"
    )
    authority: Mapped[str | None] = mapped_column(String(150), nullable=True)
    remarks: Mapped[str] = mapped_column(Text, nullable=False, default="")

    officer: Mapped[Officer] = relationship(back_populates="promotion_history")
    from_rank: Mapped[Rank | None] = relationship(foreign_keys=[from_rank_id], lazy="selectin")
    to_rank: Mapped[Rank] = relationship(foreign_keys=[to_rank_id], lazy="selectin")


class PostingHistory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Append-only posting and appointment records.

    A current posting has no end date. When an officer is reposted, the previous
    record is closed exactly once and a new record is appended.
    """

    __tablename__ = "posting_history"
    __table_args__ = (
        CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date >= start_date",
            name="posting_dates_valid",
        ),
        Index("ix_posting_history_officer_start", "officer_id", "start_date"),
    )

    officer_id: Mapped[UUID] = mapped_column(
        ForeignKey("officers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    unit_id: Mapped[UUID] = mapped_column(
        ForeignKey("units.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    appointment: Mapped[str] = mapped_column(String(150), nullable=False, default="")
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    remarks: Mapped[str] = mapped_column(Text, nullable=False, default="")

    officer: Mapped[Officer] = relationship(back_populates="posting_history")
    unit: Mapped[Unit] = relationship(lazy="selectin")


class Qualification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "qualifications"
    __table_args__ = (Index("ix_qualifications_officer_year", "officer_id", "year_obtained"),)

    officer_id: Mapped[UUID] = mapped_column(
        ForeignKey("officers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    qualification: Mapped[str] = mapped_column(String(150), nullable=False)
    field_of_study: Mapped[str | None] = mapped_column(String(150), nullable=True)
    institution: Mapped[str] = mapped_column(String(200), nullable=False)
    year_obtained: Mapped[int | None] = mapped_column(Integer, nullable=True)
    grade: Mapped[str | None] = mapped_column(String(60), nullable=True)

    officer: Mapped[Officer] = relationship(back_populates="qualifications")


__all__ = [
    "RANK_CATEGORIES",
    "PROMOTION_TYPES",
    "Corps",
    "Department",
    "Officer",
    "OfficerType",
    "PostingHistory",
    "PromotionHistory",
    "Qualification",
    "Rank",
    "RankHistory",
    "Unit",
]
