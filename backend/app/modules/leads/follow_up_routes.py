from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_roles
from app.modules.leads.follow_up_schemas import (
    FollowUpCreate,
    FollowUpUpdate,
    FollowUpStatusUpdate,
    FollowUpResponse,
    FollowUpListResponse,
    FollowUpFilter,
)
from app.modules.leads import follow_up_service


router = APIRouter(
    prefix="/follow-ups",
    tags=["Follow-ups"],
)

READ_ROLES = (
    "ADMIN",
    "MANAGEMENT",
    "REGIONAL_MANAGER",
    "EMPLOYEE",
    "TRAINER_COORDINATOR",
)

WRITE_ROLES = (
    "ADMIN",
    "MANAGEMENT",
    "REGIONAL_MANAGER",
    "EMPLOYEE",
)


@router.post(
    "/",
    response_model=FollowUpResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_follow_up(
    data: FollowUpCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    return follow_up_service.create_follow_up(
        db=db,
        data=data,
        current_user=current_user,
    )


@router.get(
    "/",
    response_model=FollowUpListResponse,
)
def list_follow_ups(
    filters: FollowUpFilter = Depends(),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*READ_ROLES)),
):
    # Pass the filter fields explicitly because the service accepts
    # individual filter arguments, not a `filters` object.
    return follow_up_service.list_follow_ups(
        db=db,
        skip=skip,
        limit=limit,
        lead_id=filters.lead_id,
        institution_id=filters.institution_id,
        contact_id=filters.contact_id,
        assigned_user_id=filters.assigned_user_id,
        interaction_type=filters.interaction_type,
        follow_up_status=filters.follow_up_status,
        interaction_from=filters.interaction_from,
        interaction_to=filters.interaction_to,
        next_follow_up_from=filters.next_follow_up_from,
        next_follow_up_to=filters.next_follow_up_to,
        current_user=current_user,
    )


@router.get(
    "/{follow_up_id}",
    response_model=FollowUpResponse,
)
def get_follow_up(
    follow_up_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*READ_ROLES)),
):
    return follow_up_service.get_follow_up(
        db=db,
        follow_up_id=follow_up_id,
        current_user=current_user,
    )


@router.put(
    "/{follow_up_id}",
    response_model=FollowUpResponse,
)
def update_follow_up(
    follow_up_id: int,
    data: FollowUpUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    return follow_up_service.update_follow_up(
        db=db,
        follow_up_id=follow_up_id,
        data=data,
        current_user=current_user,
    )


@router.patch(
    "/{follow_up_id}/status",
    response_model=FollowUpResponse,
)
def update_follow_up_status(
    follow_up_id: int,
    data: FollowUpStatusUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    return follow_up_service.update_follow_up_status(
        db=db,
        follow_up_id=follow_up_id,
        data=data,
        current_user=current_user,
    )
