from datetime import datetime
import csv
import io

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)
from fastapi.responses import StreamingResponse
from sqlalchemy import func

from sqlalchemy.orm import Session

from app.core.dependencies import (
    get_current_user,
    get_db,
    require_roles,
)

from app.modules.users.user import User

from app.modules.audit.service import audit_service
from app.modules.audit.models import AuditLog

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

# ============================================================
# DOCUMENT AUDIT REPORTING
# ============================================================

DOCUMENT_AUDIT_MODULE = "Document Management"


def _document_audit_query(db: Session, start_date: datetime | None, end_date: datetime | None):
    query = db.query(AuditLog).filter(
        AuditLog.module_name == DOCUMENT_AUDIT_MODULE
    )
    if start_date:
        query = query.filter(AuditLog.created_at >= start_date)
    if end_date:
        query = query.filter(AuditLog.created_at <= end_date)
    return query


@router.get(
    "/documents/summary",
    summary="Get document activity and lifecycle summary",
    dependencies=[Depends(require_roles(*AUDIT_READ_ROLES))],
)
def get_document_audit_summary(
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    db: Session = Depends(get_db),
):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Start date cannot be later than end date.",
        )
    query = _document_audit_query(db, start_date, end_date)
    total = query.count()
    grouped = (
        query.with_entities(AuditLog.action, func.count(AuditLog.id))
        .group_by(AuditLog.action)
        .all()
    )
    return {
        "total_events": total,
        "by_action": {action: count for action, count in grouped},
        "start_date": start_date,
        "end_date": end_date,
    }


@router.get(
    "/documents/export.csv",
    summary="Export document audit activity as CSV",
    dependencies=[Depends(require_roles(*AUDIT_READ_ROLES))],
)
def export_document_audit_csv(
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    actor_id: int | None = Query(None, gt=0),
    action: str | None = Query(None, max_length=50),
    skip: int = Query(0, ge=0),
    limit: int = Query(5000, ge=1, le=20000),
    db: Session = Depends(get_db),
):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Start date cannot be later than end date.",
        )
    query = _document_audit_query(db, start_date, end_date)
    if actor_id is not None:
        query = query.filter(AuditLog.actor_id == actor_id)
    if action:
        query = query.filter(AuditLog.action == action.strip().upper())
    records = (
        query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset(skip).limit(limit).all()
    )

    def safe_cell(value):
        text_value = "" if value is None else str(value)
        # Prevent spreadsheet formula execution in exported cells.
        if text_value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
            return "'" + text_value
        return text_value

    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow([
        "Audit ID", "Timestamp", "Actor ID", "Action", "Module",
        "Entity Type", "Entity ID", "Description", "IP Address",
    ])
    for record in records:
        writer.writerow([safe_cell(value) for value in (
            record.id, record.created_at.isoformat() if record.created_at else None,
            record.actor_id, record.action, record.module_name,
            record.entity_type, record.entity_id, record.description,
            record.ip_address,
        )])

    content = "\ufeff" + buffer.getvalue()
    return StreamingResponse(
        iter([content]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=ioft-document-audit.csv"},
    )


# ============================================================
# DOCUMENT SECURITY INCIDENT MONITORING
# ============================================================

@router.get(
    "/documents/security",
    summary="Get denied document access attempts",
    dependencies=[Depends(require_roles(*AUDIT_READ_ROLES))],
)
def get_document_security_events(
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    actor_id: int | None = Query(None, gt=0),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Return minimal denied-access telemetry; ADMIN/MANAGEMENT only."""
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Start date cannot be later than end date.",
        )
    query = db.query(AuditLog).filter(
        AuditLog.module_name == DOCUMENT_AUDIT_MODULE,
        AuditLog.action == "DOCUMENT_ACCESS_DENIED",
    )
    if start_date:
        query = query.filter(AuditLog.created_at >= start_date)
    if end_date:
        query = query.filter(AuditLog.created_at <= end_date)
    if actor_id is not None:
        query = query.filter(AuditLog.actor_id == actor_id)
    total = query.count()
    records = (
        query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return {"total": total, "skip": skip, "limit": limit, "records": records}


@router.get(
    "/documents/security/summary",
    summary="Summarize denied document access attempts",
    dependencies=[Depends(require_roles(*AUDIT_READ_ROLES))],
)
def get_document_security_summary(
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    db: Session = Depends(get_db),
):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Start date cannot be later than end date.",
        )
    query = db.query(AuditLog).filter(
        AuditLog.module_name == DOCUMENT_AUDIT_MODULE,
        AuditLog.action == "DOCUMENT_ACCESS_DENIED",
    )
    if start_date:
        query = query.filter(AuditLog.created_at >= start_date)
    if end_date:
        query = query.filter(AuditLog.created_at <= end_date)
    total = query.count()
    by_actor = (
        query.with_entities(AuditLog.actor_id, func.count(AuditLog.id))
        .group_by(AuditLog.actor_id)
        .all()
    )
    return {
        "total_denied_attempts": total,
        "by_actor_id": {str(actor_id) if actor_id is not None else "unknown": count for actor_id, count in by_actor},
        "start_date": start_date,
        "end_date": end_date,
    }


# ============================================================
# GENERAL AUDIT LOG CSV EXPORT
# ============================================================

@router.get(
    "/export.csv",
    summary="Export filtered audit activity as CSV",
    dependencies=[Depends(require_roles(*AUDIT_READ_ROLES))],
)
def export_audit_logs_csv(
    actor_id: int | None = Query(None, gt=0),
    action: str | None = Query(None, max_length=50),
    module_name: str | None = Query(None, max_length=100),
    entity_type: str | None = Query(None, max_length=100),
    entity_id: str | None = Query(None, max_length=100),
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(5000, ge=1, le=20000),
    db: Session = Depends(get_db),
):
    """Export general CRM audit events; sensitive old/new JSON is excluded."""
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Start date cannot be later than end date.",
        )

    query = db.query(AuditLog)
    if actor_id is not None:
        query = query.filter(AuditLog.actor_id == actor_id)
    if action:
        query = query.filter(AuditLog.action == action.strip().upper())
    if module_name:
        query = query.filter(AuditLog.module_name.ilike(f"%{module_name.strip()}%"))
    if entity_type:
        query = query.filter(AuditLog.entity_type.ilike(f"%{entity_type.strip()}%"))
    if entity_id:
        query = query.filter(AuditLog.entity_id == entity_id.strip())
    if start_date:
        query = query.filter(AuditLog.created_at >= start_date)
    if end_date:
        query = query.filter(AuditLog.created_at <= end_date)

    records = (
        query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset(skip).limit(limit).all()
    )

    def safe_cell(value):
        text_value = "" if value is None else str(value)
        if text_value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
            return "'" + text_value
        return text_value

    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow([
        "Audit ID", "Timestamp", "Actor ID", "Action", "Module",
        "Entity Type", "Entity ID", "Description", "IP Address", "User Agent",
    ])
    for record in records:
        writer.writerow([safe_cell(value) for value in (
            record.id, record.created_at.isoformat() if record.created_at else None,
            record.actor_id, record.action, record.module_name, record.entity_type,
            record.entity_id, record.description, record.ip_address, record.user_agent,
        )])

    content = "\ufeff" + buffer.getvalue()
    return StreamingResponse(
        iter([content]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": "attachment; filename=ioft-audit-activity.csv",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Export-Record-Count": str(len(records)),
        },
    )
