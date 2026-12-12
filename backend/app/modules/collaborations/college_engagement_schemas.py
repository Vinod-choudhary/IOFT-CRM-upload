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

EngagementStatus = Literal[
    "PLANNED",
    "ACTIVE",
    "COMPLETED",
    "CANCELLED",
]

EngagementType = Literal[
    "WORKSHOP",
    "SEMINAR",
    "INTERNSHIP",
    "INDUSTRIAL_VISIT",
    "PLACEMENT_DRIVE",
    "TRAINING",
    "OTHER",
]


# ============================================================
# REUSABLE VALIDATION TYPES
# ============================================================

EngagementName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=200,
    ),
]

AcademicYear = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=4,
        max_length=20,
    ),
]


# ============================================================
# BASE COLLEGE ENGAGEMENT SCHEMA
# ============================================================

class CollegeEngagementBase(BaseModel):
    """
    Common fields shared by college engagement creation
    and updates.
    """

    institution_id: int = Field(
        gt=0,
    )

    engagement_name: EngagementName

    engagement_type: EngagementType

    start_date: date

    end_date: Optional[date] = None

    engagement_status: EngagementStatus = "PLANNED"

    academic_year: Optional[AcademicYear] = None

    description: Optional[str] = Field(
        default=None,
        max_length=10000,
    )

    @model_validator(mode="after")
    def validate_engagement_dates(self):

        if (
            self.end_date is not None
            and self.end_date < self.start_date
        ):
            raise ValueError(
                "Engagement end date cannot be earlier than start date."
            )

        return self


# ============================================================
# COLLEGE ENGAGEMENT CREATE SCHEMA
# ============================================================

class CollegeEngagementCreate(CollegeEngagementBase):
    """
    Schema for creating a new college engagement.

    The institution must be an existing college.

    created_by_id must be assigned from the authenticated
    user in the backend.
    """


# ============================================================
# COLLEGE ENGAGEMENT UPDATE SCHEMA
# ============================================================

class CollegeEngagementUpdate(BaseModel):
    """
    Schema for updating an existing college engagement.

    All fields are optional to support partial updates.
    """

    model_config = ConfigDict(extra="forbid")

    institution_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    engagement_name: Optional[EngagementName] = None

    engagement_type: Optional[EngagementType] = None

    start_date: Optional[date] = None

    end_date: Optional[date] = None

    engagement_status: Optional[EngagementStatus] = None

    academic_year: Optional[AcademicYear] = None

    description: Optional[str] = Field(
        default=None,
        max_length=10000,
    )

    is_active: Optional[bool] = None


# ============================================================
# ENGAGEMENT STATUS UPDATE SCHEMA
# ============================================================

class CollegeEngagementStatusUpdate(BaseModel):
    """
    Schema for changing college engagement status.
    """

    engagement_status: EngagementStatus


# ============================================================
# ENGAGEMENT ACTIVE STATUS UPDATE SCHEMA
# ============================================================

class CollegeEngagementActiveStatusUpdate(BaseModel):
    """
    Schema for activating or deactivating an engagement.
    """

    is_active: bool


# ============================================================
# COLLEGE ENGAGEMENT RESPONSE SCHEMA
# ============================================================

class CollegeEngagementResponse(BaseModel):
    """
    Response schema for a single college engagement.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int

    institution_id: int

    engagement_name: str

    engagement_type: str

    start_date: date

    end_date: Optional[date] = None

    engagement_status: str

    academic_year: Optional[str] = None

    description: Optional[str] = None

    is_active: bool

    created_by_id: Optional[int] = None

    created_at: datetime

    updated_at: datetime


# ============================================================
# COLLEGE ENGAGEMENT LIST RESPONSE SCHEMA
# ============================================================

class CollegeEngagementListResponse(BaseModel):
    """
    Response schema for retrieving multiple engagements.
    """

    total: int

    skip: int = 0

    limit: int = 100

    engagements: list[CollegeEngagementResponse]


# ============================================================
# COLLEGE ENGAGEMENT FILTER SCHEMA
# ============================================================

class CollegeEngagementFilter(BaseModel):
    """
    Filtering options for college engagements.
    """

    institution_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    engagement_type: Optional[EngagementType] = None

    engagement_status: Optional[EngagementStatus] = None

    academic_year: Optional[str] = Field(
        default=None,
        max_length=20,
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