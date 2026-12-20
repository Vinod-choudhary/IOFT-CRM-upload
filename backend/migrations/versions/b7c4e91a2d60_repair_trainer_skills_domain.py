"""repair missing trainer skills technical domain column

Revision ID: b7c4e91a2d60
Revises: a14d5e9c7001
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b7c4e91a2d60"
down_revision: Union[str, Sequence[str], None] = "a14d5e9c7001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "trainer_skills",
        sa.Column(
            "technical_domain",
            sa.String(length=150),
            nullable=True,
        ),
        schema="public",
    )


def downgrade() -> None:
    op.drop_column(
        "trainer_skills",
        "technical_domain",
        schema="public",
    )