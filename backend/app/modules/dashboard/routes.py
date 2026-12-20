"""
=============================================================
IOFT CRM - DASHBOARD API ROUTES
=============================================================

Purpose:
    Expose dashboard functionality through REST APIs.

Endpoints:
    GET /dashboard/summary
        Returns role-based dashboard statistics.

    GET /dashboard/health
        Returns dashboard module health information.

Security:
    All dashboard summary requests require authentication
    and one of the configured CRM roles.

=============================================================
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database.session import get_db

from app.core.dependencies import require_roles

from app.modules.users.user import User

from app.modules.dashboard import service

from app.modules.dashboard.schemas import (
    DashboardSummaryResponse,
    DashboardHealthResponse,
)


# =============================================================
# ROUTER CONFIGURATION
# =============================================================

router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard and Analytics"],
)


# =============================================================
# ROLE PERMISSIONS
# =============================================================

DASHBOARD_ROLES = (
    "ADMIN",
    "MANAGEMENT",
    "REGIONAL_MANAGER",
    "EMPLOYEE",
    "TRAINER_COORDINATOR",
    "TRAINER",
)


# =============================================================
# DASHBOARD SUMMARY
# =============================================================

@router.get(
    "/summary",
    response_model=DashboardSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get dashboard summary",
    description=(
        "Returns dashboard statistics based on the "
        "authenticated user's role."
    ),
)
def get_dashboard_summary(
    db: Session = Depends(get_db),

    current_user: User = Depends(
        require_roles(*DASHBOARD_ROLES)
    ),
):
    """
    Retrieve role-based dashboard statistics.

    ADMIN:
        Organization-wide operational statistics.

    MANAGEMENT:
        Organization-wide business statistics.

    EMPLOYEE:
        Assigned lead and follow-up statistics.

    TRAINER_COORDINATOR:
        Trainer, collaboration and training statistics.

    TRAINER:
        Assigned training statistics.
    """

    return service.get_dashboard_summary(
        db=db,
        current_user=current_user,
    )


# =============================================================
# DASHBOARD MODULE HEALTH
# =============================================================

@router.get(
    "/health",
    response_model=DashboardHealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Dashboard module health",
    description=(
        "Returns the availability and supported features "
        "of the dashboard module."
    ),
)
def dashboard_health():

    return {
        "status": "available",
        "module": "Dashboard and Analytics",
        "version": "1.0.0",
        "available_features": [
            "Role-based dashboard",
            "Institution statistics",
            "Lead statistics",
            "School partnership statistics",
            "College engagement statistics",
            "Trainer statistics",
            "Training program statistics",
            "Batch statistics",
            "Training session statistics",
            "Trainer assignment statistics",
            "Follow-up statistics",
            "User statistics",
        ],
    }