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


class CollegeEngagement(Base):
    __tablename__ = "college_engagements"

    __table_args__ = (
        CheckConstraint(
            "engagement_status IN ('PLANNED', 'ACTIVE', 'COMPLETED', 'CANCELLED')",
            name="check_college_engagement_status",
        ),
        CheckConstraint(
            "engagement_type IN "
            "('WORKSHOP', 'SEMINAR', 'INTERNSHIP', "
            "'INDUSTRIAL_VISIT', 'PLACEMENT_DRIVE', 'TRAINING', 'OTHER')",
            name="check_college_engagement_type",
        ),
        CheckConstraint(
            "end_date IS NULL OR end_date >= start_date",
            name="check_college_engagement_dates",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    institution_id: Mapped[int] = mapped_column(
        ForeignKey("institutions.id"),
        nullable=False,
        index=True,
    )

    engagement_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    engagement_type: Mapped[str] = mapped_column(
        String(100),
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

    engagement_status: Mapped[str] = mapped_column(
        String(30),
        default="PLANNED",
        nullable=False,
    )

    academic_year: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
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
    created_by = relationship("User")