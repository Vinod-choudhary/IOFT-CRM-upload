from datetime import datetime, time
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

DayOfWeek = Literal[
    "MONDAY",
    "TUESDAY",
    "WEDNESDAY",
    "THURSDAY",
    "FRIDAY",
    "SATURDAY",
    "SUNDAY",
]
AvailabilityStatus = Literal[
    "AVAILABLE",
    "PARTIALLY_AVAILABLE",
    "UNAVAILABLE",
]


# ============================================================
# BASE TRAINER AVAILABILITY SCHEMA
# ============================================================

class TrainerAvailabilityBase(BaseModel):
    """
    Common fields for trainer availability creation and updates.
    """

    day_of_week: DayOfWeek

    start_time: time

    end_time: time

    is_available: bool = True
    availability_status: AvailabilityStatus = "AVAILABLE"
    preferred_location: Optional[str] = Field(default=None, max_length=200)
    willing_to_travel: bool = False
    available_regions: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_time_range(self):

        if self.start_time >= self.end_time:
            raise ValueError(
                "Start time must be earlier than end time."
            )

        return self

    @model_validator(mode="after")
    def validate_status(self):
        if self.availability_status == "UNAVAILABLE":
            self.is_available = False
        elif self.availability_status in {"AVAILABLE", "PARTIALLY_AVAILABLE"}:
            self.is_available = True
        return self


# ============================================================
# TRAINER AVAILABILITY CREATE SCHEMA
# ============================================================

class TrainerAvailabilityCreate(TrainerAvailabilityBase):
    """
    Schema for adding an availability slot to a trainer.
    """

    trainer_id: int = Field(
        gt=0,
    )


# ============================================================
# TRAINER AVAILABILITY UPDATE SCHEMA
# ============================================================

class TrainerAvailabilityUpdate(BaseModel):
    """
    Schema for updating an existing availability slot.

    All fields are optional to support partial updates.
    """

    model_config = ConfigDict(extra="forbid")

    day_of_week: Optional[DayOfWeek] = None

    start_time: Optional[time] = None

    end_time: Optional[time] = None

    is_available: Optional[bool] = None
    availability_status: Optional[AvailabilityStatus] = None
    preferred_location: Optional[str] = Field(default=None, max_length=200)
    willing_to_travel: Optional[bool] = None
    available_regions: Optional[list[str]] = None

    @model_validator(mode="after")
    def validate_time_range(self):

        if (
            self.start_time is not None
            and self.end_time is not None
            and self.start_time >= self.end_time
        ):
            raise ValueError(
                "Start time must be earlier than end time."
            )

        return self

    @model_validator(mode="after")
    def validate_status(self):
        if self.availability_status == "UNAVAILABLE":
            self.is_available = False
        elif self.availability_status in {"AVAILABLE", "PARTIALLY_AVAILABLE"}:
            self.is_available = True
        return self


# ============================================================
# TRAINER AVAILABILITY STATUS UPDATE SCHEMA
# ============================================================

class TrainerAvailabilityStatusUpdate(BaseModel):
    """
    Schema for changing availability status.
    """

    is_available: bool
    availability_status: str
    preferred_location: Optional[str] = None
    willing_to_travel: bool
    available_regions: list[str]


# ============================================================
# TRAINER AVAILABILITY RESPONSE SCHEMA
# ============================================================

class TrainerAvailabilityResponse(BaseModel):
    """
    Response schema for a single trainer availability slot.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int

    trainer_id: int

    day_of_week: str

    start_time: time

    end_time: time

    is_available: bool
    availability_status: str
    preferred_location: Optional[str] = None
    willing_to_travel: bool
    available_regions: list[str]

    created_at: datetime

    updated_at: datetime


# ============================================================
# TRAINER AVAILABILITY LIST RESPONSE SCHEMA
# ============================================================

class TrainerAvailabilityListResponse(BaseModel):
    """
    Response schema for retrieving multiple availability slots.
    """

    total: int

    availability: list[TrainerAvailabilityResponse]


# ============================================================
# TRAINER AVAILABILITY FILTER SCHEMA
# ============================================================

class TrainerAvailabilityFilter(BaseModel):
    """
    Filtering options for trainer availability.
    """

    trainer_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    day_of_week: Optional[DayOfWeek] = None

    is_available: Optional[bool] = None
    availability_status: Optional[AvailabilityStatus] = None