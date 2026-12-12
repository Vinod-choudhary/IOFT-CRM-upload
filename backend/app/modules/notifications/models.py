from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class Notification(Base):
    __tablename__ = "notifications"

    __table_args__ = (
        CheckConstraint(
            "status IN ('ACTIVE', 'CLEARED')",
            name="check_notification_status",
        ),
        CheckConstraint(
            "(is_read AND read_at IS NOT NULL) OR "
            "(NOT is_read AND read_at IS NULL)",
            name="check_notification_read_timestamp",
        ),
        Index(
            "ix_notifications_recipient_created_at",
            "recipient_user_id",
            "created_at",
        ),
        Index(
            "ix_notifications_recipient_status_read",
            "recipient_user_id",
            "status",
            "is_read",
        ),
        Index(
            "uq_notifications_dedupe_key",
            "dedupe_key",
            unique=True,
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    recipient_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    title: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    message: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    category: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    related_entity_type: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    related_entity_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    dedupe_key: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="ACTIVE",
        server_default=text("'ACTIVE'"),
    )

    is_read: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("CURRENT_TIMESTAMP"),
    )

    read_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    recipient = relationship(
        "User",
        foreign_keys=[recipient_user_id],
    )
