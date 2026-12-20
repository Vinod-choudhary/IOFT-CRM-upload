"""phase 4 trainer management foundation

Revision ID: a14d5e9c7001
Revises: 8d2c4a71b9e3
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a14d5e9c7001"
down_revision: Union[str, Sequence[str], None] = "8d2c4a71b9e3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Trainer profile fields
    op.add_column("trainers", sa.Column("trainer_code", sa.String(30), nullable=True))
    op.add_column("trainers", sa.Column("alternate_phone", sa.String(20), nullable=True))
    op.add_column("trainers", sa.Column("city", sa.String(100), nullable=True))
    op.add_column("trainers", sa.Column("state", sa.String(100), nullable=True))
    op.add_column("trainers", sa.Column("country", sa.String(100), nullable=True))
    op.add_column("trainers", sa.Column("address", sa.Text(), nullable=True))
    op.add_column("trainers", sa.Column("organisation", sa.String(200), nullable=True))
    op.add_column("trainers", sa.Column("designation", sa.String(150), nullable=True))
    op.add_column("trainers", sa.Column("lifecycle_status", sa.String(20), nullable=True))
    op.add_column("trainers", sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("trainers", sa.Column("archived_by_id", sa.Integer(), nullable=True))
    op.add_column("trainers", sa.Column("archive_reason", sa.Text(), nullable=True))

    op.create_foreign_key(
        "fk_trainers_archived_by",
        "trainers",
        "users",
        ["archived_by_id"],
        ["id"],
    )

    # Backfill existing trainers
    op.execute(
        """
        UPDATE trainers
        SET
            trainer_code = 'TRN-' || lpad(
                id::text,
                GREATEST(6, length(id::text)),
                '0'
            ),
            lifecycle_status = CASE
                WHEN is_active THEN 'ACTIVE'
                ELSE 'INACTIVE'
            END
        """
    )

    op.alter_column("trainers", "trainer_code", nullable=False)
    op.alter_column("trainers", "lifecycle_status", nullable=False)

    op.create_unique_constraint(
        "uq_trainers_trainer_code",
        "trainers",
        ["trainer_code"],
    )

    op.create_check_constraint(
        "check_trainer_lifecycle_status",
        "trainers",
        "lifecycle_status IN ('ACTIVE', 'INACTIVE', 'ARCHIVED')",
    )

    op.create_check_constraint(
        "check_trainer_active_lifecycle_consistency",
        "trainers",
        "(lifecycle_status = 'ACTIVE') = is_active",
    )

    op.create_check_constraint(
        "check_trainer_archive_metadata",
        "trainers",
        """
        lifecycle_status <> 'ARCHIVED'
        OR (archived_at IS NOT NULL AND archived_by_id IS NOT NULL)
        """,
    )

    op.create_index(
        "ix_trainers_lifecycle_status",
        "trainers",
        ["lifecycle_status"],
    )

    # Qualifications
    # technical_domain is intentionally added by migration b7c4e91a2d60.
    op.create_table(
        "trainer_qualifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("trainer_id", sa.Integer(), nullable=False),
        sa.Column("record_type", sa.String(20), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("issuing_organisation", sa.String(255)),
        sa.Column("credential_number", sa.String(150)),
        sa.Column("issued_on", sa.Date()),
        sa.Column("expires_on", sa.Date()),
        sa.Column("notes", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["trainer_id"], ["trainers.id"]),
        sa.CheckConstraint(
            "record_type IN ('QUALIFICATION', 'CERTIFICATION')",
            name="check_trainer_qualification_type",
        ),
        sa.CheckConstraint(
            "expires_on IS NULL OR issued_on IS NULL OR expires_on >= issued_on",
            name="check_trainer_qualification_dates",
        ),
    )

    op.create_index(
        "uq_trainer_qualification_title",
        "trainer_qualifications",
        ["trainer_id", "record_type", sa.text("lower(title)")],
        unique=True,
    )

    op.create_index(
        "ix_trainer_qualifications_trainer_id",
        "trainer_qualifications",
        ["trainer_id"],
    )

    # Trainer documents
    op.create_table(
        "trainer_documents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("trainer_id", sa.Integer(), nullable=False),
        sa.Column("document_type", sa.String(50), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("storage_key", sa.String(500), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("mime_type", sa.String(150), nullable=False),
        sa.Column("uploaded_by_id", sa.Integer(), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["trainer_id"], ["trainers.id"]),
        sa.ForeignKeyConstraint(["uploaded_by_id"], ["users.id"]),
        sa.CheckConstraint(
            "file_size > 0",
            name="check_trainer_document_file_size",
        ),
        sa.UniqueConstraint(
            "storage_key",
            name="uq_trainer_documents_storage_key",
        ),
    )

    op.create_index(
        "ix_trainer_documents_trainer_id",
        "trainer_documents",
        ["trainer_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_trainer_documents_trainer_id",
        table_name="trainer_documents",
    )
    op.drop_table("trainer_documents")

    op.drop_index(
        "ix_trainer_qualifications_trainer_id",
        table_name="trainer_qualifications",
    )
    op.drop_index(
        "uq_trainer_qualification_title",
        table_name="trainer_qualifications",
    )
    op.drop_table("trainer_qualifications")

    op.drop_index(
        "ix_trainers_lifecycle_status",
        table_name="trainers",
    )

    op.drop_constraint(
        "check_trainer_archive_metadata",
        "trainers",
        type_="check",
    )
    op.drop_constraint(
        "check_trainer_active_lifecycle_consistency",
        "trainers",
        type_="check",
    )
    op.drop_constraint(
        "check_trainer_lifecycle_status",
        "trainers",
        type_="check",
    )
    op.drop_constraint(
        "uq_trainers_trainer_code",
        "trainers",
        type_="unique",
    )
    op.drop_constraint(
        "fk_trainers_archived_by",
        "trainers",
        type_="foreignkey",
    )

    columns = [
        "archive_reason",
        "archived_by_id",
        "archived_at",
        "lifecycle_status",
        "designation",
        "organisation",
        "address",
        "country",
        "state",
        "city",
        "alternate_phone",
        "trainer_code",
    ]

    for column in columns:
        op.drop_column("trainers", column)