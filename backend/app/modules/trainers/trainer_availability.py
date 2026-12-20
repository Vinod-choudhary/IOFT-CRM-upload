from datetime import datetime, timezone, time

from sqlalchemy import (
    String,
    DateTime,
    ForeignKey,
    Boolean,
    CheckConstraint,
    JSON,
    UniqueConstraint,
    Time,
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class TrainerAvailability(Base):
    __tablename__ = "trainer_availability"

    __table_args__ = (
        CheckConstraint(
            "day_of_week IN ('MONDAY', 'TUESDAY', 'WEDNESDAY', "
            "'THURSDAY', 'FRIDAY', 'SATURDAY', 'SUNDAY')",
            name="check_trainer_availability_day",
        ),
        CheckConstraint(
            "start_time < end_time",
            name="check_trainer_availability_time",
        ),
        CheckConstraint(
            "availability_status IN ('AVAILABLE', 'PARTIALLY_AVAILABLE', 'UNAVAILABLE')",
            name="check_trainer_availability_status",
        ),
        UniqueConstraint(
            "trainer_id",
            "day_of_week",
            "start_time",
            "end_time",
            name="uq_trainer_availability_slot",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    trainer_id: Mapped[int] = mapped_column(
        ForeignKey("trainers.id"),
        nullable=False,
        index=True,
    )

    day_of_week: Mapped[str] = mapped_column(
        String(15),
        nullable=False,
    )

    start_time: Mapped[time] = mapped_column(
        Time,
        nullable=False,
    )

    end_time: Mapped[time] = mapped_column(
        Time,
        nullable=False,
    )

    is_available: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    availability_status: Mapped[str] = mapped_column(
        String(30),
        default="AVAILABLE",
        nullable=False,
    )
    preferred_location: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )
    willing_to_travel: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    available_regions: Mapped[list[str]] = mapped_column(
        JSON,
        default=list,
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

    trainer = relationship("Trainer", back_populates="availability")