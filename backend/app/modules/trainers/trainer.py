from datetime import datetime, timezone

from sqlalchemy import (
    String,
    Boolean,
    DateTime,
    ForeignKey,
    Text,
    CheckConstraint,
    Index,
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
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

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

    user = relationship("User")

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