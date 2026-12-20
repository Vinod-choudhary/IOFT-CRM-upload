from datetime import datetime, timezone

from sqlalchemy import (
    String,
    Boolean,
    DateTime,
    ForeignKey,
    Text,
    CheckConstraint,
    Index,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class Trainer(Base):
    __tablename__ = "trainers"

    __table_args__ = (
        CheckConstraint(
            "trainer_type IN ('INTERNAL', 'EXTERNAL', 'FREELANCE')",
            name="check_trainer_type",
        ),
        CheckConstraint(
            "experience_years >= 0",
            name="check_trainer_experience",
        ),
        Index(
            "ix_trainers_phone",
            "phone",
        ),
        Index("ix_trainers_lifecycle_status", "lifecycle_status"),
        UniqueConstraint("trainer_code", name="uq_trainers_trainer_code"),
        CheckConstraint(
            "lifecycle_status IN ('ACTIVE', 'INACTIVE', 'ARCHIVED')",
            name="check_trainer_lifecycle_status",
        ),
        CheckConstraint(
            "(lifecycle_status = 'ACTIVE') = is_active",
            name="check_trainer_active_lifecycle_consistency",
        ),
        CheckConstraint(
            "lifecycle_status <> 'ARCHIVED' OR "
            "(archived_at IS NOT NULL AND archived_by_id IS NOT NULL)",
            name="check_trainer_archive_metadata",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    # Human-facing identifier; update schemas intentionally do not expose it.
    trainer_code: Mapped[str] = mapped_column(String(30), nullable=False)

    # Optional link to a login account.
    # Trainer profile remains separate from User.
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"),
        unique=True,
        nullable=True,
    )

    full_name: Mapped[str] = mapped_column(String(150), nullable=False)

    email: Mapped[str | None] = mapped_column(
        String(255),
        unique=True,
        nullable=True,
    )

    phone: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )
    alternate_phone: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    country: Mapped[str | None] = mapped_column(String(100), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    organisation: Mapped[str | None] = mapped_column(String(200), nullable=True)
    designation: Mapped[str | None] = mapped_column(String(150), nullable=True)
    specialisation: Mapped[str | None] = mapped_column(String(150), nullable=True)

    trainer_type: Mapped[str] = mapped_column(
        String(20),
        default="EXTERNAL",
        nullable=False,
    )

    qualification: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    experience_years: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
    )

    bio: Mapped[str | None] = mapped_column(Text, nullable=True)

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    lifecycle_status: Mapped[str] = mapped_column(
        String(20),
        default="ACTIVE",
        nullable=False,
    )
    archived_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    archived_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"),
        nullable=True,
    )
    archive_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    internal_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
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

    photo_storage_key: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    photo_mime_type: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )
    photo_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    user = relationship("User", foreign_keys=[user_id])
    archived_by = relationship("User", foreign_keys=[archived_by_id])
    created_by = relationship("User", foreign_keys=[created_by_id])

    skills = relationship(
        "TrainerSkill",
        back_populates="trainer",
        cascade="all, delete-orphan",
    )

    availability = relationship(
        "TrainerAvailability",
        back_populates="trainer",
        cascade="all, delete-orphan",
    )

    qualifications = relationship(
        "TrainerQualification",
        back_populates="trainer",
        cascade="all, delete-orphan",
    )
    documents = relationship(
        "TrainerDocument",
        back_populates="trainer",
        cascade="all, delete-orphan",
    )

    @property
    def photo_url(self) -> str | None:
        if self.user_id is not None:
            if not self.user or not self.user.photo_storage_key:
                return None
            updated_at = self.user.photo_updated_at
        else:
            if not self.photo_storage_key:
                return None
            updated_at = self.photo_updated_at

        version = int(updated_at.timestamp() * 1_000_000) if updated_at else 0
        return f"/profile-photos/trainers/{self.id}?v={version}"

    @property
    def linked_user_name(self) -> str | None:
        return self.user.full_name if self.user else None

    @property
    def linked_user_email(self) -> str | None:
        return self.user.email if self.user else None

    @property
    def linked_user_role(self) -> str | None:
        return self.user.role.name if self.user and self.user.role else None

    @property
    def linked_user_is_active(self) -> bool | None:
        return self.user.is_active if self.user else None

    @property
    def created_by_name(self) -> str | None:
        return self.created_by.full_name if self.created_by else None
