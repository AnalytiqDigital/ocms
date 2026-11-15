"""two-factor authentication fields on user accounts

Revision ID: 0011_two_factor
Revises: 0010_audit_partitions
Create Date: 2026-11-14 14:00:00.000000

TOTP secrets are stored Fernet-encrypted in ``totp_secret``. ``totp_enabled_at``
stays NULL until the user proves possession of the authenticator, so a pending
enrolment can never satisfy login. ``totp_last_counter`` records the last
accepted 30-second step to reject replayed codes.
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0011_two_factor"
down_revision: str | None = "0010_audit_partitions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("totp_secret", sa.String(length=255), nullable=True))
    op.add_column(
        "users",
        sa.Column("totp_enabled_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("users", sa.Column("totp_last_counter", sa.BigInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "totp_last_counter")
    op.drop_column("users", "totp_enabled_at")
    op.drop_column("users", "totp_secret")
