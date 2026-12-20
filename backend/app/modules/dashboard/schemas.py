"""
=============================================================
IOFT CRM - DASHBOARD SCHEMAS
=============================================================

Purpose:
    Define validated response structures for dashboard APIs.

Responsibilities:
    1. Define dashboard statistics response.
    2. Define role-based dashboard response.
    3. Validate nested dashboard statistics.
    4. Support future dashboard expansion.

=============================================================
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# =============================================================
# BASE DASHBOARD SCHEMA
# =============================================================

class DashboardBase(BaseModel):
    """
    Common dashboard configuration.
    """

    model_config = ConfigDict(
        extra="forbid",
    )


# =============================================================
# DASHBOARD STATISTICS SCHEMA
# =============================================================

class DashboardStatistics(BaseModel):
    """
    Container for statistics from different CRM modules.

    Each module contains named integer statistics.

    Example:
        {
            "institutions": {
                "total_institutions": 100,
                "total_schools": 60,
                "total_colleges": 40
            }
        }
    """

    model_config = ConfigDict(
        extra="allow",
    )

    institutions: dict[str, int] | None = None

    leads: dict[str, int] | None = None

    collaborations: dict[str, int] | None = None

    trainers: dict[str, int | dict[str, int]] | None = None

    training: dict[str, int] | None = None

    follow_ups: dict[str, int] | None = None

    users: dict[str, int] | None = None


class DashboardActivityItem(BaseModel):
    id: int
    action: str
    module_name: str
    entity_type: str
    entity_id: str | None = None
    description: str | None = None
    actor_name: str | None = None
    created_at: datetime


class DashboardFollowUpItem(BaseModel):
    id: int
    lead_id: int | None = None
    institution_id: int | None = None
    institution_name: str | None = None
    contact_name: str | None = None
    assigned_user_name: str | None = None
    interaction_type: str
    next_follow_up_date: datetime
    notes: str | None = None


# =============================================================
# DASHBOARD SUMMARY RESPONSE
# =============================================================

class DashboardSummaryResponse(BaseModel):
    """
    Main authenticated dashboard response.

    The statistics returned depend on the authenticated
    user's role and access permissions.
    """

    model_config = ConfigDict(
        extra="forbid",
    )

    role: str = Field(
        min_length=1,
        max_length=50,
    )

    user_id: int | None = Field(
        default=None,
        gt=0,
    )

    user_name: str | None = Field(
        default=None,
        max_length=150,
    )

    message: str | None = None

    statistics: DashboardStatistics = Field(
        default_factory=DashboardStatistics,
    )

    recent_activities: list["DashboardActivityItem"] = Field(
        default_factory=list,
    )

    upcoming_follow_ups: list["DashboardFollowUpItem"] = Field(
        default_factory=list,
    )


# =============================================================
# DASHBOARD MODULE STATUS RESPONSE
# =============================================================

class DashboardModuleStatusResponse(BaseModel):
    """
    Provides information about dashboard module availability.
    """

    module: str

    status: str

    description: str | None = None


# =============================================================
# DASHBOARD HEALTH RESPONSE
# =============================================================

class DashboardHealthResponse(BaseModel):
    """
    Dashboard module health information.
    """

    status: str

    module: str

    version: str

    available_features: list[str] = Field(
        default_factory=list,
    )
