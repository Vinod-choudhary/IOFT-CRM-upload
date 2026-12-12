"""expand institution contact details

Revision ID: 0837f5da47a4
Revises: 1e4a96889522
Create Date: 2026-12-09 10:17:26.718233

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Revision identifiers, used by Alembic.
revision: str = "0837f5da47a4"
down_revision: Union[str, Sequence[str], None] = "1e4a96889522"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    op.add_column(
        "institution_contacts",
        sa.Column(
            "department",
            sa.String(length=100),
            nullable=True,
        ),
    )

    op.add_column(
        "institution_contacts",
        sa.Column(
            "alternate_phone",
            sa.String(length=20),
            nullable=True,
        ),
    )

    op.add_column(
        "institution_contacts",
        sa.Column(
            "preferred_communication",
            sa.String(length=30),
            nullable=True,
        ),
    )

    op.add_column(
        "institution_contacts",
        sa.Column(
            "decision_making_authority",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )

    op.add_column(
        "institution_contacts",
        sa.Column(
            "contact_status",
            sa.String(length=20),
            server_default="ACTIVE",
            nullable=False,
        ),
    )

    op.add_column(
        "institution_contacts",
        sa.Column(
            "notes",
            sa.Text(),
            nullable=True,
        ),
    )

    op.create_check_constraint(
        "ck_institution_contact_status",
        "institution_contacts",
        "contact_status IN ('ACTIVE', 'INACTIVE')",
    )

    op.create_index(
        op.f("ix_institution_contacts_contact_status"),
        "institution_contacts",
        ["contact_status"],
        unique=False,
    )

    op.create_index(
        op.f("ix_institution_contacts_full_name"),
        "institution_contacts",
        ["full_name"],
        unique=False,
    )

    op.create_index(
        op.f("ix_institution_contacts_is_primary"),
        "institution_contacts",
        ["is_primary"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""

    op.drop_index(
        op.f("ix_institution_contacts_is_primary"),
        table_name="institution_contacts",
    )

    op.drop_index(
        op.f("ix_institution_contacts_full_name"),
        table_name="institution_contacts",
    )

    op.drop_index(
        op.f("ix_institution_contacts_contact_status"),
        table_name="institution_contacts",
    )

    op.drop_constraint(
        "ck_institution_contact_status",
        "institution_contacts",
        type_="check",
    )

    op.drop_column("institution_contacts", "notes")
    op.drop_column("institution_contacts", "contact_status")
    op.drop_column("institution_contacts", "decision_making_authority")
    op.drop_column("institution_contacts", "preferred_communication")
    op.drop_column("institution_contacts", "alternate_phone")
    op.drop_column("institution_contacts", "department")