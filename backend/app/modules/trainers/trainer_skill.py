from datetime import datetime, timezone

from sqlalchemy import (
    String,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class TrainerSkill(Base):
    __tablename__ = "trainer_skills"

    __table_args__ = (
        UniqueConstraint(
            "trainer_id",
            "skill_name",
            name="uq_trainer_skill",
        ),
        CheckConstraint(
            "proficiency_level IS NULL OR proficiency_level IN "
            "('BEGINNER', 'INTERMEDIATE', 'ADVANCED', 'EXPERT')",
            name="check_trainer_skill_proficiency",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    trainer_id: Mapped[int] = mapped_column(
        ForeignKey("trainers.id"),
        nullable=False,
        index=True,
    )

    skill_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )
    technical_domain: Mapped[str | None] = mapped_column(String(150), nullable=True)

    proficiency_level: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    trainer = relationship("Trainer", back_populates="skills")
