from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TrainingAttendanceUpsert(BaseModel):
    enrolled_count: int = Field(ge=0)
    present_count: int = Field(ge=0)
    absent_count: int = Field(ge=0)
    remarks: Optional[str] = Field(default=None, max_length=5000)

    @model_validator(mode="after")
    def validate_counts(self):
        if self.present_count + self.absent_count != self.enrolled_count:
            raise ValueError("Present count plus absent count must equal enrolled count.")
        return self


class TrainingAttendanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    training_session_id: int
    enrolled_count: int
    present_count: int
    absent_count: int
    remarks: Optional[str] = None
    recorded_by_id: int
    recorded_at: datetime
    updated_at: datetime


class BatchAttendanceSummary(BaseModel):
    batch_id: int
    sessions_recorded: int
    enrolled_count: int
    present_count: int
    absent_count: int
    attendance_percentage: float
