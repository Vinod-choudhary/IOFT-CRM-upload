from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_roles

from app.modules.trainers import trainer_service, identity_service

from app.modules.trainers.identity_request import TrainerIdentityRequest

from app.modules.trainers.identity_schemas import (
    TrainerIdentityRequestCreate,
    TrainerIdentityOTPVerify,
    TrainerIdentityReview,
    TrainerIdentityRequestResponse,
)


# Do not add /trainers here.
# The parent trainer router already provides that prefix.
router = APIRouter(
    tags=["Trainer Identity Verification"],
)


WRITE_ROLES = (
    "ADMIN",
    "MANAGEMENT",
    "TRAINER_COORDINATOR",
)


# ============================================================
# OWNERSHIP VALIDATION
# ============================================================

def get_owned_identity_request(
    db: Session,
    request_id: int,
    current_user,
) -> TrainerIdentityRequest:

    trainer = trainer_service.get_trainer_for_user(
        db,
        current_user,
    )

    identity_request = identity_service.get_identity_request(
        db,
        request_id,
    )

    if (
        identity_request.trainer_id != trainer.id
        or identity_request.requested_by_user_id != current_user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Identity request not found.",
        )

    return identity_request


# ============================================================
# TRAINER: CREATE IDENTITY REQUEST
# ============================================================

@router.post(
    "/me/identity-requests",
    response_model=TrainerIdentityRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_identity_request(
    data: TrainerIdentityRequestCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    trainer = trainer_service.get_trainer_for_user(
        db,
        current_user,
    )

    return identity_service.request_identity_change(
        db=db,
        trainer=trainer,
        current_user=current_user,
        full_name=data.full_name,
        email=str(data.email) if data.email else None,
        phone=data.phone,
    )


# ============================================================
# TRAINER: LIST OWN IDENTITY REQUESTS
# ============================================================

@router.get(
    "/me/identity-requests",
    response_model=list[TrainerIdentityRequestResponse],
)
def list_my_identity_requests(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    trainer = trainer_service.get_trainer_for_user(
        db,
        current_user,
    )

    requests, _ = identity_service.list_trainer_identity_requests(
        db,
        trainer.id,
        skip=skip,
        limit=limit,
    )

    return requests


# ============================================================
# TRAINER: RESEND EMAIL OTP
# ============================================================

@router.post(
    "/me/identity-requests/{request_id}/resend-otp",
    response_model=TrainerIdentityRequestResponse,
)
def resend_identity_otp(
    request_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    identity_request = get_owned_identity_request(
        db,
        request_id,
        current_user,
    )

    return identity_service.resend_identity_otp(
        db,
        identity_request,
    )


# ============================================================
# TRAINER: VERIFY EMAIL OTP
# ============================================================

@router.post(
    "/me/identity-requests/{request_id}/verify-email",
    response_model=TrainerIdentityRequestResponse,
)
def verify_identity_email(
    request_id: int,
    data: TrainerIdentityOTPVerify,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    identity_request = get_owned_identity_request(
        db,
        request_id,
        current_user,
    )

    return identity_service.verify_identity_otp(
        db,
        identity_request,
        data.otp,
    )


# ============================================================
# ADMIN: LIST IDENTITY REQUESTS
# ============================================================

@router.get(
    "/identity-requests",
    response_model=list[TrainerIdentityRequestResponse],
)
def list_all_identity_requests(
    request_status: str | None = Query(
        default=None,
        alias="status",
    ),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    requests, _ = identity_service.list_all_identity_requests(
        db,
        skip=skip,
        limit=limit,
        request_status=request_status,
    )

    return requests


# ============================================================
# ADMIN: APPROVE IDENTITY REQUEST
# ============================================================

@router.post(
    "/identity-requests/{request_id}/approve",
    response_model=TrainerIdentityRequestResponse,
)
def approve_identity_request(
    request_id: int,
    data: TrainerIdentityReview,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    return identity_service.approve_identity_request(
        db=db,
        request_id=request_id,
        admin_user=current_user,
        review_note=data.review_note,
    )


# ============================================================
# ADMIN: REJECT IDENTITY REQUEST
# ============================================================

@router.post(
    "/identity-requests/{request_id}/reject",
    response_model=TrainerIdentityRequestResponse,
)
def reject_identity_request(
    request_id: int,
    data: TrainerIdentityReview,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    return identity_service.reject_identity_request(
        db=db,
        request_id=request_id,
        admin_user=current_user,
        review_note=data.review_note,
    )