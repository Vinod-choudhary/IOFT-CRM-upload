from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    model_validator,
)


# ============================================================
# ENUMERATION TYPES
# ============================================================

InstitutionType = Literal["SCHOOL", "COLLEGE"]

InstitutionStatus = Literal[
    "ACTIVE",
    "INACTIVE",
    "PROSPECT",
    "ARCHIVED",
]


# ============================================================
# REUSABLE VALIDATION TYPES
# ============================================================

InstitutionName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=200,
    ),
]

OptionalText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        max_length=2000,
    ),
]

PhoneNumber = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=7,
        max_length=20,
    ),
]

Pincode = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        pattern=r"^[0-9]{6}$",
    ),
]

Website = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        max_length=255,
    ),
]


# ============================================================
# SCHOOL DETAILS
# ============================================================

class SchoolDetailsBase(BaseModel):

    school_type: str | None = Field(default=None, max_length=100)

    education_board: str | None = Field(default=None, max_length=150)

    medium_of_instruction: str | None = Field(default=None, max_length=100)

    grades: list[str] | None = None

    student_strength: int | None = Field(default=None, ge=0)

    academic_year: str | None = Field(default=None, max_length=30)

    facilities: list[str] | None = None

    notes: str | None = Field(default=None, max_length=2000)


class SchoolDetailsCreate(SchoolDetailsBase):
    pass


class SchoolDetailsUpdate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    school_type: str | None = Field(default=None, max_length=100)

    education_board: str | None = Field(default=None, max_length=150)

    medium_of_instruction: str | None = Field(default=None, max_length=100)

    grades: list[str] | None = None

    student_strength: int | None = Field(default=None, ge=0)

    academic_year: str | None = Field(default=None, max_length=30)

    facilities: list[str] | None = None

    notes: str | None = Field(default=None, max_length=2000)


class SchoolDetailsResponse(SchoolDetailsBase):

    model_config = ConfigDict(from_attributes=True)

    id: int
    institution_id: int


# ============================================================
# COLLEGE DETAILS
# ============================================================

class CollegeDetailsBase(BaseModel):

    college_type: str | None = Field(default=None, max_length=100)

    affiliated_university: str | None = Field(default=None, max_length=255)

    accreditation: str | None = Field(default=None, max_length=150)

    departments: list[str] | None = None

    courses: list[str] | None = None

    student_strength: int | None = Field(default=None, ge=0)

    notes: str | None = Field(default=None, max_length=2000)


class CollegeDetailsCreate(CollegeDetailsBase):
    pass


class CollegeDetailsUpdate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    college_type: str | None = Field(default=None, max_length=100)

    affiliated_university: str | None = Field(default=None, max_length=255)

    accreditation: str | None = Field(default=None, max_length=150)

    departments: list[str] | None = None

    courses: list[str] | None = None

    student_strength: int | None = Field(default=None, ge=0)

    notes: str | None = Field(default=None, max_length=2000)


class CollegeDetailsResponse(CollegeDetailsBase):

    model_config = ConfigDict(from_attributes=True)

    id: int
    institution_id: int


# ============================================================
# INSTITUTION CONTACTS
# ============================================================

class InstitutionContactBase(BaseModel):

    full_name: str = Field(min_length=2, max_length=150)

    designation: str | None = Field(default=None, max_length=100)

    email: EmailStr | None = None

    phone: PhoneNumber | None = None

    is_primary: bool = False


class InstitutionContactCreate(InstitutionContactBase):
    pass


class InstitutionContactUpdate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=2, max_length=150)

    designation: str | None = Field(default=None, max_length=100)

    email: EmailStr | None = None

    phone: PhoneNumber | None = None

    is_primary: bool | None = None


class InstitutionContactResponse(InstitutionContactBase):

    model_config = ConfigDict(from_attributes=True)

    id: int
    institution_id: int
    created_at: datetime
    updated_at: datetime


# ============================================================
# BASE INSTITUTION SCHEMA
# ============================================================

