from datetime import date, datetime
from typing import Annotated, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

QualificationType = Literal["QUALIFICATION", "CERTIFICATION"]
QualificationTitle = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=2, max_length=255),
]

class TrainerQualificationCreate(BaseModel):
    trainer_id: int = Field(gt=0)
    record_type: QualificationType
    title: QualificationTitle
    issuing_organisation: Optional[str] = Field(default=None, max_length=255)
    credential_number: Optional[str] = Field(default=None, max_length=150)
    issued_on: Optional[date] = None
    expires_on: Optional[date] = None
    notes: Optional[str] = Field(default=None, max_length=10000)
    supporting_document_id: Optional[int] = Field(default=None, gt=0)
    @model_validator(mode="after")
    def validate_dates(self):
        if self.issued_on and self.expires_on and self.expires_on < self.issued_on:
            raise ValueError("Expiry date cannot be earlier than issue date.")
        return self


class TrainerQualificationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    record_type: Optional[QualificationType] = None
    title: Optional[QualificationTitle] = None
    issuing_organisation: Optional[str] = Field(default=None, max_length=255)
    credential_number: Optional[str] = Field(default=None, max_length=150)
    issued_on: Optional[date] = None
    expires_on: Optional[date] = None
    notes: Optional[str] = Field(default=None, max_length=10000)
    supporting_document_id: Optional[int] = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_dates(self):
        if self.issued_on and self.expires_on and self.expires_on < self.issued_on:
            raise ValueError("Expiry date cannot be earlier than issue date.")
        return self


class TrainerQualificationResponse(BaseModel):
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
