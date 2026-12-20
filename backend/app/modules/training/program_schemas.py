from datetime import date, datetime
from typing import Literal, Optional, Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)


# ============================================================
# ENUMERATION TYPES
# ============================================================

ProgramStatus = Literal[
    "DRAFT",
    "ACTIVE",
    "COMPLETED",
    "CANCELLED",
]


# ============================================================
# REUSABLE VALIDATION TYPES
# ============================================================

ProgramName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=200,
    ),
]

ProgramCode = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=50,
        pattern=r"^[A-Za-z0-9_-]+$",
    ),
]

ProgramCategory = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=100,
    ),
]


# ============================================================
# BASE TRAINING PROGRAM SCHEMA
# ============================================================

class TrainingProgramBase(BaseModel):
    """
    Common fields for training program creation and updates.
    """

    program_name: ProgramName

    program_code: ProgramCode

    description: Optional[str] = Field(
        default=None,
        max_length=10000,
    )

    program_category: Optional[ProgramCategory] = None

    institution_id: Optional[int] = Field(default=None, gt=0)

    school_partnership_academic_year_id: Optional[int] = Field(default=None, gt=0)

    college_engagement_id: Optional[int] = Field(default=None, gt=0)

    start_date: Optional[date] = None

    end_date: Optional[date] = None

    program_status: ProgramStatus = "DRAFT"

    @model_validator(mode="after")
    def validate_program_dates(self):

        if (
            self.start_date is not None
            and self.end_date is not None
            and self.end_date < self.start_date
        ):
            raise ValueError(
                "Program end date cannot be earlier than start date."
            )

        return self


# ============================================================
# TRAINING PROGRAM CREATE SCHEMA
# ============================================================

class TrainingProgramCreate(TrainingProgramBase):
    """
    Schema for creating a new training program.

    The creator ID should be assigned from the authenticated
    user in the backend, not accepted from the request body.
    """


# ============================================================
# TRAINING PROGRAM UPDATE SCHEMA
# ============================================================

class TrainingProgramUpdate(BaseModel):
    """
    Schema for updating an existing training program.

    All fields are optional for partial updates.
    """

    model_config = ConfigDict(extra="forbid")

    program_name: Optional[ProgramName] = None

    program_code: Optional[ProgramCode] = None

    description: Optional[str] = Field(
        default=None,
        max_length=10000,
    )

    program_category: Optional[ProgramCategory] = None

    institution_id: Optional[int] = Field(default=None, gt=0)

    school_partnership_academic_year_id: Optional[int] = Field(default=None, gt=0)

    college_engagement_id: Optional[int] = Field(default=None, gt=0)

    start_date: Optional[date] = None

    end_date: Optional[date] = None

    program_status: Optional[ProgramStatus] = None

    is_active: Optional[bool] = None


# ============================================================
# TRAINING PROGRAM STATUS UPDATE SCHEMA
# ============================================================

class TrainingProgramStatusUpdate(BaseModel):
    """
    Schema for changing training program status.
    """

    program_status: ProgramStatus


# ============================================================
# TRAINING PROGRAM ACTIVE STATUS SCHEMA
# ============================================================

class TrainingProgramActiveStatusUpdate(BaseModel):
    """
    Schema for activating or deactivating a training program.
    """

    is_active: bool


# ============================================================
# TRAINING PROGRAM RESPONSE SCHEMA
# ============================================================

class TrainingProgramResponse(BaseModel):
    """
    Response schema for a single training program.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int

    program_name: str

    program_code: str

    description: Optional[str] = None

    program_category: Optional[str] = None

    institution_id: Optional[int] = None

    school_partnership_academic_year_id: Optional[int] = None

    college_engagement_id: Optional[int] = None

    start_date: Optional[date] = None

    end_date: Optional[date] = None

    program_status: str

    is_active: bool

    created_by_id: Optional[int] = None

    created_at: datetime

    updated_at: datetime


# ============================================================
# TRAINING PROGRAM LIST RESPONSE SCHEMA
# ============================================================

class TrainingProgramListResponse(BaseModel):
    """
    Response schema for retrieving multiple training programs.
    """

    total: int

    skip: int = 0

    limit: int = 100

    programs: list[TrainingProgramResponse]


# ============================================================
# TRAINING PROGRAM FILTER SCHEMA
# ============================================================

class TrainingProgramFilter(BaseModel):
    """
    Filtering options for training programs.
    """

    program_status: Optional[ProgramStatus] = None

    institution_id: Optional[int] = Field(default=None, gt=0)

    school_partnership_academic_year_id: Optional[int] = Field(default=None, gt=0)

    college_engagement_id: Optional[int] = Field(default=None, gt=0)

    program_category: Optional[str] = Field(
        default=None,
        max_length=100,
    )

    is_active: Optional[bool] = None

    start_date_from: Optional[date] = None

    start_date_to: Optional[date] = None

    @model_validator(mode="after")
    def validate_date_ranges(self):

        if (
            self.start_date_from is not None
            and self.start_date_to is not None
            and self.start_date_from > self.start_date_to
        ):
            raise ValueError(
                "start_date_from cannot be later than start_date_to."
            )

        return self