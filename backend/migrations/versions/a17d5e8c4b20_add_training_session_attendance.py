"""Add session-level attendance counts.

Revision ID: a17d5e8c4b20
Revises: 9c4f2a7b1d30
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a17d5e8c4b20"
down_revision: Union[str, Sequence[str], None] = "9c4f2a7b1d30"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "training_attendance",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "training_session_id",
            sa.Integer(),
            sa.ForeignKey("training_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("enrolled_count", sa.Integer(), nullable=False),
        sa.Column("present_count", sa.Integer(), nullable=False),
        sa.Column("absent_count", sa.Integer(), nullable=False),
        sa.Column("remarks", sa.Text(), nullable=True),
        sa.Column("recorded_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("training_session_id", name="uq_training_attendance_session"),
        sa.CheckConstraint("enrolled_count >= 0", name="check_attendance_enrolled_count"),
        sa.CheckConstraint("present_count >= 0", name="check_attendance_present_count"),
        sa.CheckConstraint("absent_count >= 0", name="check_attendance_absent_count"),
        sa.CheckConstraint(
            "present_count + absent_count = enrolled_count",
            name="check_attendance_total",
        ),
    )
    op.create_index(
        "ix_training_attendance_training_session_id",
        "training_attendance",
        ["training_session_id"],
    )
    op.create_index("ix_training_attendance_id", "training_attendance", ["id"])


def downgrade() -> None:
    op.drop_index("ix_training_attendance_id", table_name="training_attendance")
    op.drop_index(
        "ix_training_attendance_training_session_id",
        table_name="training_attendance",
    )
    op.drop_table("training_attendance")
