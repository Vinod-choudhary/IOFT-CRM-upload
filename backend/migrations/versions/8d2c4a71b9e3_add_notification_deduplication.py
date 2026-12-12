"""add notification deduplication key

Revision ID: 8d2c4a71b9e3
Revises: 47dca94b2e31
Create Date: 2026-12-12
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "8d2c4a71b9e3"
down_revision: Union[str, Sequence[str], None] = "47dca94b2e31"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "notifications",
        sa.Column("dedupe_key", sa.String(length=200), nullable=True),
    )
    op.create_index(
        "uq_notifications_dedupe_key",
        "notifications",
        ["dedupe_key"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        "uq_notifications_dedupe_key",
        table_name="notifications",
    )
    op.drop_column("notifications", "dedupe_key")
