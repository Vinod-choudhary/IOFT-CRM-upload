from datetime import date, datetime, timezone
from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.session import Base


class TrainerQualification(Base):
    __tablename__ = "trainer_qualifications"
    __table_args__ = (
        CheckConstraint(
            "record_type IN ('QUALIFICATION', 'CERTIFICATION')",
            name="check_trainer_qualification_type",
        ),
        CheckConstraint(
            "expires_on IS NULL OR issued_on IS NULL OR expires_on >= issued_on",
            name="check_trainer_qualification_dates",
        ),
        Index(
            "uq_trainer_qualification_title",
            "trainer_id",
            "record_type",
            text("lower(title)"),
            unique=True,
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    trainer_id: Mapped[int] = mapped_column(ForeignKey("trainers.id"), nullable=False, index=True)
    record_type: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    issuing_organisation: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    credential_number: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )
    issued_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    expires_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    supporting_document_id: Mapped[int | None] = mapped_column(
        ForeignKey("trainer_documents.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    trainer = relationship("Trainer", back_populates="qualifications")
    supporting_document = relationship("TrainerDocument")
