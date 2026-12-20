"""merge agreements and CRM migration heads

Revision ID: ab17196373d7
Revises: agr00120261219, b26e9a4d7c31
Create Date: 2026-12-19 17:09:37.279517

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ab17196373d7'
down_revision: Union[str, Sequence[str], None] = ('agr00120261219', 'b26e9a4d7c31')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
