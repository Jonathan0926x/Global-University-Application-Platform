"""mvp_auth_password_fields

Revision ID: b8d4f2e91c05
Revises: a3c7e9f1b420
Create Date: 2026-12-20 13:00:00.000000

Adds nullable self-hosted authentication fields (password hash, role, password reset token)
to `users` while preserving all existing Clerk/mock user rows cleanly.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b8d4f2e91c05"
down_revision: Union[str, None] = "a3c7e9f1b420"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("password_hash", sa.String(255), nullable=True))
    op.add_column(
        "users",
        sa.Column("role", sa.String(30), nullable=False, server_default="student"),
    )
    op.add_column("users", sa.Column("password_reset_token_hash", sa.String(128), nullable=True))
    op.add_column(
        "users",
        sa.Column("password_reset_expires_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("users", "password_reset_expires_at")
    op.drop_column("users", "password_reset_token_hash")
    op.drop_column("users", "role")
    op.drop_column("users", "password_hash")
