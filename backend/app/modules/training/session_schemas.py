from datetime import date, datetime, time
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

SessionStatus = Literal[
    "SCHEDULED",
    "ONGOING",
    "COMPLETED",
    "CANCELLED",
]


# ============================================================
# REUSABLE VALIDATION TYPES
# ============================================================

SessionTitle = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=200,
    ),
]

SessionTopic = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=255,
    ),
]

SessionLocation = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=200,
    ),
]


# ============================================================
# BASE TRAINING SESSION SCHEMA
# ============================================================

class TrainingSessionBase(BaseModel):
    """
    Common fields shared by session creation and updates.
    """

    batch_id: int = Field(
        gt=0,
    )

    session_title: SessionTitle

    session_date: date

    start_time: time

    end_time: time

    duration_minutes: int = Field(
        gt=0,
    )

    session_status: SessionStatus = "SCHEDULED"

    topic: Optional[SessionTopic] = None

    description: Optional[str] = Field(
        default=None,
        max_length=10000,
    )

    location: Optional[SessionLocation] = None

    @model_validator(mode="after")
    def validate_session_details(self):

        if self.start_time >= self.end_time:
            raise ValueError(
                "Session start time must be earlier than end time."
            )

        calculated_duration = (
            (
                self.end_time.hour * 3600
                + self.end_time.minute * 60
                + self.end_time.second
            )
            -
            (
                self.start_time.hour * 3600
                + self.start_time.minute * 60
                + self.start_time.second
            )
        ) // 60

        if self.duration_minutes != calculated_duration:
            raise ValueError(
                f"Duration must match the scheduled time interval "
                f"({calculated_duration} minutes)."
            )

        return self


# ============================================================
# TRAINING SESSION CREATE SCHEMA
# ============================================================

class TrainingSessionCreate(TrainingSessionBase):
    """
    Schema for creating a new training session.

    The session must belong to an existing batch.
    """


# ============================================================
# TRAINING SESSION UPDATE SCHEMA
# ============================================================

class TrainingSessionUpdate(BaseModel):
    """
    Schema for updating an existing training session.

    All fields are optional to support partial updates.
    """

    model_config = ConfigDict(extra="forbid")

    batch_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    session_title: Optional[SessionTitle] = None

    session_date: Optional[date] = None

    start_time: Optional[time] = None

    end_time: Optional[time] = None

    duration_minutes: Optional[int] = Field(
        default=None,
        gt=0,
    )

    session_status: Optional[SessionStatus] = None

    topic: Optional[SessionTopic] = None

    description: Optional[str] = Field(
        default=None,
        max_length=10000,
    )

    location: Optional[SessionLocation] = None

    @model_validator(mode="after")
    def validate_session_details(self):

        if (
            self.start_time is not None
            and self.end_time is not None
            and self.start_time >= self.end_time
        ):
            raise ValueError(
                "Session start time must be earlier than end time."
            )

        if (
            self.start_time is not None
            and self.end_time is not None
            and self.duration_minutes is not None
        ):
            calculated_duration = (
                (
                    self.end_time.hour * 3600
                    + self.end_time.minute * 60
                    + self.end_time.second
                )
                -
                (
                    self.start_time.hour * 3600
                    + self.start_time.minute * 60
                    + self.start_time.second
                )
            ) // 60

            if self.duration_minutes != calculated_duration:
                raise ValueError(
                    "Duration must match the scheduled time interval."
                )

        return self


# ============================================================
# TRAINING SESSION STATUS UPDATE SCHEMA
# ============================================================

class TrainingSessionStatusUpdate(BaseModel):
    """
    Schema for changing training session status.
    """

    session_status: SessionStatus


# ============================================================
# TRAINING SESSION RESPONSE SCHEMA
# ============================================================

class TrainingSessionResponse(BaseModel):
    """
    Response schema for a single training session.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int

    batch_id: int

    session_title: str

    session_date: date

    start_time: time

    end_time: time

    duration_minutes: int

    session_status: str

    topic: Optional[str] = None

    description: Optional[str] = None

    location: Optional[str] = None

    created_at: datetime

    updated_at: datetime


# ============================================================
# TRAINING SESSION LIST RESPONSE SCHEMA
# ============================================================

class TrainingSessionListResponse(BaseModel):
    """
    Response schema for retrieving multiple training sessions.
    """

    total: int

    skip: int = 0

    limit: int = 100

    sessions: list[TrainingSessionResponse]


# ============================================================
# TRAINING SESSION FILTER SCHEMA
# ============================================================

class TrainingSessionFilter(BaseModel):
    """
    Filtering options for training sessions.
    """

    batch_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    session_status: Optional[SessionStatus] = None

    session_date_from: Optional[date] = None

    session_date_to: Optional[date] = None

    location: Optional[str] = Field(
        default=None,
        max_length=200,
    )

    @model_validator(mode="after")
    def validate_date_ranges(self):

        if (
            self.session_date_from is not None
            and self.session_date_to is not None
            and self.session_date_from > self.session_date_to
        ):
            raise ValueError(
                "session_date_from cannot be later than session_date_to."
            )

        return self