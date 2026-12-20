from datetime import date, datetime
from pydantic import BaseModel, ConfigDict, Field


class CRMDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    document_name: str
    category: str
    description: str | None
    related_module: str
    related_record_id: int
    original_filename: str
    file_size: int
    mime_type: str
    status: str
    expiry_date: date | None = None
    uploaded_by_id: int
    uploaded_at: datetime
    archived_at: datetime | None


class CRMDocumentMetadata(BaseModel):
    document_name: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=1, max_length=60)
    description: str | None = Field(default=None, max_length=4000)
    related_module: str
    related_record_id: int = Field(gt=0)
    expiry_date: date | None = None


class CRMDocumentVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    document_id: int
    version_number: int
    original_filename: str
    file_size: int
    mime_type: str
    change_description: str | None
    uploaded_by_id: int
    uploaded_at: datetime


class CRMDocumentExpiryUpdate(BaseModel):
    expiry_date: date | None = None


class CRMDocumentReviewRequest(BaseModel):
    decision: str = Field(pattern=r"^(VERIFIED|REJECTED)$")
    remarks: str | None = Field(default=None, max_length=2000)


class CRMDocumentImportRowResult(BaseModel):
    row_number: int
    document_name: str | None = None
    related_module: str | None = None
    related_record_id: int | None = None
    original_filename: str | None = None
    valid: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class CRMDocumentImportPreviewResponse(BaseModel):
    filename: str
    total_rows: int
    valid_rows: int
    invalid_rows: int
    duplicate_rows: int
    execution_supported: bool = False
    message: str
    rows: list[CRMDocumentImportRowResult]
