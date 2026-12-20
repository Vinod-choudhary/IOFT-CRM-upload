from datetime import date, datetime
from typing import Literal, Optional
from zoneinfo import ZoneInfo
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from typing import Annotated

InstitutionCategory = Literal["SCHOOL", "COLLEGE"]
EngagementType = Literal[
    "WORKSHOP", "SEMINAR", "INTERNSHIP", "INDUSTRIAL_VISIT",
    "PLACEMENT_DRIVE", "TRAINING", "OTHER"
]
CRM_TIMEZONE = ZoneInfo("Asia/Kolkata")

InstitutionName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)
]
CollaborationName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)
]
AcademicYear = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=4, max_length=20)
]

class LeadConversionRequest(BaseModel):
    """Fields required to convert a lead into a school/college collaboration."""
    model_config = ConfigDict(extra="forbid")

    institution_id: Optional[int] = Field(default=None, gt=0)
    institution_name: Optional[InstitutionName] = None
    institution_category: InstitutionCategory
    city: Optional[str] = Field(default=None, max_length=100)
    address: Optional[str] = Field(default=None, max_length=500)
    state: Optional[str] = Field(default=None, max_length=100)
    pincode: Optional[str] = Field(default=None, max_length=10)

    conversion_date: date = Field(
        default_factory=lambda: datetime.now(CRM_TIMEZONE).date()
    )
    start_date: date
    end_date: Optional[date] = None
    collaboration_name: CollaborationName
    academic_year: AcademicYear
    engagement_type: Optional[EngagementType] = None
    description: Optional[str] = Field(default=None, max_length=10000)
    remarks: Optional[str] = Field(default=None, max_length=5000)

    @model_validator(mode="after")
    def validate_conversion(self):
        if self.institution_id is None and not self.institution_name:
            raise ValueError("Provide institution_id or institution_name.")
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("end_date cannot be earlier than start_date.")
        if self.institution_category == "COLLEGE" and self.engagement_type is None:
            raise ValueError("engagement_type is required for college conversion.")
        if self.institution_category == "SCHOOL" and self.engagement_type is not None:
            raise ValueError("engagement_type is only used for college conversion.")
        return self
