from datetime import date, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, computed_field


TrainerDocumentType = Literal[
    "RESUME",
    "QUALIFICATION_CERTIFICATE",
    "PROFESSIONAL_CERTIFICATION",
    "OTHER",
]


class TrainerDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trainer_id: int
    title: str
    description: str | None
    document_status: str
    expires_on: date | None
    archived_at: datetime | None
    document_type: TrainerDocumentType
    original_filename: str
    file_size: int
    mime_type: str
    uploaded_by_id: int
    uploaded_at: datetime

    @computed_field
    @property
    def file_format(self) -> str:
        return Path(self.original_filename).suffix.removeprefix(".").upper()
