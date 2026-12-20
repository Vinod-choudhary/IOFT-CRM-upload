"""add profile photo metadata

Revision ID: e2c6a9f4d781
Revises: b7c4e91a2d60
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e2c6a9f4d781"
down_revision: Union[str, Sequence[str], None] = "b7c4e91a2d60"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for table_name in ("users", "trainers"):
        op.add_column(
            table_name,
            sa.Column("photo_storage_key", sa.String(length=255), nullable=True),
            schema="public",
        )
        op.add_column(
            table_name,
            sa.Column("photo_mime_type", sa.String(length=50), nullable=True),
            schema="public",
        )
        op.add_column(
            table_name,
            sa.Column("photo_updated_at", sa.DateTime(timezone=True), nullable=True),
            schema="public",
        )


def downgrade() -> None:
    for table_name in ("trainers", "users"):
        op.drop_column(table_name, "photo_updated_at", schema="public")
        op.drop_column(table_name, "photo_mime_type", schema="public")
        op.drop_column(table_name, "photo_storage_key", schema="public")
