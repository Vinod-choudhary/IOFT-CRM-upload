"""Add WhatsApp contact and consent fields to users.

Revision ID: b7c2d4e6f810
Revises: f16f2122501c
Create Date: 2026-12-23
"""
from alembic import op
import sqlalchemy as sa

revision = "b7c2d4e6f810"
down_revision = "f16f2122501c"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("whatsapp_phone", sa.String(length=20), nullable=True))
    op.add_column("users", sa.Column("whatsapp_opt_in", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("users", sa.Column("whatsapp_consent_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_users_whatsapp_phone", "users", ["whatsapp_phone"], unique=True)
    op.alter_column("users", "whatsapp_opt_in", server_default=None)


def downgrade() -> None:
    op.drop_index("ix_users_whatsapp_phone", table_name="users")
    op.drop_column("users", "whatsapp_consent_at")
    op.drop_column("users", "whatsapp_opt_in")
    op.drop_column("users", "whatsapp_phone")
