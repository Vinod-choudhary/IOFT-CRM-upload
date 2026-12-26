"""Add administrator-mediated password recovery requests."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c7f3a91d2e60"
down_revision: Union[str, Sequence[str], None] = "ab17196373d7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "password_reset_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("method", sa.String(length=30), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="PENDING"),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_by_user_id", sa.Integer(), nullable=True),
        sa.Column("request_ip", sa.String(length=64), nullable=True),
        sa.Column("user_agent", sa.String(length=500), nullable=True),
        sa.CheckConstraint("method IN ('EMAIL', 'CRM_NOTIFICATION')", name="check_password_reset_method"),
        sa.CheckConstraint("status IN ('PENDING', 'COMPLETED', 'EXPIRED', 'CANCELLED')", name="check_password_reset_status"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["completed_by_user_id"], ["users.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_password_reset_requests_user_id", "password_reset_requests", ["user_id"])
    op.create_index("ix_password_reset_status_expiry", "password_reset_requests", ["status", "expires_at"])
    op.create_index("ix_password_reset_user_created", "password_reset_requests", ["user_id", "requested_at"])


def downgrade() -> None:
    op.drop_index("ix_password_reset_user_created", table_name="password_reset_requests")
    op.drop_index("ix_password_reset_status_expiry", table_name="password_reset_requests")
    op.drop_index("ix_password_reset_requests_user_id", table_name="password_reset_requests")
    op.drop_table("password_reset_requests")
