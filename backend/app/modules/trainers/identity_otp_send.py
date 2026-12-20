from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class TrainerIdentityOTPSend(Base):
    __tablename__ = "trainer_identity_otp_sends"

    __table_args__ = (
        Index(
            "ix_trainer_identity_otp_sends_user_sent",
            "user_id",
            "sent_at",
        ),
        Index(
            "ix_trainer_identity_otp_sends_request",
            "request_id",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    request_id: Mapped[int] = mapped_column(
        ForeignKey(
            "trainer_identity_requests.id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey(
            "users.id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )

    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )