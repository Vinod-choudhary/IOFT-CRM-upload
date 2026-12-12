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


class CollegeDetails(Base):
    __tablename__ = "college_details"

    __table_args__ = (
        UniqueConstraint(
            "institution_id",
            name="uq_college_details_institution",
        ),
        CheckConstraint(
            "student_strength IS NULL OR student_strength >= 0",
            name="check_college_student_strength",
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

    college_type: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    affiliated_university: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    accreditation: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    departments: Mapped[list | None] = mapped_column(
        JSON,
        nullable=True,
    )

    courses: Mapped[list | None] = mapped_column(
        JSON,
        nullable=True,
    )

    student_strength: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    notes: Mapped[str | None] = mapped_column(
        String(2000),
        nullable=True,
    )

    institution = relationship(
        "Institution",
        back_populates="college_details",
    )