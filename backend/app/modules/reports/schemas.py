"""
=============================================================
IOFT CRM - REPORTS SCHEMAS
=============================================================

Purpose:
    Validate report filters and standardize report responses.

=============================================================
"""

from datetime import date, datetime
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


# =============================================================
# REPORT FILTER
# =============================================================

class ReportFilter(BaseModel):
    """
    Common filters for detailed reports.
    """

    start_date: date | None = None

    end_date: date | None = None

    status: str | None = Field(
        default=None,
        max_length=50,
    )

    skip: int = Field(
        default=0,
        ge=0,
    )

    limit: int = Field(
        default=100,
        ge=1,
        le=500,
    )

    @model_validator(mode="after")
    def validate_date_range(self):

        if (
            self.start_date is not None
            and self.end_date is not None
            and self.start_date > self.end_date
        ):
            raise ValueError(
                "Start date cannot be later than end date."
            )

        return self


# =============================================================
# AVAILABLE REPORTS RESPONSE
# =============================================================

class ReportAvailableResponse(BaseModel):

    role: str

    available_reports: list[str]


# =============================================================
# REPORT SUMMARY RESPONSE
# =============================================================

class ReportSummaryResponse(BaseModel):

    role: str

    user_id: int

    user_name: str

    available_reports: list[str]

    statistics: dict[str, Any]


# =============================================================
# DETAILED REPORT RECORD RESPONSE
# =============================================================

class ReportRecordResponse(BaseModel):

    total: int

    skip: int

    limit: int

    records: list[dict[str, Any]]


# =============================================================
# REPORT EXPORT RESPONSE
# =============================================================

class ReportExportResponse(BaseModel):

    report_type: str

    exported_at: datetime

    total_records: int

    filename: str


# =============================================================
# REPORT SCHEMAS COMPLETE
# =============================================================