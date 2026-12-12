from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# ============================================================
# AUDIT LOG RESPONSE SCHEMA
# ============================================================

class AuditLogResponse(BaseModel):
    """
    Schema for returning an individual audit log.
    """

    id: int

    actor_id: int | None = None

    action: str

    module_name: str

    entity_type: str

    entity_id: str | None = None

    description: str | None = None

    old_values: dict | None = None

    new_values: dict | None = None

    ip_address: str | None = None

    user_agent: str | None = None

    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
    )


# ============================================================
# PAGINATED AUDIT LOG RESPONSE
# ============================================================

class AuditLogListResponse(BaseModel):
    """
    Schema for paginated audit log results.
    """

    total: int

    skip: int

    limit: int

    records: list[AuditLogResponse]


# ============================================================
# AUDIT LOG FILTER SCHEMA
# ============================================================

class AuditLogFilter(BaseModel):
    """
    Schema for validating audit log filters.
    """

    actor_id: int | None = Field(
        default=None,
        gt=0,
    )

    action: str | None = Field(
        default=None,
        max_length=50,
    )

    module_name: str | None = Field(
        default=None,
        max_length=100,
    )

    entity_type: str | None = Field(
        default=None,
        max_length=100,
    )

    entity_id: str | None = Field(
        default=None,
        max_length=100,
    )

    start_date: datetime | None = None

    end_date: datetime | None = None

    skip: int = Field(
        default=0,
        ge=0,
    )

    limit: int = Field(
        default=50,
        ge=1,
        le=200,
    )