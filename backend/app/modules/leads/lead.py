from datetime import date, datetime, timezone

from sqlalchemy import (
    String,
    Date,
    DateTime,
    ForeignKey,
    Text,
    CheckConstraint,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class Lead(Base):
    __tablename__ = "leads"

    __table_args__ = (
        CheckConstraint(
            "institution_category IN ('SCHOOL', 'COLLEGE')",
            name="check_lead_institution_category"
        ),
        CheckConstraint(
            "priority IN ('LOW', 'MEDIUM', 'HIGH')",
            name="check_lead_priority"
        ),
        CheckConstraint(
            "lead_status IN ('NEW', 'CONTACTED', 'QUALIFIED', 'PROPOSAL', 'CONVERTED', 'LOST')",
            name="check_lead_status"
        ),
        CheckConstraint(
            "institution_id IS NOT NULL OR institution_name IS NOT NULL",
            name="check_lead_institution_reference"
        ),
        CheckConstraint(
            "conversion_date IS NULL OR conversion_date >= created_at::date",
            name="check_lead_conversion_date"
        ),
        CheckConstraint(
            "next_follow_up_date IS NULL OR last_contact_date IS NULL OR next_follow_up_date >= last_contact_date",
            name="check_lead_follow_up_date"
        ),
        Index(
            "ix_leads_status_assigned_employee",
            "lead_status",
            "assigned_employee_id"
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    lead_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False
    )

    institution_id: Mapped[int | None] = mapped_column(
        ForeignKey("institutions.id"),
        nullable=True,
        index=True
    )

    institution_name: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True
    )

    institution_category: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    contact_person: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True
    )

    contact_number: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True
    )

    email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    lead_source: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    lead_status: Mapped[str] = mapped_column(
        String(50),
        default="NEW",
        nullable=False
    )

    assigned_employee_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"),
        nullable=True,
        index=True
    )

    priority: Mapped[str] = mapped_column(
        String(20),
        default="MEDIUM",
        nullable=False
    )

    expected_opportunity: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    expected_collaboration_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    last_contact_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    next_follow_up_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
        index=True
    )

    conversion_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    lost_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    remarks: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"),
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    institution = relationship(
        "Institution"
    )

    assigned_employee = relationship(
        "User",
        foreign_keys=[assigned_employee_id]
    )

    created_by = relationship(
        "User",
        foreign_keys=[created_by_id]
    )

    follow_ups = relationship(
        "FollowUp",
        back_populates="lead"
    )
