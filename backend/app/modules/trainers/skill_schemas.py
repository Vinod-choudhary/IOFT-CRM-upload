from datetime import datetime
from typing import Literal, Optional, Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)


# ============================================================
# ENUMERATION TYPES
# ============================================================

ProficiencyLevel = Literal[
    "BEGINNER",
    "INTERMEDIATE",
    "ADVANCED",
    "EXPERT",
]


# ============================================================
# REUSABLE VALIDATION TYPES
# ============================================================

SkillName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=150,
    ),
]


# ============================================================
# BASE TRAINER SKILL SCHEMA
# ============================================================

class TrainerSkillBase(BaseModel):
    """
    Common fields shared by trainer skill creation and updates.
    """

    skill_name: SkillName
    technical_domain: Optional[str] = Field(default=None, min_length=2, max_length=150)

    proficiency_level: Optional[ProficiencyLevel] = None


# ============================================================
# TRAINER SKILL CREATE SCHEMA
# ============================================================

class TrainerSkillCreate(TrainerSkillBase):
    """
    Schema for adding a skill to a trainer profile.
    """

    trainer_id: int = Field(
        gt=0,
    )


# ============================================================
# TRAINER SKILL UPDATE SCHEMA
# ============================================================

class TrainerSkillUpdate(BaseModel):
    """
    Schema for updating an existing trainer skill.

    All fields are optional for partial updates.
    """

    model_config = ConfigDict(extra="forbid")

    skill_name: Optional[SkillName] = None
    technical_domain: Optional[str] = Field(default=None, min_length=2, max_length=150)

    proficiency_level: Optional[ProficiencyLevel] = None


# ============================================================
# TRAINER SKILL RESPONSE SCHEMA
# ============================================================

class TrainerSkillResponse(BaseModel):
    """
    Response schema for a single trainer skill.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int

    trainer_id: int

    skill_name: str
    technical_domain: Optional[str] = None

    proficiency_level: Optional[str] = None

    created_at: datetime


# ============================================================
# TRAINER SKILL LIST RESPONSE SCHEMA
# ============================================================

class TrainerSkillListResponse(BaseModel):
    """
    Response schema for retrieving trainer skills.
    """

    total: int

    skills: list[TrainerSkillResponse]


# ============================================================
# TRAINER SKILL FILTER SCHEMA
# ============================================================

class TrainerSkillFilter(BaseModel):
    """
    Filtering options for trainer skills.
    """

    trainer_id: Optional[int] = Field(
        default=None,
        gt=0,
    )

    skill_name: Optional[str] = Field(
        default=None,
        max_length=150,
    )

    proficiency_level: Optional[ProficiencyLevel] = None
