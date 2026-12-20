from datetime import date, datetime, timezone

from sqlalchemy import (
    String,
    Date,
    DateTime,
    ForeignKey,
    Text,
    Boolean,
    CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class TrainingProgram(Base):
    __tablename__ = "training_programs"

    __table_args__ = (
        CheckConstraint(
            "program_status IN ('DRAFT', 'ACTIVE', 'COMPLETED', 'CANCELLED')",
            name="check_training_program_status",
        ),
        CheckConstraint(
            "start_date IS NULL OR end_date IS NULL OR end_date >= start_date",
            name="check_training_program_dates",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    program_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        index=True,
    )

    program_code: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    program_category: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    institution_id: Mapped[int | None] = mapped_column(
        ForeignKey("institutions.id"), nullable=True, index=True,
    )

    # Exactly one collaboration reference may be supplied for new programs.
    # Nullable during rollout to preserve existing legacy program records.
    school_partnership_academic_year_id: Mapped[int | None] = mapped_column(
        ForeignKey("school_partnership_academic_years.id", ondelete="RESTRICT"),
        nullable=True, index=True,
    )

    college_engagement_id: Mapped[int | None] = mapped_column(
        ForeignKey("college_engagements.id", ondelete="RESTRICT"),
        nullable=True, index=True,
    )

    start_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    end_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    program_status: Mapped[str] = mapped_column(
        String(30),
        default="DRAFT",
        nullable=False,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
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

    institution = relationship("Institution")
    school_partnership_academic_year = relationship(
        "SchoolPartnershipAcademicYear", back_populates="training_programs"
    )
    college_engagement = relationship("CollegeEngagement")
    created_by = relationship("User")

    batches = relationship(
        "Batch",
        back_populates="training_program",
        cascade="all, delete-orphan",
    )

    trainer_assignments = relationship(
        "TrainerAssignment",
        back_populates="training_program",
    )