from datetime import date, datetime, timezone, time

from sqlalchemy import (
    String,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Text,
    CheckConstraint,
    Time,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class TrainingSession(Base):
    __tablename__ = "training_sessions"

    __table_args__ = (
        CheckConstraint(
            "session_status IN ('SCHEDULED', 'ONGOING', 'COMPLETED', 'CANCELLED')",
            name="check_training_session_status",
        ),
        CheckConstraint(
            "duration_minutes > 0",
            name="check_training_session_duration",
        ),
        CheckConstraint(
            "start_time < end_time",
            name="check_training_session_time",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    batch_id: Mapped[int] = mapped_column(
        ForeignKey("batches.id"),
        nullable=False,
        index=True,
    )

    session_title: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    session_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        index=True,
    )

    start_time: Mapped[time] = mapped_column(
        Time,
        nullable=False,
    )

    end_time: Mapped[time] = mapped_column(
        Time,
        nullable=False,
    )

    duration_minutes: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    session_status: Mapped[str] = mapped_column(
        String(30),
        default="SCHEDULED",
        nullable=False,
    )

    topic: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    location: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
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

    batch = relationship(
        "Batch",
        back_populates="sessions",
    )