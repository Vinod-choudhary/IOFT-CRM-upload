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

PartnershipStatus = Literal[
    "ACTIVE",
    "PAUSED",
    "COMPLETED",
    "TERMINATED",
]


# ============================================================
# REUSABLE VALIDATION TYPES
# ============================================================

PartnershipName = Annotated[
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
# BASE SCHOOL PARTNERSHIP SCHEMA
# ============================================================

class SchoolPartnershipBase(BaseModel):
    """
    Common fields shared by school partnership creation
    and updates.
    """

    institution_id: int = Field(
        gt=0,
    )

    partnership_name: PartnershipName

    start_date: date

    end_date: Optional[date] = None

    partnership_status: PartnershipStatus = "ACTIVE"

    academic_year: AcademicYear

    description: Optional[str] = Field(
        default=None,
        max_length=10000,
    )

    @model_validator(mode="after")
    def validate_partnership_dates(self):

        if (
            self.end_date is not None
            and self.end_date < self.start_date
        ):
            raise ValueError(
                "Partnership end date cannot be earlier than start date."
            )

        return self


# ============================================================
# SCHOOL PARTNERSHIP CREATE SCHEMA
# ============================================================

class SchoolPartnershipCreate(SchoolPartnershipBase):
    """
    Schema for creating a new school partnership.

    The institution must be an existing SCHOOL institution.

    The created_by_id must be assigned from the authenticated
    user in the backend.
    """


# ============================================================
# SCHOOL PARTNERSHIP UPDATE SCHEMA
# ============================================================

class SchoolPartnershipUpdate(BaseModel):
    """
    Schema for updating an existing school partnership.

    All fields are optional to support partial updates.
    """

    model_config = ConfigDict(extra="forbid")

    institution_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    partnership_name: Optional[PartnershipName] = None

    start_date: Optional[date] = None

    end_date: Optional[date] = None

    partnership_status: Optional[PartnershipStatus] = None

    academic_year: Optional[AcademicYear] = None

    description: Optional[str] = Field(
        default=None,
        max_length=10000,
    )

    is_active: Optional[bool] = None


# ============================================================
# PARTNERSHIP STATUS UPDATE SCHEMA
# ============================================================

class SchoolPartnershipStatusUpdate(BaseModel):
    """
    Schema for changing school partnership status.
    """

    partnership_status: PartnershipStatus


# ============================================================
# PARTNERSHIP ACTIVE STATUS UPDATE SCHEMA
# ============================================================

class SchoolPartnershipActiveStatusUpdate(BaseModel):
    """
    Schema for activating or deactivating a partnership.
    """

    is_active: bool


# ============================================================
# SCHOOL PARTNERSHIP RESPONSE SCHEMA
# ============================================================

class SchoolPartnershipResponse(BaseModel):
    """
    Response schema for a single school partnership.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int

    institution_id: int

    partnership_name: str

    start_date: date

    end_date: Optional[date] = None

    partnership_status: str

    academic_year: str

    description: Optional[str] = None

    is_active: bool

    created_by_id: Optional[int] = None

    created_at: datetime

    updated_at: datetime


# ============================================================
# SCHOOL PARTNERSHIP LIST RESPONSE SCHEMA
# ============================================================

class SchoolPartnershipListResponse(BaseModel):
    """
    Response schema for retrieving multiple partnerships.
    """

    total: int

    skip: int = 0

    limit: int = 100

    partnerships: list[SchoolPartnershipResponse]


# ============================================================
# SCHOOL PARTNERSHIP FILTER SCHEMA
# ============================================================

class SchoolPartnershipFilter(BaseModel):
    """
    Filtering options for school partnerships.
    """

    institution_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    partnership_status: Optional[PartnershipStatus] = None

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

# ============================================================
# SCHOOL PARTNERSHIP ACADEMIC YEAR SCHEMAS
# ============================================================

class SchoolPartnershipAcademicYearCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    academic_year: AcademicYear
    start_date: date
    end_date: Optional[date] = None
    is_active: bool = True

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("Academic-year end date cannot be earlier than its start date.")
        return self


class SchoolPartnershipAcademicYearResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    school_partnership_id: int
    academic_year: str
    start_date: date
    end_date: Optional[date] = None
    is_active: bool
    created_by_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime
