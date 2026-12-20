from datetime import datetime, timezone

from sqlalchemy import (
    String,
    Integer,
    DateTime,
    ForeignKey,
    Text,
    JSON,
    CheckConstraint,
    Index,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class TrainerIdentityRequest(Base):
    __tablename__ = "trainer_identity_requests"

    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED', 'CANCELLED')",
            name="check_trainer_identity_request_status",
        ),
        CheckConstraint(
            "otp_attempts >= 0",
            name="check_trainer_identity_otp_attempts",
        ),
        CheckConstraint(
            "otp_send_count >= 0",
            name="check_trainer_identity_otp_send_count",
        ),
        Index(
            "ix_trainer_identity_requests_trainer_status",
            "trainer_id",
            "status",
        ),
        Index(
            "ix_trainer_identity_requests_created_at",
            "created_at",
        ),
        # Only one pending identity request per trainer.
        Index(
            "uq_trainer_identity_one_pending_per_trainer",
            "trainer_id",
            unique=True,
            postgresql_where=text("status = 'PENDING'"),
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    trainer_id: Mapped[int] = mapped_column(
        ForeignKey("trainers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    requested_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    requested_full_name: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    requested_email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    requested_phone: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    # Email OTP verification.
    otp_hash: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    otp_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    otp_attempts: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    otp_send_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    otp_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Request review status.
    status: Mapped[str] = mapped_column(
        String(20),
        default="PENDING",
        nullable=False,
    )

    reviewed_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    review_note: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # Original values when the request was submitted.
    previous_values: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )