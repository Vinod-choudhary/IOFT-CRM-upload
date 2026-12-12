"""add institution contact archiving

Revision ID: 1e4a96889522
Revises: f16f2122501c
Create Date: 2026-12-08 17:02:35.136294

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '1e4a96889522'
down_revision: Union[str, Sequence[str], None] = 'f16f2122501c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    op.add_column(
        'institution_contacts',
        sa.Column(
            'archived_at',
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""

    op.drop_column(
        'institution_contacts',
        'archived_at',
    )