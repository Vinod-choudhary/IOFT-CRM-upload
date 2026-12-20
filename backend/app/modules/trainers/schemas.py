from datetime import date, datetime, time
from typing import Literal, Optional, Annotated

from pydantic import (
    model_validator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
)


# ============================================================
# ENUMERATION TYPES
# ============================================================

TrainerType = Literal[
    "INTERNAL",
    "EXTERNAL",
    "FREELANCE",
]
TrainerLifecycleStatus = Literal["ACTIVE", "INACTIVE", "ARCHIVED"]


# ============================================================
# REUSABLE VALIDATION TYPES
# ============================================================

TrainerName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=150,
    ),
]

TrainerPhone = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=7,
        max_length=20,
    ),
]

TrainerQualification = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=255,
    ),
]

TrainerBio = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        max_length=10000,
    ),
]


# ============================================================
# BASE TRAINER SCHEMA
# ============================================================

class TrainerBase(BaseModel):
    """
    Common fields shared by trainer creation and updating.
    """

    full_name: TrainerName

    email: Optional[EmailStr] = None

    phone: Optional[TrainerPhone] = None
    alternate_phone: Optional[TrainerPhone] = None
    city: Optional[str] = Field(default=None, max_length=100)
    state: Optional[str] = Field(default=None, max_length=100)
    country: Optional[str] = Field(default=None, max_length=100)
    address: Optional[str] = Field(default=None, max_length=5000)
    organisation: Optional[str] = Field(default=None, max_length=200)
    designation: Optional[str] = Field(default=None, max_length=150)
    specialisation: Optional[str] = Field(default=None, max_length=150)

    trainer_type: TrainerType = "EXTERNAL"

    qualification: Optional[TrainerQualification] = None

    experience_years: int = Field(
        default=0,
        ge=0,
    )

    bio: Optional[TrainerBio] = None
    internal_notes: Optional[str] = Field(default=None, max_length=10000)


# ============================================================
# TRAINER CREATE SCHEMA
# ============================================================

class TrainerCreate(TrainerBase):
    """
    Schema for creating a new trainer profile.

    A trainer can optionally be linked to a User login account.
    """

    user_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    create_linked_user: bool = False
    linked_user_password: Optional[str] = Field(
        default=None,
        min_length=8,
        max_length=128,
    )

    @model_validator(mode="after")
    def validate_linked_user_creation(self):
        if self.create_linked_user:
            if self.user_id is not None:
                raise ValueError(
                    "Select an existing user or create a new one, not both."
                )
            if not self.email:
                raise ValueError(
                    "An email address is required when creating a linked CRM user."
                )
            if not self.linked_user_password:
                raise ValueError(
                    "A password is required when creating a linked CRM user."
                )
        return self



# ============================================================
# TRAINER UPDATE SCHEMA
# ============================================================

class TrainerUpdate(BaseModel):
    """
    Schema for updating an existing trainer.

    All fields are optional to support partial updates.
    """

    model_config = ConfigDict(extra="forbid")

    full_name: Optional[TrainerName] = None

    user_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    email: Optional[EmailStr] = None

    phone: Optional[TrainerPhone] = None
    alternate_phone: Optional[TrainerPhone] = None
    city: Optional[str] = Field(default=None, max_length=100)
    state: Optional[str] = Field(default=None, max_length=100)
    country: Optional[str] = Field(default=None, max_length=100)
    address: Optional[str] = Field(default=None, max_length=5000)
    organisation: Optional[str] = Field(default=None, max_length=200)
    designation: Optional[str] = Field(default=None, max_length=150)
    specialisation: Optional[str] = Field(default=None, max_length=150)

    trainer_type: Optional[TrainerType] = None

    qualification: Optional[TrainerQualification] = None

    experience_years: Optional[int] = Field(
        default=None,
        ge=0,
    )

    bio: Optional[TrainerBio] = None
    internal_notes: Optional[str] = Field(default=None, max_length=10000)


class TrainerSelfUpdate(BaseModel):
    """
    Allows a trainer to update permitted personal and professional
    profile information only.

    Administrative and employment-related fields are intentionally excluded.
    """

    model_config = ConfigDict(extra="forbid")

    full_name: Optional[TrainerName] = None
    email: Optional[EmailStr] = None
    phone: Optional[TrainerPhone] = None
    alternate_phone: Optional[TrainerPhone] = None

    city: Optional[str] = Field(default=None, max_length=100)
    state: Optional[str] = Field(default=None, max_length=100)
    country: Optional[str] = Field(default=None, max_length=100)
    address: Optional[str] = Field(default=None, max_length=5000)

    organisation: Optional[str] = Field(default=None, max_length=200)
    designation: Optional[str] = Field(default=None, max_length=150)
    specialisation: Optional[str] = Field(default=None, max_length=150)

    qualification: Optional[TrainerQualification] = None
    experience_years: Optional[int] = Field(default=None, ge=0)
    bio: Optional[TrainerBio] = None


# ============================================================
# TRAINER STATUS UPDATE SCHEMA
# ============================================================

class TrainerStatusUpdate(BaseModel):
    """
    Schema for activating or deactivating a trainer.
    """

    is_active: bool


