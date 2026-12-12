from datetime import date, datetime
from typing import Literal, Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    model_validator,
)
from typing import Annotated


# ============================================================
# ENUMERATION TYPES
# ============================================================

InstitutionCategory = Literal["SCHOOL", "COLLEGE"]

LeadPriority = Literal["LOW", "MEDIUM", "HIGH"]

LeadStatus = Literal[
    "NEW",
    "CONTACTED",
    "QUALIFIED",
    "PROPOSAL",
    "CONVERTED",
    "LOST",
]


# ============================================================
# REUSABLE VALIDATION TYPES
# ============================================================

LeadName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=200,
    ),
]

InstitutionName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=200,
    ),
]

ContactPerson = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=150,
    ),
]

ContactNumber = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=7,
        max_length=20,
    ),
]


# ============================================================
# BASE LEAD SCHEMA
# ============================================================

class LeadBase(BaseModel):
    """
    Common fields shared by lead creation and lead updates.
    """

    lead_name: LeadName

    institution_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    institution_name: Optional[InstitutionName] = None

    institution_category: InstitutionCategory

    contact_person: Optional[ContactPerson] = None

    contact_number: Optional[ContactNumber] = None

    email: Optional[EmailStr] = None

    lead_source: Optional[str] = Field(
        default=None,
        max_length=100,
    )

    priority: LeadPriority = "MEDIUM"

    expected_opportunity: Optional[str] = Field(
        default=None,
        max_length=5000,
    )

    expected_collaboration_date: Optional[date] = None

    remarks: Optional[str] = Field(
        default=None,
        max_length=5000,
    )


# ============================================================
# LEAD CREATE SCHEMA
# ============================================================

class LeadCreate(LeadBase):
    """
    Schema used when creating a new lead.

    A lead must reference either:
    1. An existing institution through institution_id.
    2. An institution not yet registered through institution_name.
    """

    assigned_employee_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    next_follow_up_date: Optional[date] = None

    @model_validator(mode="after")
    def validate_institution_reference(self):

        if (
            self.institution_id is None
            and not self.institution_name
        ):
            raise ValueError(
                "Either institution_id or institution_name must be provided."
            )

        return self


# ============================================================
# LEAD UPDATE SCHEMA
# ============================================================

class LeadUpdate(BaseModel):
    """
    Schema for updating an existing lead.

    All fields are optional to support partial updates.
    """

    model_config = ConfigDict(extra="forbid")

    lead_name: Optional[LeadName] = None

    institution_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    institution_name: Optional[InstitutionName] = None

    institution_category: Optional[InstitutionCategory] = None

    contact_person: Optional[ContactPerson] = None

    contact_number: Optional[ContactNumber] = None

    email: Optional[EmailStr] = None

    lead_source: Optional[str] = Field(
        default=None,
        max_length=100,
    )

    lead_status: Optional[LeadStatus] = None

    assigned_employee_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    priority: Optional[LeadPriority] = None

    expected_opportunity: Optional[str] = Field(
        default=None,
        max_length=5000,
    )

    expected_collaboration_date: Optional[date] = None

    last_contact_date: Optional[date] = None

    next_follow_up_date: Optional[date] = None

    conversion_date: Optional[date] = None

    lost_reason: Optional[str] = Field(
        default=None,
        max_length=5000,
    )

    remarks: Optional[str] = Field(
        default=None,
        max_length=5000,
    )


# ============================================================
# LEAD STATUS UPDATE SCHEMA
# ============================================================

class LeadStatusUpdate(BaseModel):
    """
    Dedicated schema for changing lead status.
    """

    lead_status: LeadStatus

    lost_reason: Optional[str] = Field(
        default=None,
        max_length=5000,
    )

    @model_validator(mode="after")
    def validate_lost_reason(self):

        if self.lead_status == "LOST":

            if (
                not self.lost_reason
                or not self.lost_reason.strip()
            ):
                raise ValueError(
                    "A lost_reason is required when lead_status is LOST."
                )

        return self


# ============================================================
# LEAD CONVERSION REQUEST SCHEMA
# ============================================================

class LeadConversionRequest(BaseModel):
    """
    Request schema for converting a lead into an institution
    collaboration workflow.

    The service layer will handle:
    - Existing institution verification.
    - New institution creation when necessary.
    - Duplicate institution detection.
    - School partnership creation.
    - College engagement creation.
    - Lead conversion history.
    """

    institution_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    institution_name: Optional[InstitutionName] = None

    institution_category: InstitutionCategory

    conversion_date: date = Field(
        default_factory=date.today,
    )

    remarks: Optional[str] = Field(
        default=None,
        max_length=5000,
    )

    @model_validator(mode="after")
    def validate_institution_reference(self):

        if (
            self.institution_id is None
            and not self.institution_name
        ):
            raise ValueError(
                "Provide an institution_id or institution_name."
            )

        return self


# ============================================================
# LEAD RESPONSE SCHEMA
# ============================================================

class LeadResponse(BaseModel):
    """
    Response schema for a single lead record.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int

    lead_name: str

    institution_id: Optional[int] = None

    institution_name: Optional[str] = None

    institution_category: str

    contact_person: Optional[str] = None

    contact_number: Optional[str] = None

    email: Optional[str] = None

    lead_source: Optional[str] = None

    lead_status: str

    assigned_employee_id: Optional[int] = None

    priority: str

    expected_opportunity: Optional[str] = None

    expected_collaboration_date: Optional[date] = None

    last_contact_date: Optional[date] = None

    next_follow_up_date: Optional[date] = None

    conversion_date: Optional[date] = None

    lost_reason: Optional[str] = None

    remarks: Optional[str] = None

    created_by_id: Optional[int] = None

    created_at: datetime

    updated_at: datetime


# ============================================================
# LEAD LIST RESPONSE SCHEMA
# ============================================================

class LeadListResponse(BaseModel):
    """
    Response schema for retrieving multiple leads.
    """

    total: int

    skip: int = 0

    limit: int = 100

    leads: list[LeadResponse]


# ============================================================
# LEAD FILTER SCHEMA
# ============================================================

class LeadFilter(BaseModel):
    """
    Schema for filtering leads.
    """

    lead_status: Optional[LeadStatus] = None

    institution_category: Optional[InstitutionCategory] = None

    priority: Optional[LeadPriority] = None

    assigned_employee_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    institution_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    lead_source: Optional[str] = None

    created_from: Optional[date] = None

    created_to: Optional[date] = None

    next_follow_up_from: Optional[date] = None

    next_follow_up_to: Optional[date] = None

    @model_validator(mode="after")
    def validate_date_ranges(self):

        if (
            self.created_from is not None
            and self.created_to is not None
            and self.created_from > self.created_to
        ):
            raise ValueError(
                "created_from cannot be later than created_to."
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