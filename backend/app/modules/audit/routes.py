from datetime import datetime

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)
from sqlalchemy.orm import Session

from app.core.dependencies import (
    get_current_user,
    get_db,
    require_roles,
)

from app.modules.users.user import User

from app.modules.audit.service import audit_service

from app.modules.audit.schemas import (
    AuditLogResponse,
    AuditLogListResponse,
)


# ============================================================
# ROUTER CONFIGURATION
# ============================================================

router = APIRouter(
    prefix="/audit",
    tags=["Audit Logs and Activity Tracking"],
)


# ============================================================
# ACCESS CONTROL
# ============================================================

AUDIT_READ_ROLES = (
    "ADMIN",
    "MANAGEMENT",
)


# ============================================================
# 1. GET ALL AUDIT LOGS
# ============================================================

@router.get(
    "/",
    response_model=AuditLogListResponse,
    summary="Get audit logs",
    dependencies=[
        Depends(require_roles(*AUDIT_READ_ROLES))
    ],
)
def get_audit_logs(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),

    actor_id: int | None = Query(None, gt=0),

    action: str | None = Query(None, max_length=50),

    module_name: str | None = Query(None, max_length=100),

    entity_type: str | None = Query(None, max_length=100),

    entity_id: str | None = Query(None, max_length=100),

    start_date: datetime | None = None,

    end_date: datetime | None = None,

    db: Session = Depends(get_db),
):
    """
    Retrieve audit records with filtering and pagination.

    Accessible to:
        ADMIN
        MANAGEMENT
    """

    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Start date cannot be later than end date.",
        )

    records, total = audit_service.list_logs(
        db,
        skip=skip,
        limit=limit,
        actor_id=actor_id,
        action=action,
        module_name=module_name,
        entity_type=entity_type,
        entity_id=entity_id,
        start_date=start_date,
        end_date=end_date,
    )

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "records": records,
    }


# ============================================================
# 2. GET AUDIT LOG BY ID
# ============================================================

@router.get(
    "/{audit_id}",
    response_model=AuditLogResponse,
    summary="Get audit log by ID",
    dependencies=[
        Depends(require_roles(*AUDIT_READ_ROLES))
    ],
)
def get_audit_log(
    audit_id: int,
    db: Session = Depends(get_db),
):
    """
    Retrieve a specific audit record.
    """

    audit_record = audit_service.get_log(
        db,
        audit_id,
    )

    if audit_record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audit record not found.",
        )

    return audit_record


# ============================================================
# 3. GET USER ACTIVITY HISTORY
# ============================================================

@router.get(
    "/users/{user_id}/activity",
    response_model=AuditLogListResponse,
    summary="Get user activity history",
    dependencies=[
        Depends(require_roles(*AUDIT_READ_ROLES))
    ],
)
def get_user_activity(
    user_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """
    Retrieve the activity history of a specific user.
    """

    records, total = audit_service.get_user_activity(
        db,
        user_id,
        skip=skip,
        limit=limit,
    )

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "records": records,
    }


# ============================================================
# 4. GET RECORD CHANGE HISTORY
# ============================================================

@router.get(
    "/entity/{entity_type}/{entity_id}",
    response_model=AuditLogListResponse,
    summary="Get entity audit history",
    dependencies=[
        Depends(require_roles(*AUDIT_READ_ROLES))
    ],
)
def get_entity_history(
    entity_type: str,
    entity_id: str,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """
    Retrieve historical changes for a specific CRM record.
    """

    records, total = audit_service.get_entity_history(
        db,
        entity_type,
        entity_id,
        skip=skip,
        limit=limit,
    )

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "records": records,
    }