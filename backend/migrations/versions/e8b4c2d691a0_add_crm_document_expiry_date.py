"""Add optional expiry dates to central CRM documents.

Revision ID: e8b4c2d691a0
Revises: d7a9c2e4f610
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "e8b4c2d691a0"
down_revision: Union[str, Sequence[str], None] = "d7a9c2e4f610"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("crm_documents", sa.Column("expiry_date", sa.Date(), nullable=True))
    op.create_index("ix_crm_documents_expiry_date", "crm_documents", ["expiry_date"])


def downgrade() -> None:
    op.drop_index("ix_crm_documents_expiry_date", table_name="crm_documents")
    op.drop_column("crm_documents", "expiry_date")
