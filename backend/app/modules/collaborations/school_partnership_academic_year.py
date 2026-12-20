from datetime import date, datetime, timezone

from sqlalchemy import (
    String, Date, DateTime, ForeignKey, Boolean, CheckConstraint, UniqueConstraint
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class SchoolPartnershipAcademicYear(Base):
    __tablename__ = "school_partnership_academic_years"

    __table_args__ = (
        UniqueConstraint(
            "school_partnership_id", "academic_year",
            name="uq_school_partnership_academic_year",
        ),
        CheckConstraint(
            "end_date IS NULL OR end_date >= start_date",
            name="check_partnership_academic_year_dates",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    school_partnership_id: Mapped[int] = mapped_column(
        ForeignKey("school_partnerships.id", ondelete="RESTRICT"),
        nullable=False, index=True,
    )
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc), nullable=False
    )

    partnership = relationship("SchoolPartnership", back_populates="academic_years")
    created_by = relationship("User")
    training_programs = relationship("TrainingProgram", back_populates="school_partnership_academic_year")
