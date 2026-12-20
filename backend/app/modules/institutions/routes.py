"""
============================================================
IOFT CRM - INSTITUTIONS ROUTES
============================================================

Responsibilities:
    - Expose institution API endpoints.
    - Enforce role-based access control.
    - Validate request/query parameters through FastAPI/Pydantic.
    - Delegate database and business logic to institutions.service.

The service module contains the CRUD, duplicate detection, category
change validation, transaction handling, and audit-log operations.
============================================================
"""

import logging

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.core.dependencies import require_roles

from app.modules.institutions import service as institution_service
from app.modules.institutions.schemas import (
    InstitutionCreate,
    InstitutionUpdate,
    InstitutionResponse,
    InstitutionListResponse,
    InstitutionStatusUpdate,
)

logger = logging.getLogger(__name__)


# ============================================================
# ROUTER CONFIGURATION
# ============================================================

router = APIRouter(
    prefix="/institutions",
    tags=["Institutions"],
)


# ============================================================
# ROLE-BASED ACCESS CONTROL
# ============================================================

READ_ROLES = (
    "ADMIN",
    "MANAGEMENT",
    "EMPLOYEE",
    "REGIONAL_MANAGER",
    "TRAINER_COORDINATOR",
    "TRAINER",
)

WRITE_ROLES = (
    "ADMIN",
    "MANAGEMENT",
    "EMPLOYEE",
    "REGIONAL_MANAGER",
)

MANAGE_STATUS_ROLES = (
    "ADMIN",
    "MANAGEMENT",
)


def get_institution_reader():
    """Dependency allowing all five CRM roles to read institutions."""
    return Depends(require_roles(*READ_ROLES))


def get_institution_writer():
    """Dependency allowing Admin, Management and Employee to write."""
    return Depends(require_roles(*WRITE_ROLES))


def get_institution_manager():
    """Dependency allowing Admin and Management to change active status."""
    return Depends(require_roles(*MANAGE_STATUS_ROLES))


# ============================================================
# BACKWARD-COMPATIBILITY HELPER EXPORTS
# ============================================================

normalize_name = institution_service.normalize_name
normalize_city = institution_service.normalize_city
get_institution_audit_values = institution_service.get_institution_audit_values
get_request_audit_metadata = institution_service.get_request_audit_metadata
get_institution_or_404 = institution_service.get_institution_or_404
find_duplicate_institution = institution_service.find_duplicate_institution
validate_institution_type_change = (
    institution_service.validate_institution_type_change
)


# ============================================================
# CREATE INSTITUTION
# ============================================================

@router.post(
    "/",
    response_model=InstitutionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_institution(
    institution_data: InstitutionCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    """Create a school or college and record the audit event."""
    return institution_service.create_institution(
        db=db,
        data=institution_data,
        request=request,
        current_user=current_user,
    )


# ============================================================
# GET ALL INSTITUTIONS - SEARCH, FILTER, SORT AND PAGINATION
# ============================================================

@router.get(
    "/",
    response_model=InstitutionListResponse,
)
def get_institutions(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),

    # Basic filters
    institution_type: str | None = Query(default=None),
    city: str | None = Query(default=None),
    state: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),

    # Advanced filters
    search: str | None = Query(default=None, max_length=150),
    district: str | None = Query(default=None),
    status_filter: str | None = Query(default=None),
    assigned_employee_id: int | None = Query(default=None, ge=1),

    # Sorting
    sort_by: str = Query(default="created_at"),
    sort_order: str = Query(default="desc"),

    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*READ_ROLES)),
):
    """
    Retrieve institutions with keyword search, filters,
    sorting and pagination.
    """

    return institution_service.list_institutions(
        db=db,
        skip=skip,
        limit=limit,
        institution_type=institution_type,
        city=city,
        state=state,
        is_active=is_active,
        search=search,
        district=district,
        status_filter=status_filter,
        assigned_employee_id=assigned_employee_id,
        sort_by=sort_by,
        sort_order=sort_order,
        current_user=current_user,
    )


# ============================================================
# GET INSTITUTION BY ID
# ============================================================

@router.get(
    "/{institution_id}",
    response_model=InstitutionResponse,
)
def get_institution(
    institution_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*READ_ROLES)),
):
    """Retrieve one institution by its ID."""
    return institution_service.get_institution(
        db=db,
        institution_id=institution_id,
        current_user=current_user,
    )


# ============================================================
# UPDATE INSTITUTION
# ============================================================

@router.put(
    "/{institution_id}",
    response_model=InstitutionResponse,
)
def update_institution(
    institution_id: int,
    institution_data: InstitutionUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    """Update supplied institution fields and record the audit event."""
    return institution_service.update_institution(
        db=db,
        institution_id=institution_id,
        data=institution_data,
        request=request,
        current_user=current_user,
    )


# ============================================================
# UPDATE INSTITUTION STATUS
# ============================================================

@router.patch(
    "/{institution_id}/status",
    response_model=InstitutionResponse,
)
def change_institution_status(
    institution_id: int,
    status_data: InstitutionStatusUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*MANAGE_STATUS_ROLES)),
):
    """Set an institution to ACTIVE, INACTIVE, PROSPECT or ARCHIVED."""
    return institution_service.set_institution_status(
        db=db,
        institution_id=institution_id,
        new_status=status_data.status,
        request=request,
        current_user=current_user,
    )


# ============================================================
# DEACTIVATE INSTITUTION
# ============================================================

@router.patch(
    "/{institution_id}/deactivate",
    response_model=InstitutionResponse,
)
def deactivate_institution(
    institution_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*MANAGE_STATUS_ROLES)),
):
    """Deactivate an institution without deleting historical records."""
    return institution_service.update_institution_status(
        db=db,
        institution_id=institution_id,
        is_active=False,
        request=request,
        current_user=current_user,
    )


# ============================================================
# REACTIVATE INSTITUTION
# ============================================================

@router.patch(
    "/{institution_id}/reactivate",
    response_model=InstitutionResponse,
)
def reactivate_institution(
    institution_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*MANAGE_STATUS_ROLES)),
):
    """Reactivate a previously deactivated institution."""
    return institution_service.update_institution_status(
        db=db,
        institution_id=institution_id,
        is_active=True,
        request=request,
        current_user=current_user,
    )