class TrainerLifecycleUpdate(BaseModel):
    lifecycle_status: TrainerLifecycleStatus
    archive_reason: Optional[str] = Field(default=None, max_length=5000)


# ============================================================
# TRAINER RESPONSE SCHEMA
# ============================================================

class TrainerResponse(BaseModel):
    """
    Response schema for a single trainer profile.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    trainer_code: str

    user_id: Optional[int] = None

    full_name: str

    email: Optional[str] = None

    phone: Optional[str] = None
    alternate_phone: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    address: Optional[str] = None
    organisation: Optional[str] = None
    designation: Optional[str] = None
    specialisation: Optional[str] = None

    trainer_type: str

    qualification: Optional[str] = None

    experience_years: int

    bio: Optional[str] = None

    is_active: bool
    lifecycle_status: str
    archived_at: Optional[datetime] = None
    archived_by_id: Optional[int] = None
    archive_reason: Optional[str] = None
    internal_notes: Optional[str] = None
    created_by_id: Optional[int] = None
    created_by_name: Optional[str] = None
    photo_url: Optional[str] = None
    linked_user_name: Optional[str] = None
    linked_user_email: Optional[str] = None
    linked_user_role: Optional[str] = None
    linked_user_is_active: Optional[bool] = None
    skills: list["TrainerSkillSummary"] = Field(default_factory=list)
    availability: list["TrainerAvailabilitySummary"] = Field(default_factory=list)

    created_at: datetime

    updated_at: datetime


# ============================================================
# TRAINER LIST RESPONSE SCHEMA
# ============================================================

class TrainerListResponse(BaseModel):
    """
    Response schema for retrieving multiple trainers.
    """

    total: int

    skip: int = 0

    limit: int = 100

    trainers: list[TrainerResponse]


class TrainerSelfResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trainer_code: str
    full_name: str
    photo_url: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    alternate_phone: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    address: Optional[str] = None
    organisation: Optional[str] = None
    designation: Optional[str] = None
    specialisation: Optional[str] = None
    trainer_type: str
    qualification: Optional[str] = None
    experience_years: int
    bio: Optional[str] = None
    is_active: bool
    lifecycle_status: str
    created_by_id: Optional[int] = None
    created_by_name: Optional[str] = None
    linked_user_name: Optional[str] = None
    linked_user_email: Optional[str] = None
    linked_user_role: Optional[str] = None
    linked_user_is_active: Optional[bool] = None
    skills: list["TrainerSkillSummary"] = Field(default_factory=list)
    availability: list["TrainerAvailabilitySummary"] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class TrainerAssignmentHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    training_program_id: int
    batch_id: Optional[int] = None
    training_session_id: Optional[int] = None
    assignment_title: str
    start_date: date
    end_date: Optional[date] = None
    assignment_status: str
    created_at: datetime


class TrainerAssignmentHistoryResponse(BaseModel):
    total: int
    skip: int = 0
    limit: int = 100
    assignments: list[TrainerAssignmentHistoryItem]


class TrainerSkillSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    skill_name: str
    technical_domain: Optional[str] = None
    proficiency_level: Optional[str] = None


class TrainerAvailabilitySummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    day_of_week: str
    start_time: time
    end_time: time
    is_available: bool


class TrainerSelfQualificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trainer_id: int
    record_type: str
    title: str
    issuing_organisation: Optional[str] = None
    credential_number: Optional[str] = None
    issued_on: Optional[date] = None
    expires_on: Optional[date] = None
    notes: Optional[str] = None
    supporting_document_id: Optional[int] = None
    created_at: datetime


# ============================================================
# TRAINER FILTER SCHEMA
# ============================================================

class TrainerFilter(BaseModel):
    """
    Filtering options for trainer records.
    """

    trainer_type: Optional[TrainerType] = None

    is_active: Optional[bool] = None

    experience_min: Optional[int] = Field(
        default=None,
        ge=0,
    )

    experience_max: Optional[int] = Field(
        default=None,
        ge=0,
    )

    qualification: Optional[str] = Field(
        default=None,
        max_length=255,
    )
    search: Optional[str] = Field(default=None, max_length=150)
    lifecycle_status: Optional[TrainerLifecycleStatus] = None
    city: Optional[str] = Field(default=None, max_length=100)
    state: Optional[str] = Field(default=None, max_length=100)
    country: Optional[str] = Field(default=None, max_length=100)
    location: Optional[str] = Field(default=None, max_length=150)
    skill_name: Optional[str] = Field(default=None, max_length=150)
    technical_domain: Optional[str] = Field(default=None, max_length=150)
    availability_day: Optional[
        Literal[
            "MONDAY",
            "TUESDAY",
            "WEDNESDAY",
            "THURSDAY",
            "FRIDAY",
            "SATURDAY",
            "SUNDAY",
        ]
    ] = None
    availability_is_available: Optional[bool] = None
    sort_by: Literal[
        "full_name",
        "trainer_code",
        "created_at",
        "experience_years",
        "city",
    ] = "created_at"
    sort_order: Literal["asc", "desc"] = "desc"

    @classmethod
    def validate_experience_range(cls, values):
        return values
