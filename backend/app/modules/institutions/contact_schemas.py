from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    StringConstraints,
    field_validator,
    model_validator,
)


# ============================================================
# REUSABLE VALIDATION TYPES
# ============================================================

ContactName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=150,
    ),
]

ContactDesignation = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=100,
    ),
]

ContactDepartment = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=100,
    ),
]

ContactPhone = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=7,
        max_length=20,
    ),
]

PreferredCommunication = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=30,
    ),
]

ContactNotes = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        max_length=2000,
    ),
]

ContactStatus = Literal["ACTIVE", "INACTIVE"]


# ============================================================
# CREATE
# ============================================================

class InstitutionContactCreate(BaseModel):
    """Create a contact associated with an institution."""

    model_config = ConfigDict(extra="forbid")

    full_name: ContactName
    designation: ContactDesignation | None = None
    department: ContactDepartment | None = None
    email: EmailStr | None = None
    phone: ContactPhone | None = None
    alternate_phone: ContactPhone | None = None
    is_primary: bool = False
    preferred_communication: PreferredCommunication | None = None
    decision_making_authority: bool = False
    contact_status: ContactStatus = "ACTIVE"
    notes: ContactNotes | None = None

    @field_validator(
        "designation",
        "department",
        "phone",
        "alternate_phone",
        "preferred_communication",
        "notes",
        mode="before",
    )
    @classmethod
    def normalize_optional_strings(cls, value):
        if isinstance(value, str):
            value = value.strip()
            return value if value else None

        return value

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value):
        if isinstance(value, str):
            value = value.strip().lower()
            return value if value else None

        return value


# ============================================================
# UPDATE
# ============================================================

class InstitutionContactUpdate(BaseModel):
    """Partially update an institution contact."""

    model_config = ConfigDict(extra="forbid")

    full_name: ContactName | None = None
    designation: ContactDesignation | None = None
    department: ContactDepartment | None = None
    email: EmailStr | None = None
    phone: ContactPhone | None = None
    alternate_phone: ContactPhone | None = None
    is_primary: bool | None = None
    preferred_communication: PreferredCommunication | None = None
    decision_making_authority: bool | None = None
    contact_status: ContactStatus | None = None
    notes: ContactNotes | None = None

    @field_validator(
        "designation",
        "department",
        "phone",
        "alternate_phone",
        "preferred_communication",
        "notes",
        mode="before",
    )
    @classmethod
    def normalize_optional_strings(cls, value):
        if isinstance(value, str):
            value = value.strip()
            return value if value else None

        return value

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value):
        if isinstance(value, str):
            value = value.strip().lower()
            return value if value else None

        return value

    @model_validator(mode="after")
    def validate_non_nullable_fields(self):
        non_nullable_fields = (
            "full_name",
            "is_primary",
            "decision_making_authority",
            "contact_status",
        )

        for field_name in non_nullable_fields:
            if (
                field_name in self.model_fields_set
                and getattr(self, field_name) is None
            ):
                raise ValueError(
                    f"{field_name} cannot be null."
                )

        return self


# ============================================================
# RESPONSE
# ============================================================

class InstitutionContactResponse(BaseModel):
    """Institution contact response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    institution_id: int
    full_name: str
    designation: str | None = None
    department: str | None = None
    email: str | None = None
    phone: str | None = None
    alternate_phone: str | None = None
    is_primary: bool
    preferred_communication: str | None = None
    decision_making_authority: bool
    contact_status: ContactStatus
    notes: str | None = None
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None = None


# ============================================================
# PAGINATED LIST RESPONSE
# ============================================================

class InstitutionContactListResponse(BaseModel):
    """Paginated institution contact list."""

    total: int
    skip: int = 0
    limit: int = 100
    contacts: list[InstitutionContactResponse]