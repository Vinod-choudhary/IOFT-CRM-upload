from datetime import date, datetime, timezone

from sqlalchemy import (
    String,
    Date,
    DateTime,
    ForeignKey,
    Text,
    CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class TrainerAssignment(Base):
    __tablename__ = "trainer_assignments"

    __table_args__ = (
        CheckConstraint(
            "assignment_status IN ('ASSIGNED', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED')",
            name="check_trainer_assignment_status",
        ),
        CheckConstraint(
            "confirmation_status IN ('PENDING', 'ACCEPTED', 'REJECTED')",
            name="check_trainer_assignment_confirmation_status",
        ),
        CheckConstraint(
            "end_date IS NULL OR end_date >= start_date",
            name="check_trainer_assignment_dates",
        ),
        CheckConstraint(
            "training_session_id IS NULL OR batch_id IS NOT NULL",
            name="check_assignment_session_batch",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    trainer_id: Mapped[int] = mapped_column(
        ForeignKey("trainers.id"),
        nullable=False,
        index=True,
    )

    training_program_id: Mapped[int] = mapped_column(
        ForeignKey("training_programs.id"),
        nullable=False,
        index=True,
    )

    batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("batches.id"),
        nullable=True,
        index=True,
    )

    training_session_id: Mapped[int | None] = mapped_column(
        ForeignKey("training_sessions.id"),
        nullable=True,
        index=True,
    )

    assignment_title: Mapped[str] = mapped_column(
        String(200),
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

    assignment_status: Mapped[str] = mapped_column(
        String(30),
        default="ASSIGNED",
        nullable=False,
    )

    confirmation_status: Mapped[str] = mapped_column(
        String(20),
        default="PENDING",
        nullable=False,
        index=True,
    )

    confirmation_responded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    confirmation_remarks: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    remarks: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"),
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

    trainer = relationship("Trainer")

    training_program = relationship(
        "TrainingProgram",
        back_populates="trainer_assignments",
    )

    batch = relationship("Batch")

    training_session = relationship("TrainingSession")

    created_by = relationship("User")