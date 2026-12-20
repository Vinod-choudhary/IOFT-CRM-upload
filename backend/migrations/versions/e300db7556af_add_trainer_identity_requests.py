"""add trainer identity requests and email outbox

Revision ID: e300db7556af
Revises: 4d9f6a2c1b73
Create Date: 2026-12-16 13:27:18.436802
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e300db7556af"
down_revision: Union[str, Sequence[str], None] = "4d9f6a2c1b73"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:

    # ==================================================
    # 1. TRAINER IDENTITY REQUESTS
    # ==================================================

    op.create_table(
        "trainer_identity_requests",

        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("trainer_id", sa.Integer(), nullable=False),
        sa.Column("requested_by_user_id", sa.Integer(), nullable=False),

        sa.Column("requested_full_name", sa.String(length=150), nullable=True),
        sa.Column("requested_email", sa.String(length=255), nullable=True),
        sa.Column("requested_phone", sa.String(length=20), nullable=True),

        sa.Column("otp_hash", sa.String(length=255), nullable=True),
        sa.Column("otp_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("otp_attempts", sa.Integer(), nullable=False),
        sa.Column("otp_send_count", sa.Integer(), nullable=False),
        sa.Column("otp_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True),

        sa.Column("status", sa.String(length=20), nullable=False),

        sa.Column("reviewed_by_user_id", sa.Integer(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_note", sa.Text(), nullable=True),

        sa.Column("previous_values", sa.JSON(), nullable=False),

        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),

        sa.CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED', 'CANCELLED')",
            name="check_trainer_identity_request_status",
        ),

        sa.CheckConstraint(
            "otp_attempts >= 0",
            name="check_trainer_identity_otp_attempts",
        ),

        sa.CheckConstraint(
            "otp_send_count >= 0",
            name="check_trainer_identity_otp_send_count",
        ),

        sa.ForeignKeyConstraint(
            ["requested_by_user_id"],
            ["users.id"],
            ondelete="RESTRICT",
        ),

        sa.ForeignKeyConstraint(
            ["reviewed_by_user_id"],
            ["users.id"],
            ondelete="SET NULL",
        ),

        sa.ForeignKeyConstraint(
            ["trainer_id"],
            ["trainers.id"],
            ondelete="CASCADE",
        ),

        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_trainer_identity_requests_created_at",
        "trainer_identity_requests",
        ["created_at"],
        unique=False,
    )

    op.create_index(
        "ix_trainer_identity_requests_id",
        "trainer_identity_requests",
        ["id"],
        unique=False,
    )

    op.create_index(
        "ix_trainer_identity_requests_trainer_id",
        "trainer_identity_requests",
        ["trainer_id"],
        unique=False,
    )

    op.create_index(
        "ix_trainer_identity_requests_trainer_status",
        "trainer_identity_requests",
        ["trainer_id", "status"],
        unique=False,
    )

    op.create_index(
        "uq_trainer_identity_one_pending_per_trainer",
        "trainer_identity_requests",
        ["trainer_id"],
        unique=True,
        postgresql_where=sa.text("status = 'PENDING'"),
    )

    # ==================================================
    # 2. TRAINER IDENTITY OTP SEND HISTORY
    # ==================================================

    op.create_table(
        "trainer_identity_otp_sends",

        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("request_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),

        sa.ForeignKeyConstraint(
            ["request_id"],
            ["trainer_identity_requests.id"],
            ondelete="CASCADE",
        ),

        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),

        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_trainer_identity_otp_sends_id",
        "trainer_identity_otp_sends",
        ["id"],
        unique=False,
    )

    op.create_index(
        "ix_trainer_identity_otp_sends_request",
        "trainer_identity_otp_sends",
        ["request_id"],
        unique=False,
    )

    op.create_index(
        "ix_trainer_identity_otp_sends_user_sent",
        "trainer_identity_otp_sends",
        ["user_id", "sent_at"],
        unique=False,
    )

    # ==================================================
    # 3. EMAIL OUTBOX
    # ==================================================

    op.create_table(
        "email_outbox",

        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("recipient", sa.String(length=255), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),

        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default="PENDING",
        ),

        sa.Column(
            "attempts",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),

        sa.Column("last_error", sa.Text(), nullable=True),

        sa.Column(
            "scheduled_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.CheckConstraint(
            "status IN ('PENDING', 'PROCESSING', 'SENT', 'FAILED')",
            name="check_email_outbox_status",
        ),

        sa.CheckConstraint(
            "attempts >= 0",
            name="check_email_outbox_attempts",
        ),

        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_email_outbox_id",
        "email_outbox",
        ["id"],
        unique=False,
    )

    op.create_index(
        "ix_email_outbox_recipient",
        "email_outbox",
        ["recipient"],
        unique=False,
    )

    op.create_index(
        "ix_email_outbox_status",
        "email_outbox",
        ["status"],
        unique=False,
    )

    op.create_index(
        "ix_email_outbox_status_scheduled",
        "email_outbox",
        ["status", "scheduled_at"],
        unique=False,
    )


def downgrade() -> None:

    # ==================================================
    # 1. REMOVE EMAIL OUTBOX
    # ==================================================

    op.drop_index(
        "ix_email_outbox_status_scheduled",
        table_name="email_outbox",
    )

    op.drop_index(
        "ix_email_outbox_status",
        table_name="email_outbox",
    )

    op.drop_index(
        "ix_email_outbox_recipient",
        table_name="email_outbox",
    )

    op.drop_index(
        "ix_email_outbox_id",
        table_name="email_outbox",
    )

    op.drop_table("email_outbox")

    # ==================================================
    # 2. REMOVE OTP SEND HISTORY
    # ==================================================

    op.drop_index(
        "ix_trainer_identity_otp_sends_user_sent",
        table_name="trainer_identity_otp_sends",
    )

    op.drop_index(
        "ix_trainer_identity_otp_sends_request",
        table_name="trainer_identity_otp_sends",
    )

    op.drop_index(
        "ix_trainer_identity_otp_sends_id",
        table_name="trainer_identity_otp_sends",
    )

    op.drop_table("trainer_identity_otp_sends")

    # ==================================================
    # 3. REMOVE TRAINER IDENTITY REQUESTS
    # ==================================================

    op.drop_index(
        "uq_trainer_identity_one_pending_per_trainer",
        table_name="trainer_identity_requests",
    )

    op.drop_index(
        "ix_trainer_identity_requests_trainer_status",
        table_name="trainer_identity_requests",
    )

    op.drop_index(
        "ix_trainer_identity_requests_trainer_id",
        table_name="trainer_identity_requests",
    )

    op.drop_index(
        "ix_trainer_identity_requests_id",
        table_name="trainer_identity_requests",
    )

    op.drop_index(
        "ix_trainer_identity_requests_created_at",
        table_name="trainer_identity_requests",
    )

    op.drop_table("trainer_identity_requests")