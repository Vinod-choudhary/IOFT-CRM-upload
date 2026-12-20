from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints
from typing import Annotated


IdentityName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=2, max_length=150),
]

IdentityPhone = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=7, max_length=20),
]


class TrainerIdentityRequestCreate(BaseModel):
    full_name: Optional[IdentityName] = None
    email: Optional[EmailStr] = None
    phone: Optional[IdentityPhone] = None


class TrainerIdentityOTPVerify(BaseModel):
    otp: str = Field(
        min_length=6,
        max_length=6,
        pattern=r"^[0-9]{6}$",
    )


class TrainerIdentityReview(BaseModel):
    review_note: Optional[str] = Field(
        default=None,
        max_length=2000,
    )


class TrainerIdentityRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trainer_id: int
    requested_by_user_id: int

    requested_full_name: Optional[str] = None
    requested_email: Optional[str] = None
    requested_phone: Optional[str] = None

    email_verified_at: Optional[datetime] = None

    status: str

    reviewed_by_user_id: Optional[int] = None
    reviewed_at: Optional[datetime] = None
    review_note: Optional[str] = None

    created_at: datetime
    updated_at: datetime