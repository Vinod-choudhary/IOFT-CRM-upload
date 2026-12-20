"""Track trainer acceptance or rejection of assignments.

Revision ID: 9c4f2a7b1d30
Revises: e8b4c2d691a0
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "9c4f2a7b1d30"
down_revision: Union[str, Sequence[str], None] = "e8b4c2d691a0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "trainer_assignments",
        sa.Column(
            "confirmation_status",
            sa.String(length=20),
            nullable=False,
            server_default="PENDING",
        ),
    )
    op.add_column(
        "trainer_assignments",
        sa.Column("confirmation_responded_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "trainer_assignments",
        sa.Column("confirmation_remarks", sa.Text(), nullable=True),
    )
    op.create_index(
        "ix_trainer_assignments_confirmation_status",
        "trainer_assignments",
        ["confirmation_status"],
    )
    op.create_check_constraint(
        "check_trainer_assignment_confirmation_status",
        "trainer_assignments",
        "confirmation_status IN ('PENDING', 'ACCEPTED', 'REJECTED')",
    )
    op.alter_column("trainer_assignments", "confirmation_status", server_default=None)


def downgrade() -> None:
    op.drop_constraint(
        "check_trainer_assignment_confirmation_status",
        "trainer_assignments",
        type_="check",
    )
    op.drop_index(
        "ix_trainer_assignments_confirmation_status",
        table_name="trainer_assignments",
    )
    op.drop_column("trainer_assignments", "confirmation_remarks")
    op.drop_column("trainer_assignments", "confirmation_responded_at")
    op.drop_column("trainer_assignments", "confirmation_status")
