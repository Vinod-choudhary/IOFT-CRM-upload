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

BatchStatus = Literal[
    "PLANNED",
    "ACTIVE",
    "COMPLETED",
    "CANCELLED",
]


# ============================================================
# REUSABLE VALIDATION TYPES
# ============================================================

BatchName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=150,
    ),
]

BatchCode = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=50,
        pattern=r"^[A-Za-z0-9_-]+$",
    ),
]

BatchLocation = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=200,
    ),
]


# ============================================================
# BASE BATCH SCHEMA
# ============================================================

class BatchBase(BaseModel):
    """
    Common fields shared by batch creation and updates.
    """

    training_program_id: int = Field(
        gt=0,
    )

    batch_name: BatchName

    batch_code: BatchCode

    start_date: date

    end_date: Optional[date] = None

    capacity: int = Field(
        default=30,
        gt=0,
    )

    expected_student_count: int = Field(default=0, ge=0)

    actual_student_count: int = Field(default=0, ge=0)


    batch_status: BatchStatus = "PLANNED"

    location: Optional[BatchLocation] = None

    remarks: Optional[str] = Field(
        default=None,
        max_length=10000,
    )

    @model_validator(mode="after")
    def validate_batch_dates(self):

        if (
            self.end_date is not None
            and self.end_date < self.start_date
        ):
            raise ValueError(
                "Batch end date cannot be earlier than start date."
            )

        return self


# ============================================================
# BATCH CREATE SCHEMA
# ============================================================

class BatchCreate(BatchBase):
    """
    Schema for creating a new training batch.

    The training_program_id must reference an existing program.
    """


# ============================================================
# BATCH UPDATE SCHEMA
# ============================================================

class BatchUpdate(BaseModel):
    """
    Schema for updating an existing batch.

    All fields are optional to support partial updates.
    """

    model_config = ConfigDict(extra="forbid")

    training_program_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    batch_name: Optional[BatchName] = None

    batch_code: Optional[BatchCode] = None

    start_date: Optional[date] = None

    end_date: Optional[date] = None

    capacity: Optional[int] = Field(
        default=None,
        gt=0,
    )

    expected_student_count: Optional[int] = Field(default=None, ge=0)

    actual_student_count: Optional[int] = Field(default=None, ge=0)


    batch_status: Optional[BatchStatus] = None

    location: Optional[BatchLocation] = None

    remarks: Optional[str] = Field(
        default=None,
        max_length=10000,
    )


# ============================================================
# BATCH STATUS UPDATE SCHEMA
# ============================================================

class BatchStatusUpdate(BaseModel):
    """
    Schema for changing batch status.
    """

    batch_status: BatchStatus


# ============================================================
# BATCH RESPONSE SCHEMA
# ============================================================

class BatchResponse(BaseModel):
    """
    Response schema for a single batch.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int

    training_program_id: int

    batch_name: str

    batch_code: str

    start_date: date

    end_date: Optional[date] = None

    capacity: int

    expected_student_count: int = 0

    actual_student_count: int = 0

    batch_status: str

    location: Optional[str] = None

    remarks: Optional[str] = None

    created_at: datetime

    updated_at: datetime


# ============================================================
# BATCH LIST RESPONSE SCHEMA
# ============================================================

class BatchListResponse(BaseModel):
    """
    Response schema for retrieving multiple batches.
    """

    total: int

    skip: int = 0

    limit: int = 100

    batches: list[BatchResponse]


# ============================================================
# BATCH FILTER SCHEMA
# ============================================================

class BatchFilter(BaseModel):
    """
    Filtering options for training batches.
    """

    training_program_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    batch_status: Optional[BatchStatus] = None

    start_date_from: Optional[date] = None

    start_date_to: Optional[date] = None

    location: Optional[str] = Field(
        default=None,
        max_length=200,
    )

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
