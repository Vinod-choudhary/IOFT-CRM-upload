from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from app.core.dependencies import get_db, require_roles
from app.database.models import User
from app.modules.leads import service
from app.modules.leads.schemas import (
    LeadCreate,
    LeadUpdate,
    LeadStatusUpdate,
    LeadResponse,
    LeadListResponse,
)


# ============================================================
# ROUTER CONFIGURATION
# ============================================================

router = APIRouter(
    prefix="/leads",
    tags=["Lead Management"],
)


# ============================================================
# ROLE PERMISSIONS
# ============================================================

READ_ROLES = (
    "ADMIN",
    "MANAGEMENT",
    "EMPLOYEE",
    "TRAINER_COORDINATOR",
)

WRITE_ROLES = (
    "ADMIN",
    "MANAGEMENT",
    "EMPLOYEE",
)

ASSIGNABLE_ROLES = {
    "ADMIN",
    "MANAGEMENT",
    "EMPLOYEE",
}


# ============================================================
# 1. CREATE LEAD
# ============================================================

@router.post(
    "/",
    response_model=LeadResponse,
    status_code=201,
)
def create_lead(
    data: LeadCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*WRITE_ROLES)
    ),
):
    return service.create_lead(
        db,
        data,
        current_user,
    )


# ============================================================
# 2. GET ALL LEADS
# ============================================================

@router.get(
    "/",
    response_model=LeadListResponse,
)
def get_leads(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
    lead_status: str | None = None,
    institution_category: str | None = None,
    priority: str | None = None,
    assigned_employee_id: int | None = Query(None, gt=0),
    institution_id: int | None = Query(None, gt=0),
    lead_source: str | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*READ_ROLES)
    ),
):
    return service.list_leads(
        db=db,
        skip=skip,
        limit=limit,
        lead_status=lead_status,
        institution_category=institution_category,
        priority=priority,
        assigned_employee_id=assigned_employee_id,
        institution_id=institution_id,
        lead_source=lead_source,
        search=search,
        current_user=current_user,
    )


# ============================================================
# 3. GET ASSIGNABLE USERS
# ============================================================

@router.get("/assignable-users")
def get_assignable_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*READ_ROLES)
    ),
):
    """
    Return active users who can be assigned to leads.

    Only exposes the fields required by the Lead Management UI.
    Does not expose passwords or complete user records.
    """

    users = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(User.is_active.is_(True))
        .order_by(User.full_name.asc())
        .all()
    )

    return {
        "total": sum(
            1
            for user in users
            if user.role
            and user.role.name.upper() in ASSIGNABLE_ROLES
        ),
        "users": [
            {
                "id": user.id,
                "full_name": user.full_name,
                "role": user.role.name,
            }
            for user in users
            if user.role
            and user.role.name.upper() in ASSIGNABLE_ROLES
        ],
    }


# ============================================================
# 4. GET LEAD BY ID
# ============================================================

@router.get(
    "/{lead_id}",
    response_model=LeadResponse,
)
def get_lead(
    lead_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*READ_ROLES)
    ),
):
    return service.get_lead(
        db,
        lead_id,
        current_user,
    )


# ============================================================
# 5. UPDATE LEAD
# ============================================================

@router.put(
    "/{lead_id}",
    response_model=LeadResponse,
)
def update_lead(
    lead_id: int,
    data: LeadUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*WRITE_ROLES)
    ),
):
    return service.update_lead(
        db,
        lead_id,
        data,
        current_user,
    )


# ============================================================
# 6. UPDATE LEAD STATUS
# ============================================================

@router.patch(
    "/{lead_id}/status",
    response_model=LeadResponse,
)
def update_lead_status(
    lead_id: int,
    data: LeadStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*WRITE_ROLES)
    ),
):
    return service.update_lead_status(
        db,
        lead_id,
        data,
        current_user,
    )


# ============================================================
# 7. ASSIGN LEAD TO EMPLOYEE
# ============================================================

@router.patch(
    "/{lead_id}/assign/{employee_id}",
    response_model=LeadResponse,
)
def assign_lead(
    lead_id: int,
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*WRITE_ROLES)
    ),
):
    return service.assign_lead(
        db,
        lead_id,
        employee_id,
        current_user,
    )