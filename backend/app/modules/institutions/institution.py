from datetime import datetime, timezone

from sqlalchemy import (
    String,
    Boolean,
    DateTime,
    CheckConstraint,
    UniqueConstraint,
    ForeignKey,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class Institution(Base):
    __tablename__ = "institutions"

    __table_args__ = (
        CheckConstraint(
            "institution_type IN ('SCHOOL', 'COLLEGE')",
            name="check_institution_type",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'INACTIVE', 'PROSPECT', 'ARCHIVED')",
            name="check_institution_status",
        ),
        UniqueConstraint(
            "name",
            "institution_type",
            "city",
            name="uq_institution_name_type_city",
        ),
    )

    # --------------------------------------------------
    # PRIMARY KEY
    # --------------------------------------------------

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    # --------------------------------------------------
    # BASIC INFORMATION
    # --------------------------------------------------

    name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        index=True,
    )

    official_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    institution_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    website: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    official_email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        index=True,
    )

    phone: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    alternate_phone: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    # --------------------------------------------------
    # LOCATION INFORMATION
    # --------------------------------------------------

    country: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        default="India",
    )

    state: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        index=True,
    )

    district: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        index=True,
    )

    city: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        index=True,
    )

    locality: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    pincode: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
    )

    address: Mapped[str | None] = mapped_column(
        String(1000),
        nullable=True,
    )

    # --------------------------------------------------
    # OWNERSHIP AND SOURCE
    # --------------------------------------------------

    source: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    assigned_employee_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # --------------------------------------------------
    # STATUS
    # --------------------------------------------------

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="ACTIVE",
        index=True,
    )

    # Retained for compatibility with existing modules.
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        index=True,
    )

    notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    archived_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # --------------------------------------------------
    # AUDIT REFERENCES
    # --------------------------------------------------

    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    updated_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # --------------------------------------------------
    # TIMESTAMPS
    # --------------------------------------------------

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

    # --------------------------------------------------
    # RELATIONSHIPS
    # --------------------------------------------------

    contacts = relationship(
        "InstitutionContact",
        back_populates="institution",
        cascade="all, delete-orphan",
    )

    school_details = relationship(
        "SchoolDetails",
        back_populates="institution",
        uselist=False,
        cascade="all, delete-orphan",
    )

    college_details = relationship(
        "CollegeDetails",
        back_populates="institution",
        uselist=False,
        cascade="all, delete-orphan",
    )