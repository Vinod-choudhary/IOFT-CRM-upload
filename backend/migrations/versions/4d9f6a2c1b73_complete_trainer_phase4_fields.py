"""complete phase 4 trainer fields

Revision ID: 4d9f6a2c1b73
Revises: e2c6a9f4d781
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "4d9f6a2c1b73"
down_revision: Union[str, Sequence[str], None] = "e2c6a9f4d781"
branch_labels = None
depends_on = None


def upgrade() -> None:

    # --------------------------------------------------
    # 1. Trainer additional fields
    # --------------------------------------------------

    op.add_column(
        "trainers",
        sa.Column("specialisation", sa.String(150), nullable=True),
        schema="public",
    )

    op.add_column(
        "trainers",
        sa.Column("internal_notes", sa.Text(), nullable=True),
        schema="public",
    )

    op.add_column(
        "trainers",
        sa.Column("created_by_id", sa.Integer(), nullable=True),
        schema="public",
    )

    op.create_foreign_key(
        "fk_trainers_created_by_id_users",
        "trainers",
        "users",
        ["created_by_id"],
        ["id"],
        source_schema="public",
        referent_schema="public",
    )

    # --------------------------------------------------
    # 2. Trainer availability
    # --------------------------------------------------

    op.add_column(
        "trainer_availability",
        sa.Column(
            "availability_status",
            sa.String(30),
            nullable=False,
            server_default="AVAILABLE",
        ),
        schema="public",
    )

    op.add_column(
        "trainer_availability",
        sa.Column(
            "preferred_location",
            sa.String(200),
            nullable=True,
        ),
        schema="public",
    )

    op.add_column(
        "trainer_availability",
        sa.Column(
            "willing_to_travel",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        schema="public",
    )

    op.add_column(
        "trainer_availability",
        sa.Column(
            "available_regions",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'::json"),
        ),
        schema="public",
    )

    op.create_check_constraint(
        "check_trainer_availability_status",
        "trainer_availability",
        """
        availability_status IN (
            'AVAILABLE',
            'PARTIALLY_AVAILABLE',
            'UNAVAILABLE'
        )
        """,
        schema="public",
    )

    # --------------------------------------------------
    # 3. Qualification supporting documents
    # --------------------------------------------------

    op.add_column(
        "trainer_qualifications",
        sa.Column(
            "supporting_document_id",
            sa.Integer(),
            nullable=True,
        ),
        schema="public",
    )

    op.create_unique_constraint(
        "uq_trainer_qualification_supporting_document",
        "trainer_qualifications",
        ["supporting_document_id"],
        schema="public",
    )

    op.create_foreign_key(
        "fk_trainer_qualification_supporting_document",
        "trainer_qualifications",
        "trainer_documents",
        ["supporting_document_id"],
        ["id"],
        ondelete="SET NULL",
        source_schema="public",
        referent_schema="public",
    )


def downgrade() -> None:

    # --------------------------------------------------
    # 1. Qualification supporting documents
    # --------------------------------------------------

    op.drop_constraint(
        "fk_trainer_qualification_supporting_document",
        "trainer_qualifications",
        type_="foreignkey",
        schema="public",
    )

    op.drop_constraint(
        "uq_trainer_qualification_supporting_document",
        "trainer_qualifications",
        type_="unique",
        schema="public",
    )

    op.drop_column(
        "trainer_qualifications",
        "supporting_document_id",
        schema="public",
    )

    # --------------------------------------------------
    # 2. Trainer availability
    # --------------------------------------------------

    op.drop_constraint(
        "check_trainer_availability_status",
        "trainer_availability",
        type_="check",
        schema="public",
    )

    op.drop_column(
        "trainer_availability",
        "available_regions",
        schema="public",
    )

    op.drop_column(
        "trainer_availability",
        "willing_to_travel",
        schema="public",
    )

    op.drop_column(
        "trainer_availability",
        "preferred_location",
        schema="public",
    )

    op.drop_column(
        "trainer_availability",
        "availability_status",
        schema="public",
    )

    # --------------------------------------------------
    # 3. Trainer additional fields
    # --------------------------------------------------

    op.drop_constraint(
        "fk_trainers_created_by_id_users",
        "trainers",
        type_="foreignkey",
        schema="public",
    )

    op.drop_column(
        "trainers",
        "created_by_id",
        schema="public",
    )

    op.drop_column(
        "trainers",
        "internal_notes",
        schema="public",
    )

    op.drop_column(
        "trainers",
        "specialisation",
        schema="public",
    )