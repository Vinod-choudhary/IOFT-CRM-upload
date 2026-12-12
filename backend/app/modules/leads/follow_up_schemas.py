from datetime import datetime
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

InteractionType = Literal[
    "PHONE_CALL",
    "EMAIL",
    "MEETING",
    "SCHOOL_VISIT",
    "COLLEGE_VISIT",
    "DEMONSTRATION",
    "EXHIBITION",
    "OTHER",
]

FollowUpStatus = Literal[
    "SCHEDULED",
    "COMPLETED",
    "CANCELLED",
]


# ============================================================
# REUSABLE VALIDATION TYPES
# ============================================================

NotesText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        max_length=10000,
    ),
]

OutcomeText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        max_length=10000,
    ),
]


# ============================================================
# BASE FOLLOW-UP SCHEMA
# ============================================================

class FollowUpBase(BaseModel):
    """
    Common fields shared by follow-up creation and updates.
    """

    lead_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    institution_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    contact_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    assigned_user_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    interaction_type: InteractionType

    interaction_date: datetime

    notes: Optional[NotesText] = None

    outcome: Optional[OutcomeText] = None

    next_follow_up_date: Optional[datetime] = None

    follow_up_status: FollowUpStatus = "SCHEDULED"


# ============================================================
# FOLLOW-UP CREATE SCHEMA
# ============================================================

class FollowUpCreate(FollowUpBase):
    """
    Schema for creating a new follow-up activity.

    A follow-up must be associated with at least one:
    - Lead
    - Institution
    """

    @model_validator(mode="after")
    def validate_association(self):

        if (
            self.lead_id is None
            and self.institution_id is None
        ):
            raise ValueError(
                "A follow-up must be associated with a lead or institution."
            )

        return self

    @model_validator(mode="after")
    def validate_follow_up_date(self):

        if (
            self.next_follow_up_date is not None
            and self.next_follow_up_date < self.interaction_date
        ):
            raise ValueError(
                "Next follow-up date cannot be earlier than interaction date."
            )

        return self


# ============================================================
# FOLLOW-UP UPDATE SCHEMA
# ============================================================

class FollowUpUpdate(BaseModel):
    """
    Schema for updating an existing follow-up.

    All fields are optional to support partial updates.
    """

    model_config = ConfigDict(extra="forbid")

    lead_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    institution_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    contact_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    assigned_user_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    interaction_type: Optional[InteractionType] = None

    interaction_date: Optional[datetime] = None

    notes: Optional[NotesText] = None

    outcome: Optional[OutcomeText] = None

    next_follow_up_date: Optional[datetime] = None

    follow_up_status: Optional[FollowUpStatus] = None


# ============================================================
# FOLLOW-UP STATUS UPDATE SCHEMA
# ============================================================

class FollowUpStatusUpdate(BaseModel):
    """
    Schema for changing follow-up status.
    """

    follow_up_status: FollowUpStatus

    outcome: Optional[OutcomeText] = None


# ============================================================
# FOLLOW-UP RESPONSE SCHEMA
# ============================================================

class FollowUpResponse(BaseModel):
    """
    Response schema for a single follow-up record.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int

    lead_id: Optional[int] = None

    institution_id: Optional[int] = None

    contact_id: Optional[int] = None

    assigned_user_id: Optional[int] = None

    interaction_type: str

    interaction_date: datetime

    notes: Optional[str] = None

    outcome: Optional[str] = None

    next_follow_up_date: Optional[datetime] = None

    follow_up_status: str

    created_at: datetime

    updated_at: datetime


# ============================================================
# FOLLOW-UP LIST RESPONSE SCHEMA
# ============================================================

class FollowUpListResponse(BaseModel):
    """
    Response schema for retrieving multiple follow-ups.
    """

    total: int

    skip: int = 0

    limit: int = 100

    follow_ups: list[FollowUpResponse]


# ============================================================
# FOLLOW-UP FILTER SCHEMA
# ============================================================

class FollowUpFilter(BaseModel):
    """
    Filtering options for follow-up records.
    """

    lead_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    institution_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    contact_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    assigned_user_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    interaction_type: Optional[InteractionType] = None

    follow_up_status: Optional[FollowUpStatus] = None

    interaction_from: Optional[datetime] = None

    interaction_to: Optional[datetime] = None

    next_follow_up_from: Optional[datetime] = None

    next_follow_up_to: Optional[datetime] = None

    @model_validator(mode="after")
    def validate_date_ranges(self):

        if (
            self.interaction_from is not None
            and self.interaction_to is not None
            and self.interaction_from > self.interaction_to
        ):
            raise ValueError(
                "interaction_from cannot be later than interaction_to."
            )

        if (
            self.next_follow_up_from is not None
            and self.next_follow_up_to is not None
            and self.next_follow_up_from > self.next_follow_up_to
        ):
            raise ValueError(
                "next_follow_up_from cannot be later than next_follow_up_to."
            )

        return self