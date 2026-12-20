"""
=============================================================
IOFT CRM - REPORTS ROUTES
=============================================================

Purpose:
    Expose role-based Reports and Analytics APIs.

Endpoints:
    1. GET /reports/available
    2. GET /reports/summary
    3. GET /reports/{report_type}

=============================================================
"""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_roles
from app.modules.users.user import User
from app.modules.reports import service
from app.modules.reports.export_service import build_report_export


# =============================================================
# ROUTER CONFIGURATION
# =============================================================

router = APIRouter(
    prefix="/reports",
    tags=["Reports and Analytics"],
)


# =============================================================
# ROLE CONFIGURATION
# =============================================================

REPORT_ACCESS_ROLES = (
    "ADMIN",
    "MANAGEMENT",
    "REGIONAL_MANAGER",
    "EMPLOYEE",
    "TRAINER_COORDINATOR",
    "TRAINER",
)


# =============================================================
# 1. GET AVAILABLE REPORTS
# =============================================================

@router.get(
    "/available",
    summary="Get available reports",
)
def get_available_reports(
    current_user: User = Depends(
        require_roles(*REPORT_ACCESS_ROLES)
    ),
):
    """
    Return report categories accessible to the current user.
    """

    return {
        "role": service.get_user_role(current_user),
        "available_reports": sorted(
            service.get_allowed_reports(current_user)
        ),
    }


# =============================================================
# 2. GET REPORT SUMMARY
# =============================================================

@router.get(
    "/summary",
    summary="Get reports summary",
)
def get_reports_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*REPORT_ACCESS_ROLES)
    ),
):
    """
    Generate database-driven report statistics.

    Report visibility follows the authenticated user's role.
    """

    return service.get_reports_summary(
        db=db,
        current_user=current_user,
    )




# =============================================================
# 4. PERMISSION-AWARE CSV EXPORT
# =============================================================

@router.get(
    "/{report_type}/export",
    summary="Export a permission-scoped report as CSV, XLSX or PDF",
)
def export_detailed_report(
    report_type: str,
    request: Request,
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    status: Optional[str] = Query(default=None),
    export_format: str = Query(default="csv", alias="format"),
    scope: str = Query(default="all", pattern="^(all|page)$"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*REPORT_ACCESS_ROLES)),
):
    content, filename, media_type, record_count = build_report_export(
        db=db,
        current_user=current_user,
        report_type=report_type,
        start_date=start_date,
        end_date=end_date,
        status=status,
        export_format=export_format,
        scope=scope,
        skip=skip,
        limit=limit,
        request=request,
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Export-Record-Count": str(record_count),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


# =============================================================
# 3. GET DETAILED REPORT
# =============================================================

@router.get(
    "/{report_type}",
    summary="Get detailed report",
)
def get_detailed_report(
    report_type: str,

    start_date: Optional[date] = Query(
        default=None,
        description="Filter records from this date",
    ),

    end_date: Optional[date] = Query(
        default=None,
        description="Filter records up to this date",
    ),

    status: Optional[str] = Query(
        default=None,
        description="Filter records by status",
    ),

    skip: int = Query(
        default=0,
        ge=0,
        description="Number of records to skip",
    ),

    limit: int = Query(
        default=100,
        ge=1,
        le=500,
        description="Maximum number of records to return",
    ),

    db: Session = Depends(get_db),

    current_user: User = Depends(
        require_roles(*REPORT_ACCESS_ROLES)
    ),
):
    """
    Generate a detailed report based on report type.

    Supported report categories depend on the authenticated
    user's role and the permissions configured in service.py.

    Optional filters:
        - start_date
        - end_date
        - status
        - skip
        - limit
    """

    return service.get_detailed_report(
        db=db,
        current_user=current_user,
        report_type=report_type,
        start_date=start_date,
        end_date=end_date,
        status=status,
        skip=skip,
        limit=limit,
    )


# =============================================================
# REPORTS ROUTES COMPLETE
# =============================================================