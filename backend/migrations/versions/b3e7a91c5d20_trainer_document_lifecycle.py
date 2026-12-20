"""Add trainer document metadata, expiry and archive lifecycle.

Revision ID: b3e7a91c5d20
Revises: 6a2d9f4c81b7
"""
from alembic import op
import sqlalchemy as sa

revision = "b3e7a91c5d20"
down_revision = "6a2d9f4c81b7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("trainer_documents", sa.Column("title", sa.String(length=255), nullable=True))
    op.add_column("trainer_documents", sa.Column("description", sa.Text(), nullable=True))
    op.add_column("trainer_documents", sa.Column("document_status", sa.String(length=30), nullable=False, server_default="ACTIVE"))
    op.add_column("trainer_documents", sa.Column("expires_on", sa.Date(), nullable=True))
    op.add_column("trainer_documents", sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True))
    op.execute(sa.text("UPDATE trainer_documents SET title = original_filename WHERE title IS NULL"))
    op.alter_column("trainer_documents", "title", nullable=False)
    op.create_check_constraint(
        "check_trainer_document_status", "trainer_documents",
        "document_status IN ('ACTIVE', 'ARCHIVED', 'EXPIRED', 'PENDING_VERIFICATION', 'VERIFIED', 'REJECTED', 'SUPERSEDED')"
    )
    op.create_index("ix_trainer_documents_document_status", "trainer_documents", ["document_status"])
    op.create_index("ix_trainer_documents_expires_on", "trainer_documents", ["expires_on"])


def downgrade() -> None:
    op.drop_index("ix_trainer_documents_expires_on", table_name="trainer_documents")
    op.drop_index("ix_trainer_documents_document_status", table_name="trainer_documents")
    op.drop_constraint("check_trainer_document_status", "trainer_documents", type_="check")
    op.drop_column("trainer_documents", "archived_at")
    op.drop_column("trainer_documents", "expires_on")
    op.drop_column("trainer_documents", "document_status")
    op.drop_column("trainer_documents", "description")
    op.drop_column("trainer_documents", "title")
