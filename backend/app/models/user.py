"""User account model."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.permissions import RoleCode
from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.rbac import Role, user_roles


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    rank: Mapped[str | None] = mapped_column(String(60), nullable=True)
    service_number: Mapped[str | None] = mapped_column(String(50), nullable=True, unique=True)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Fernet-encrypted TOTP secret; never serialised to clients.
    totp_secret: Mapped[str | None] = mapped_column(String(255), nullable=True)
    totp_enabled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Last accepted time step; blocks replay of a code inside its window.
    totp_last_counter: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    roles: Mapped[list[Role]] = relationship(
        secondary=user_roles,
        lazy="selectin",
        order_by=Role.name,
    )

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def two_factor_enabled(self) -> bool:
        return self.totp_enabled_at is not None

    @property
    def role_codes(self) -> set[str]:
        return {role.code for role in self.roles}

    @property
    def permission_codes(self) -> set[str]:
        return {permission.code for role in self.roles for permission in role.permissions}

    def has_permission(self, permission_code: str) -> bool:
        if RoleCode.SUPER_ADMIN.value in self.role_codes:
            return True
        return permission_code in self.permission_codes

    def __repr__(self) -> str:
        return f"<User {self.email}>"


__all__ = ["User"]
