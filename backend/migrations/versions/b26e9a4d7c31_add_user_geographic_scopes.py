"""Add configurable user geographical access scopes.

Revision ID: b26e9a4d7c31
Revises: a17d5e8c4b20
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "b26e9a4d7c31"
down_revision: Union[str, Sequence[str], None] = "a17d5e8c4b20"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "user_geographic_scopes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("country", sa.String(100), nullable=True),
        sa.Column("state", sa.String(100), nullable=True),
        sa.Column("district", sa.String(100), nullable=True),
        sa.Column("city", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "country", "state", "district", "city", name="uq_user_geographic_scope_location"),
    )
    op.create_index("ix_user_geographic_scopes_id", "user_geographic_scopes", ["id"])
    op.create_index("ix_user_geographic_scopes_user_id", "user_geographic_scopes", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_user_geographic_scopes_user_id", table_name="user_geographic_scopes")
    op.drop_index("ix_user_geographic_scopes_id", table_name="user_geographic_scopes")
    op.drop_table("user_geographic_scopes")
