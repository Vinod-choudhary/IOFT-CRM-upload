from sqlalchemy import (
    String,
    Integer,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
    JSON,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class SchoolDetails(Base):
    __tablename__ = "school_details"

    __table_args__ = (
        UniqueConstraint(
            "institution_id",
            name="uq_school_details_institution",
        ),
        CheckConstraint(
            "student_strength IS NULL OR student_strength >= 0",
            name="check_school_student_strength",
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    institution_id: Mapped[int] = mapped_column(
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    school_type: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    education_board: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    medium_of_instruction: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    grades: Mapped[list | None] = mapped_column(
        JSON,
        nullable=True,
    )

    student_strength: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    academic_year: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    facilities: Mapped[list | None] = mapped_column(
        JSON,
        nullable=True,
    )

    notes: Mapped[str | None] = mapped_column(
        String(2000),
        nullable=True,
    )

    institution = relationship(
        "Institution",
        back_populates="school_details",
    )