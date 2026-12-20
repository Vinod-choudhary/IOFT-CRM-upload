from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

class TemplateCreate(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    agreement_type: str = Field(min_length=2, max_length=60)
    body: str = Field(min_length=1)

class TemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; name: str; agreement_type: str; version: int; body: str; is_active: bool

class AgreementCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    agreement_type: str = Field(min_length=2, max_length=60)
    institution_id: int | None = Field(default=None, gt=0)
    collaboration_type: str | None = Field(default=None, max_length=40)
    collaboration_id: int | None = Field(default=None, gt=0)
    template_id: int | None = Field(default=None, gt=0)
    content_snapshot: str = Field(min_length=1)
    expiry_date: datetime | None = None

class AgreementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; agreement_uid: str; title: str; agreement_type: str; template_id: int | None
    template_version: int | None; institution_id: int | None; collaboration_type: str | None
    collaboration_id: int | None; status: str; content_snapshot: str; expiry_date: datetime | None
    created_by_id: int; created_at: datetime; updated_at: datetime

class AcceptanceCreate(BaseModel):
    representative_name: str = Field(min_length=2, max_length=180)
    representative_email: str = Field(min_length=5, max_length=255)
    acceptance_method: str = Field(pattern=r"^(IN_PERSON|EMAIL_CONFIRMATION|E_SIGNATURE_PROVIDER)$")
    evidence_reference: str | None = Field(default=None, max_length=500)
    confirm_exact_version: bool
