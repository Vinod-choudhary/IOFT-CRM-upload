from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.core.dependencies import require_roles

from app.modules.users.user import User

from app.modules.collaborations import service

from app.modules.collaborations.school_partnership_schemas import (
    SchoolPartnershipCreate,
    SchoolPartnershipUpdate,
    SchoolPartnershipStatusUpdate,
    SchoolPartnershipActiveStatusUpdate,
    SchoolPartnershipResponse,
    SchoolPartnershipListResponse,
    SchoolPartnershipFilter,
    SchoolPartnershipAcademicYearCreate,
    SchoolPartnershipAcademicYearResponse,
)

from app.modules.collaborations.college_engagement_schemas import (
    CollegeEngagementCreate,
    CollegeEngagementUpdate,
    CollegeEngagementStatusUpdate,
    CollegeEngagementActiveStatusUpdate,
    CollegeEngagementResponse,
    CollegeEngagementListResponse,
    CollegeEngagementFilter,
)


router = APIRouter(
    prefix="/collaborations",
    tags=["Collaborations Management"],
)


# ============================================================
# ROLE PERMISSIONS
# ============================================================

READ_ROLES = (
    "ADMIN",
    "MANAGEMENT",
    "EMPLOYEE",
    "INSTITUTIONAL_COORDINATOR",
    "TRAINER_COORDINATOR",
    "REGIONAL_MANAGER",
)

WRITE_ROLES = (
    "ADMIN",
    "MANAGEMENT",
    "TRAINER_COORDINATOR",
    "REGIONAL_MANAGER",
)


# ============================================================
# SCHOOL PARTNERSHIP ROUTES
# ============================================================

@router.post(
    "/school-partnerships",
    response_model=SchoolPartnershipResponse,
    status_code=201,
)
def create_school_partnership(
    data: SchoolPartnershipCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.create_school_partnership(
        db,
        data,
        current_user,
    )


@router.get(
    "/school-partnerships",
    response_model=SchoolPartnershipListResponse,
)
def get_school_partnerships(
    institution_id: int | None = Query(default=None, gt=0),
    partnership_status: str | None = None,
    academic_year: str | None = None,
    is_active: bool | None = None,
    start_date_from: date | None = None,
    start_date_to: date | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*READ_ROLES)),
):
    filters = SchoolPartnershipFilter(
        institution_id=institution_id,
        partnership_status=partnership_status,
        academic_year=academic_year,
        is_active=is_active,
        start_date_from=start_date_from,
        start_date_to=start_date_to,
    )

    total, partnerships = service.list_school_partnerships(
        db,
        filters,
        skip,
        limit,
        current_user,
    )

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "partnerships": partnerships,
    }




@router.post(
    "/school-partnerships/{partnership_id}/academic-years",
    response_model=SchoolPartnershipAcademicYearResponse,
    status_code=201,
)
def create_school_partnership_academic_year(
    partnership_id: int,
    data: SchoolPartnershipAcademicYearCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.create_school_partnership_academic_year(
        db, partnership_id, data, current_user
    )


@router.get(
    "/school-partnerships/{partnership_id}/academic-years",
    response_model=list[SchoolPartnershipAcademicYearResponse],
)
def get_school_partnership_academic_years(
    partnership_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*READ_ROLES)),
):
    return service.list_school_partnership_academic_years(db, partnership_id, current_user)


@router.get(
    "/school-partnerships/{partnership_id}",
    response_model=SchoolPartnershipResponse,
)
def get_school_partnership(
    partnership_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*READ_ROLES)),
):
    return service.get_school_partnership(
        db,
        partnership_id,
        current_user,
    )


@router.put(
    "/school-partnerships/{partnership_id}",
    response_model=SchoolPartnershipResponse,
)
def update_school_partnership(
    partnership_id: int,
    data: SchoolPartnershipUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.update_school_partnership(
        db,
        partnership_id,
        data,
        current_user,
    )


@router.patch(
    "/school-partnerships/{partnership_id}/status",
    response_model=SchoolPartnershipResponse,
)
def update_school_partnership_status(
    partnership_id: int,
    data: SchoolPartnershipStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.update_school_partnership_status(
        db,
        partnership_id,
        data.partnership_status,
        current_user,
    )


@router.patch(
    "/school-partnerships/{partnership_id}/active-status",
    response_model=SchoolPartnershipResponse,
)
def update_school_partnership_active_status(
    partnership_id: int,
    data: SchoolPartnershipActiveStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.update_school_partnership_active_status(
        db,
        partnership_id,
        data.is_active,
        current_user,
    )


# ============================================================
# COLLEGE ENGAGEMENT ROUTES
# ============================================================

@router.post(
    "/college-engagements",
    response_model=CollegeEngagementResponse,
    status_code=201,
)
def create_college_engagement(
    data: CollegeEngagementCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.create_college_engagement(
        db,
        data,
        current_user,
    )


@router.get(
    "/college-engagements",
    response_model=CollegeEngagementListResponse,
)
def get_college_engagements(
    institution_id: int | None = Query(default=None, gt=0),
    engagement_type: str | None = None,
    engagement_status: str | None = None,
    academic_year: str | None = None,
    is_active: bool | None = None,
    start_date_from: date | None = None,
    start_date_to: date | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*READ_ROLES)),
):
    filters = CollegeEngagementFilter(
        institution_id=institution_id,
        engagement_type=engagement_type,
        engagement_status=engagement_status,
        academic_year=academic_year,
        is_active=is_active,
        start_date_from=start_date_from,
        start_date_to=start_date_to,
    )

    total, engagements = service.list_college_engagements(
        db,
        filters,
        skip,
        limit,
        current_user,
    )

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "engagements": engagements,
    }


@router.get(
    "/college-engagements/{engagement_id}",
    response_model=CollegeEngagementResponse,
)
def get_college_engagement(
    engagement_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*READ_ROLES)),
):
    return service.get_college_engagement(
        db,
        engagement_id,
        current_user,
    )


@router.put(
    "/college-engagements/{engagement_id}",
    response_model=CollegeEngagementResponse,
)
def update_college_engagement(
    engagement_id: int,
    data: CollegeEngagementUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.update_college_engagement(
        db,
        engagement_id,
        data,
        current_user,
    )


@router.patch(
    "/college-engagements/{engagement_id}/status",
    response_model=CollegeEngagementResponse,
)
def update_college_engagement_status(
    engagement_id: int,
    data: CollegeEngagementStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.update_college_engagement_status(
        db,
        engagement_id,
        data.engagement_status,
        current_user,
    )


@router.patch(
    "/college-engagements/{engagement_id}/active-status",
    response_model=CollegeEngagementResponse,
)
def update_college_engagement_active_status(
    engagement_id: int,
    data: CollegeEngagementActiveStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.update_college_engagement_active_status(
        db,
        engagement_id,
        data.is_active,
        current_user,
    )