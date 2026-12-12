from datetime import datetime, timezone

from sqlalchemy import (
    String,
    DateTime,
    ForeignKey,
    Text,
    CheckConstraint,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base

class FollowUp(Base):
    __tablename__ = "follow_ups"

    __table_args__ = (
        CheckConstraint(
            "interaction_type IN "
            "('PHONE_CALL', 'EMAIL', 'MEETING', "
            "'SCHOOL_VISIT', 'COLLEGE_VISIT', "
            "'DEMONSTRATION', 'EXHIBITION', 'OTHER')",
            name="check_follow_up_interaction_type"
        ),
        CheckConstraint(
            "follow_up_status IN "
            "('SCHEDULED', 'COMPLETED', 'CANCELLED')",
            name="check_follow_up_status"
        ),
        CheckConstraint(
            "lead_id IS NOT NULL OR institution_id IS NOT NULL",
            name="check_follow_up_association"
        ),
        CheckConstraint(
            "next_follow_up_date IS NULL OR next_follow_up_date >= interaction_date",
            name="check_follow_up_date_order"
        ),
        Index(
            "ix_follow_ups_date_status",
            "interaction_date",
            "follow_up_status"
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    lead_id: Mapped[int | None] = mapped_column(
        ForeignKey("leads.id"),
        nullable=True,
        index=True
    )

    institution_id: Mapped[int | None] = mapped_column(
        ForeignKey("institutions.id"),
        nullable=True,
        index=True
    )

    contact_id: Mapped[int | None] = mapped_column(
        ForeignKey("institution_contacts.id"),
        nullable=True,
        index=True
    )

    assigned_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"),
        nullable=True,
        index=True
    )

    interaction_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    interaction_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    outcome: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    next_follow_up_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    follow_up_status: Mapped[str] = mapped_column(
        String(30),
        default="SCHEDULED",
        nullable=False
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

    lead = relationship(
        "Lead",
        back_populates="follow_ups"
    )

    institution = relationship(
        "Institution"
    )

    contact = relationship(
        "InstitutionContact"
    )

    assigned_user = relationship(
        "User"
    )