from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class TrainingAttendance(Base):
    __tablename__ = "training_attendance"

    __table_args__ = (
        UniqueConstraint("training_session_id", name="uq_training_attendance_session"),
        CheckConstraint("enrolled_count >= 0", name="check_attendance_enrolled_count"),
        CheckConstraint("present_count >= 0", name="check_attendance_present_count"),
        CheckConstraint("absent_count >= 0", name="check_attendance_absent_count"),
        CheckConstraint("present_count + absent_count = enrolled_count", name="check_attendance_total"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    training_session_id: Mapped[int] = mapped_column(
        ForeignKey("training_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    enrolled_count: Mapped[int] = mapped_column(Integer, nullable=False)
    present_count: Mapped[int] = mapped_column(Integer, nullable=False)
    absent_count: Mapped[int] = mapped_column(Integer, nullable=False)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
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

    training_session = relationship("TrainingSession")
    recorded_by = relationship("User")
