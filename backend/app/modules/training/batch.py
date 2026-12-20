from datetime import date, datetime, timezone

from sqlalchemy import (
    String,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Text,
    CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class Batch(Base):
    __tablename__ = "batches"

    __table_args__ = (
        CheckConstraint(
            "batch_status IN ('PLANNED', 'ACTIVE', 'COMPLETED', 'CANCELLED')",
            name="check_batch_status",
        ),
        CheckConstraint(
            "capacity > 0",
            name="check_batch_capacity",
        ),
        CheckConstraint("expected_student_count >= 0", name="check_batch_expected_students"),
        CheckConstraint("actual_student_count >= 0", name="check_batch_actual_students"),
        CheckConstraint(
            "end_date IS NULL OR end_date >= start_date",
            name="check_batch_dates",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    training_program_id: Mapped[int] = mapped_column(
        ForeignKey("training_programs.id"),
        nullable=False,
        index=True,
    )

    batch_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    batch_code: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
    )

    start_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )

    end_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    capacity: Mapped[int] = mapped_column(
        Integer,
        default=30,
        nullable=False,
    )

    expected_student_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    actual_student_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


    batch_status: Mapped[str] = mapped_column(
        String(30),
        default="PLANNED",
        nullable=False,
    )

    location: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )

    remarks: Mapped[str | None] = mapped_column(
        Text,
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

    training_program = relationship(
        "TrainingProgram",
        back_populates="batches",
    )

    sessions = relationship(
        "TrainingSession",
        back_populates="batch",
        cascade="all, delete-orphan",
    )
