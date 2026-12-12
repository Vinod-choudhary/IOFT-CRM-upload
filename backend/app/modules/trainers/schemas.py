from datetime import datetime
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

    trainer_type: TrainerType = "EXTERNAL"

    qualification: Optional[TrainerQualification] = None

    experience_years: int = Field(
        default=0,
        ge=0,
    )

    bio: Optional[TrainerBio] = None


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

    @model_validator(mode="after")
    def require_user_for_internal(self):
        if self.trainer_type == "INTERNAL" and self.user_id is None:
            raise ValueError("An internal trainer must be linked to an existing CRM TRAINER user account.")
        if self.trainer_type in ("EXTERNAL", "FREELANCE") and self.user_id is not None:
            raise ValueError("External and freelance trainers cannot have a linked CRM user account.")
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

    trainer_type: Optional[TrainerType] = None

    qualification: Optional[TrainerQualification] = None

    experience_years: Optional[int] = Field(
        default=None,
        ge=0,
    )

    bio: Optional[TrainerBio] = None


# ============================================================
# TRAINER STATUS UPDATE SCHEMA
# ============================================================

class TrainerStatusUpdate(BaseModel):
    """
    Schema for activating or deactivating a trainer.
    """

    is_active: bool


# ============================================================
# TRAINER RESPONSE SCHEMA
# ============================================================

class TrainerResponse(BaseModel):
    """
    Response schema for a single trainer profile.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int

    user_id: Optional[int] = None

    full_name: str

    email: Optional[str] = None

    phone: Optional[str] = None

    trainer_type: str

    qualification: Optional[str] = None

    experience_years: int

    bio: Optional[str] = None

    is_active: bool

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

    @classmethod
    def validate_experience_range(cls, values):
        return values