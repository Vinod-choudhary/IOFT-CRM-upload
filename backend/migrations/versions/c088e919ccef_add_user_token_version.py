"""add user token version

Revision ID: c088e919ccef
Revises: b8bba4346f09
Create Date: 2026-12-04 19:23:57.512584

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c088e919ccef'
down_revision: Union[str, Sequence[str], None] = 'b8bba4346f09'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    # Add token_version to existing users.
    # Existing records receive the value 0.

    op.add_column(
        'users',
        sa.Column(
            'token_version',
            sa.Integer(),
            nullable=False,
            server_default=sa.text('0'),
        )
    )

    # Remove the database-level default after existing
    # records have received their initial value.

    op.alter_column(
        'users',
        'token_version',
        server_default=None,
    )


def downgrade() -> None:
    """Downgrade schema."""

    # Remove only the token_version column.

    op.drop_column(
        'users',
        'token_version',
    )