"""merge whatsapp and password reset migration heads

Revision ID: 8adeee7b3dff
Revises: b7c2d4e6f810, c7f3a91d2e60
Create Date: 2026-12-23 12:56:08.355002

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8adeee7b3dff'
down_revision: Union[str, Sequence[str], None] = ('b7c2d4e6f810', 'c7f3a91d2e60')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