class InstitutionBase(BaseModel):

    name: InstitutionName

    official_name: str | None = Field(default=None, max_length=255)

    institution_type: InstitutionType

    website: Website | None = None

    official_email: EmailStr | None = None

    phone: PhoneNumber | None = None

    alternate_phone: PhoneNumber | None = None

    country: str = Field(default="India", max_length=100)

    state: str = Field(min_length=2, max_length=100)

    district: str = Field(min_length=2, max_length=100)

    city: str = Field(min_length=2, max_length=100)

    locality: str | None = Field(default=None, max_length=150)

    pincode: Pincode | None = None

    address: str | None = Field(default=None, max_length=1000)

    source: str | None = Field(default=None, max_length=100)

    assigned_employee_id: int | None = Field(default=None, gt=0)

    notes: str | None = None


# ============================================================
# INSTITUTION CREATE SCHEMA
# ============================================================

class InstitutionCreate(InstitutionBase):

    school_details: SchoolDetailsCreate | None = None

    college_details: CollegeDetailsCreate | None = None

    @model_validator(mode="after")
    def validate_category_details(self):

        if self.institution_type == "SCHOOL":

            if self.college_details is not None:
                raise ValueError(
                    "School institutions cannot contain college details."
                )

        if self.institution_type == "COLLEGE":

            if self.school_details is not None:
                raise ValueError(
                    "College institutions cannot contain school details."
                )

        return self


# ============================================================
# INSTITUTION UPDATE SCHEMA
# ============================================================

class InstitutionUpdate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    name: InstitutionName | None = None

    official_name: str | None = Field(default=None, max_length=255)

    institution_type: InstitutionType | None = None

    website: Website | None = None

    official_email: EmailStr | None = None

    phone: PhoneNumber | None = None

    alternate_phone: PhoneNumber | None = None

    country: str | None = Field(default=None, max_length=100)

    state: str | None = Field(default=None, min_length=2, max_length=100)

    district: str | None = Field(default=None, min_length=2, max_length=100)

    city: str | None = Field(default=None, min_length=2, max_length=100)

    locality: str | None = Field(default=None, max_length=150)

    pincode: Pincode | None = None

    address: str | None = Field(default=None, max_length=1000)

    source: str | None = Field(default=None, max_length=100)

    assigned_employee_id: int | None = Field(default=None, gt=0)

    notes: str | None = None

    # Category-specific details can be edited together with common fields.
    school_details: SchoolDetailsUpdate | None = None
    college_details: CollegeDetailsUpdate | None = None

    @model_validator(mode="after")
    def validate_category_detail_payload(self):
        if self.school_details is not None and self.college_details is not None:
            raise ValueError(
                "An institution update cannot contain both school and college details."
            )
        if self.institution_type == "SCHOOL" and self.college_details is not None:
            raise ValueError("School institutions cannot contain college details.")
        if self.institution_type == "COLLEGE" and self.school_details is not None:
            raise ValueError("College institutions cannot contain school details.")
        return self


# ============================================================
# INSTITUTION STATUS UPDATE
# ============================================================

class InstitutionStatusUpdate(BaseModel):

    status: InstitutionStatus


# ============================================================
# INSTITUTION RESPONSE
# ============================================================

class InstitutionResponse(InstitutionBase):

    model_config = ConfigDict(from_attributes=True)

    # Existing database records may have NULL location values.
    # Creation validation remains strict in InstitutionCreate.
    state: str | None = Field(default=None, min_length=2, max_length=100)
    district: str | None = Field(default=None, min_length=2, max_length=100)
    city: str | None = Field(default=None, min_length=2, max_length=100)

    id: int

    status: InstitutionStatus

    is_active: bool

    archived_at: datetime | None = None

    created_by_id: int | None = None

    updated_by_id: int | None = None

    created_at: datetime

    updated_at: datetime

    school_details: SchoolDetailsResponse | None = None

    college_details: CollegeDetailsResponse | None = None

    contacts: list[InstitutionContactResponse] = Field(default_factory=list)


# ============================================================
# INSTITUTION LIST RESPONSE
# ============================================================

class InstitutionListResponse(BaseModel):

    total: int

    skip: int = 0

    limit: int = 100

    institutions: list[InstitutionResponse]


# ============================================================
# INSTITUTION FILTER SCHEMA
# ============================================================

class InstitutionFilter(BaseModel):

    institution_type: InstitutionType | None = None

    status: InstitutionStatus | None = None

    city: str | None = None

    district: str | None = None

    state: str | None = None

    assigned_employee_id: int | None = None

    is_active: bool | None = None