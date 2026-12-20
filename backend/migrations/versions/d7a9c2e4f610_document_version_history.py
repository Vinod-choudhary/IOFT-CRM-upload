"""Add immutable version history to central CRM documents.

Revision ID: d7a9c2e4f610
Revises: c4d8a1f730b2
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "d7a9c2e4f610"
down_revision: Union[str, Sequence[str], None] = "c4d8a1f730b2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "crm_document_versions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("document_id", sa.Integer(), sa.ForeignKey("crm_documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=500), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("mime_type", sa.String(length=150), nullable=False),
        sa.Column("change_description", sa.Text(), nullable=True),
        sa.Column("uploaded_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("document_id", "version_number", name="uq_crm_document_version_number"),
        sa.UniqueConstraint("storage_key", name="uq_crm_document_versions_storage_key"),
    )
    op.create_index("ix_crm_document_versions_document_id", "crm_document_versions", ["document_id"])
    # Preserve every pre-versioning document as its initial immutable version.
    op.execute(sa.text("""INSERT INTO crm_document_versions
        (document_id, version_number, original_filename, storage_key, file_size, mime_type, change_description, uploaded_by_id, uploaded_at)
        SELECT id, 1, original_filename, storage_key, file_size, mime_type,
               'Initial version migrated from the existing document record.', uploaded_by_id, uploaded_at
        FROM crm_documents"""))


def downgrade() -> None:
    op.drop_index("ix_crm_document_versions_document_id", table_name="crm_document_versions")
    op.drop_table("crm_document_versions")
