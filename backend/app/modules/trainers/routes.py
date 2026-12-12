from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_roles

from app.modules.trainers import trainer_service

from app.modules.trainers.schemas import (
    TrainerCreate,
    TrainerUpdate,
    TrainerStatusUpdate,
    TrainerResponse,
    TrainerListResponse,
    TrainerFilter,
)

from app.modules.trainers.skill_schemas import (
    TrainerSkillCreate,
    TrainerSkillUpdate,
    TrainerSkillResponse,
    TrainerSkillListResponse,
    TrainerSkillFilter,
)

from app.modules.trainers.availability_schemas import (
    TrainerAvailabilityCreate,
    TrainerAvailabilityUpdate,
    TrainerAvailabilityResponse,
    TrainerAvailabilityListResponse,
    TrainerAvailabilityFilter,
)


router = APIRouter(
    prefix="/trainers",
    tags=["Trainer Management"],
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
    "TRAINER_COORDINATOR",
)


# ============================================================
# TRAINER SKILL ROUTES
# Keep static paths before /{trainer_id}
# ============================================================

@router.post(
    "/skills/",
    response_model=TrainerSkillResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_trainer_skill(
    data: TrainerSkillCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    return trainer_service.create_trainer_skill(
        db=db,
        data=data,
    )


@router.get(
    "/skills/",
    response_model=TrainerSkillListResponse,
)
def list_trainer_skills(
    filters: TrainerSkillFilter = Depends(),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*READ_ROLES)),
):
    return trainer_service.list_trainer_skills(
        db=db,
        filters=filters,
    )


@router.get(
    "/skills/{skill_id}",
    response_model=TrainerSkillResponse,
)
def get_trainer_skill(
    skill_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*READ_ROLES)),
):
    return trainer_service.get_trainer_skill(
        db=db,
        skill_id=skill_id,
    )


@router.put(
    "/skills/{skill_id}",
    response_model=TrainerSkillResponse,
)
def update_trainer_skill(
    skill_id: int,
    data: TrainerSkillUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    return trainer_service.update_trainer_skill(
        db=db,
        skill_id=skill_id,
        data=data,
    )


@router.delete(
    "/skills/{skill_id}",
    status_code=status.HTTP_200_OK,
)
def delete_trainer_skill(
    skill_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    return trainer_service.delete_trainer_skill(
        db=db,
        skill_id=skill_id,
    )


# ============================================================
# TRAINER AVAILABILITY ROUTES
# ============================================================

@router.post(
    "/availability/",
    response_model=TrainerAvailabilityResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_trainer_availability(
    data: TrainerAvailabilityCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    return trainer_service.create_trainer_availability(
        db=db,
        data=data,
    )


@router.get(
    "/availability/",
    response_model=TrainerAvailabilityListResponse,
)
def list_trainer_availability(
    filters: TrainerAvailabilityFilter = Depends(),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*READ_ROLES)),
):
    return trainer_service.list_trainer_availability(
        db=db,
        filters=filters,
    )


@router.get(
    "/availability/{availability_id}",
    response_model=TrainerAvailabilityResponse,
)
def get_trainer_availability(
    availability_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*READ_ROLES)),
):
    return trainer_service.get_trainer_availability(
        db=db,
        availability_id=availability_id,
    )


@router.put(
    "/availability/{availability_id}",
    response_model=TrainerAvailabilityResponse,
)
def update_trainer_availability(
    availability_id: int,
    data: TrainerAvailabilityUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    return trainer_service.update_trainer_availability(
        db=db,
        availability_id=availability_id,
        data=data,
    )


@router.delete(
    "/availability/{availability_id}",
    status_code=status.HTTP_200_OK,
)
def delete_trainer_availability(
    availability_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    return trainer_service.delete_trainer_availability(
        db=db,
        availability_id=availability_id,
    )


@router.get("/available-users/")
def list_available_trainer_users(
    current_trainer_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*READ_ROLES)),
):
    return trainer_service.list_available_trainer_users(
        db=db,
        current_trainer_id=current_trainer_id,
    )


# ============================================================
# TRAINER PROFILE ROUTES
# ============================================================

@router.post(
    "/",
    response_model=TrainerResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_trainer(
    data: TrainerCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    return trainer_service.create_trainer(
        db=db,
        data=data,
    )


@router.get(
    "/",
    response_model=TrainerListResponse,
)
def list_trainers(
    filters: TrainerFilter = Depends(),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*READ_ROLES)),
):
    return trainer_service.list_trainers(
        db=db,
        filters=filters,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{trainer_id}",
    response_model=TrainerResponse,
)
def get_trainer(
    trainer_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*READ_ROLES)),
):
    return trainer_service.get_trainer(
        db=db,
        trainer_id=trainer_id,
    )


@router.put(
    "/{trainer_id}",
    response_model=TrainerResponse,
)
def update_trainer(
    trainer_id: int,
    data: TrainerUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    return trainer_service.update_trainer(
        db=db,
        trainer_id=trainer_id,
        data=data,
    )


@router.patch(
    "/{trainer_id}/status",
    response_model=TrainerResponse,
)
def update_trainer_status(
    trainer_id: int,
    data: TrainerStatusUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    return trainer_service.update_trainer_status(
        db=db,
        trainer_id=trainer_id,
        data=data,
    )