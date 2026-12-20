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

AssignmentStatus = Literal[
    "ASSIGNED",
    "IN_PROGRESS",
    "COMPLETED",
    "CANCELLED",
]

AssignmentConfirmationStatus = Literal[
    "PENDING",
    "ACCEPTED",
    "REJECTED",
]


# ============================================================
# REUSABLE VALIDATION TYPES
# ============================================================

AssignmentTitle = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=200,
    ),
]


# ============================================================
# BASE TRAINER ASSIGNMENT SCHEMA
# ============================================================

class TrainerAssignmentBase(BaseModel):
    """
    Common fields shared by assignment creation and updates.
    """

    trainer_id: int = Field(
        gt=0,
    )

    training_program_id: int = Field(
        gt=0,
    )

    batch_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    training_session_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    assignment_title: AssignmentTitle

    start_date: date

    end_date: Optional[date] = None

    assignment_status: AssignmentStatus = "ASSIGNED"

    remarks: Optional[str] = Field(
        default=None,
        max_length=10000,
    )

    @model_validator(mode="after")
    def validate_assignment_dates(self):

        if (
            self.end_date is not None
            and self.end_date < self.start_date
        ):
            raise ValueError(
                "Assignment end date cannot be earlier than start date."
            )

        if (
            self.training_session_id is not None
            and self.batch_id is None
        ):
            raise ValueError(
                "A training session assignment must reference a batch."
            )

        return self


# ============================================================
# TRAINER ASSIGNMENT CREATE SCHEMA
# ============================================================

class TrainerAssignmentCreate(TrainerAssignmentBase):
    """
    Schema for creating a trainer assignment.

    The creator ID must be obtained from the authenticated user
    in the backend.
    """


# ============================================================
# TRAINER ASSIGNMENT UPDATE SCHEMA
# ============================================================

class TrainerAssignmentUpdate(BaseModel):
    """
    Schema for updating an existing trainer assignment.

    All fields are optional for partial updates.
    """

    model_config = ConfigDict(extra="forbid")

    trainer_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    training_program_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    batch_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    training_session_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    assignment_title: Optional[AssignmentTitle] = None

    start_date: Optional[date] = None

    end_date: Optional[date] = None

    assignment_status: Optional[AssignmentStatus] = None

    remarks: Optional[str] = Field(
        default=None,
        max_length=10000,
    )

    @model_validator(mode="after")
    def validate_assignment_dates(self):

        if (
            self.start_date is not None
            and self.end_date is not None
            and self.end_date < self.start_date
        ):
            raise ValueError(
                "Assignment end date cannot be earlier than start date."
            )

        return self


# ============================================================
# TRAINER ASSIGNMENT STATUS UPDATE SCHEMA
# ============================================================

class TrainerAssignmentStatusUpdate(BaseModel):
    """
    Schema for changing assignment status.
    """

    assignment_status: AssignmentStatus


# ============================================================
# TRAINER ASSIGNMENT RESPONSE SCHEMA
# ============================================================

class TrainerAssignmentResponse(BaseModel):
    """
    Response schema for a single trainer assignment.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int

    trainer_id: int

    training_program_id: int

    batch_id: Optional[int] = None

    training_session_id: Optional[int] = None

    assignment_title: str

    start_date: date

    end_date: Optional[date] = None

    assignment_status: str

    confirmation_status: AssignmentConfirmationStatus = "PENDING"

    confirmation_responded_at: Optional[datetime] = None

    confirmation_remarks: Optional[str] = None

    remarks: Optional[str] = None

    created_by_id: Optional[int] = None

    created_at: datetime

    updated_at: datetime


# ============================================================
# TRAINER ASSIGNMENT LIST RESPONSE SCHEMA
# ============================================================

class TrainerAssignmentListResponse(BaseModel):
    """
    Response schema for retrieving multiple assignments.
    """

    total: int

    skip: int = 0

    limit: int = 100

    assignments: list[TrainerAssignmentResponse]


# ============================================================
# TRAINER ASSIGNMENT FILTER SCHEMA
# ============================================================

class TrainerAssignmentFilter(BaseModel):
    """
    Filtering options for trainer assignments.
    """

    trainer_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    training_program_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    batch_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    training_session_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    assignment_status: Optional[AssignmentStatus] = None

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

class TrainerAssignmentConfirmationUpdate(BaseModel):
    """Trainer response to an assignment invitation."""

    confirmation_status: Literal["ACCEPTED", "REJECTED"]

    confirmation_remarks: Optional[str] = Field(default=None, max_length=2000)
