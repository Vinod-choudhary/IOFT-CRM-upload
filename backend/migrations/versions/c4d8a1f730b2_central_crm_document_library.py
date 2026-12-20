"""Create centralized CRM document metadata library.

Revision ID: c4d8a1f730b2
Revises: b3e7a91c5d20
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "c4d8a1f730b2"
down_revision: Union[str, Sequence[str], None] = "b3e7a91c5d20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "crm_documents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("document_name", sa.String(length=200), nullable=False),
        sa.Column("category", sa.String(length=60), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("related_module", sa.String(length=40), nullable=False),
        sa.Column("related_record_id", sa.Integer(), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=500), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("mime_type", sa.String(length=150), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="ACTIVE"),
        sa.Column("uploaded_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("archived_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.CheckConstraint("file_size > 0", name="check_crm_document_file_size"),
        sa.CheckConstraint("status IN ('ACTIVE', 'ARCHIVED', 'PENDING_VERIFICATION', 'VERIFIED', 'REJECTED', 'EXPIRED', 'SUPERSEDED')", name="check_crm_document_status"),
        sa.UniqueConstraint("storage_key", name="uq_crm_documents_storage_key"),
    )
    for column in ("document_name", "category", "related_module", "related_record_id", "status"):
        op.create_index(f"ix_crm_documents_{column}", "crm_documents", [column])


def downgrade() -> None:
    for column in ("status", "related_record_id", "related_module", "category", "document_name"):
        op.drop_index(f"ix_crm_documents_{column}", table_name="crm_documents")
    op.drop_table("crm_documents")
