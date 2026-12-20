from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_roles

from app.modules.trainers import trainer_service
from app.modules.trainers import document_service
from app.modules.trainers.document_schemas import (
    TrainerDocumentResponse,
    TrainerDocumentType,
)

from app.modules.trainers.schemas import (
    TrainerCreate,
    TrainerUpdate,
    TrainerSelfUpdate,
    TrainerStatusUpdate,
    TrainerLifecycleUpdate,
    TrainerResponse,
    TrainerListResponse,
    TrainerFilter,
    TrainerSelfResponse,
    TrainerAssignmentHistoryResponse,
    TrainerSelfQualificationResponse,
)
from app.modules.trainers.qualification_schemas import (
    TrainerQualificationCreate,
    TrainerQualificationUpdate,
    TrainerQualificationResponse,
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
from app.modules.audit.schemas import AuditLogListResponse
from app.modules.trainers.identity_routes import router as identity_router


router = APIRouter(
    prefix="/trainers",
    tags=["Trainer Management"],
)


# ============================================================
# ROLE PERMISSIONS
# ADMIN, MANAGEMENT, and TRAINER_COORDINATOR can manage trainer records.
# EMPLOYEE can read the directory. TRAINER receives only linked self-service
# profile and assignment-history endpoints below.
# ============================================================

READ_ROLES = (
    "ADMIN",
    "MANAGEMENT",
    "EMPLOYEE",
    "TRAINER_COORDINATOR",
)
AVAILABILITY_READ_ROLES = (*READ_ROLES, "REGIONAL_MANAGER")

WRITE_ROLES = (
    "ADMIN",
    "MANAGEMENT",
    "TRAINER_COORDINATOR",
)
TRAINER_MANAGEMENT_ROLES = WRITE_ROLES
DOCUMENT_ACCESS_ROLES = (*READ_ROLES, "TRAINER")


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
        current_user=current_user,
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
        current_user=current_user,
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
        current_user=current_user,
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
        current_user=current_user,
    )


@router.get(
    "/availability/",
    response_model=TrainerAvailabilityListResponse,
)
def list_trainer_availability(
    filters: TrainerAvailabilityFilter = Depends(),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*AVAILABILITY_READ_ROLES)),
):
    return trainer_service.list_trainer_availability(
        db=db,
        filters=filters,
        current_user=current_user,
    )


@router.get(
    "/availability/{availability_id}",
    response_model=TrainerAvailabilityResponse,
)
def get_trainer_availability(
    availability_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*AVAILABILITY_READ_ROLES)),
):
    return trainer_service.get_trainer_availability(
        db=db,
        availability_id=availability_id,
        current_user=current_user,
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
        current_user=current_user,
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
        current_user=current_user,
    )


@router.get("/available-users/")
def list_available_trainer_users(
    current_trainer_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    return trainer_service.list_available_trainer_users(
        db=db,
        current_trainer_id=current_trainer_id,
    )


# ============================================================
# TRAINER PROFILE ROUTES
# ============================================================

async def _upload_document(
    trainer_id: int,
    document_type: TrainerDocumentType,
    filename: str,
    request: Request,
    db: Session,
    current_user,
    qualification_id: int | None = None,
    title: str | None = None,
    description: str | None = None,
    expires_on=None,
):
    content = bytearray()
    async for chunk in request.stream():
        content.extend(chunk)
        if len(content) > document_service.MAX_DOCUMENT_SIZE:
            raise HTTPException(
                status_code=413,
                detail="Trainer documents cannot exceed 10 MB.",
            )

    return document_service.upload_trainer_document(
        db,
        trainer_id,
        document_type,
        filename,
        bytes(content),
        current_user,
        qualification_id,
        title,
        description,
        expires_on,
    )


@router.post(
    "/me/documents",
    response_model=TrainerDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_my_trainer_document(
    request: Request,
    document_type: TrainerDocumentType = Query(...),
    filename: str = Query(..., max_length=255),
    qualification_id: int | None = Query(default=None, gt=0),
    title: str | None = Query(default=None, max_length=255),
    description: str | None = Query(default=None, max_length=5000),
    expires_on: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    trainer = trainer_service.get_trainer_for_user(db, current_user)
    return await _upload_document(
        trainer.id,
        document_type,
        filename,
        request,
        db,
        current_user,
        qualification_id,
        title,
        description,
        expires_on,
    )


@router.get(
    "/me/documents",
    response_model=list[TrainerDocumentResponse],
)
def list_my_trainer_documents(
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    trainer = trainer_service.get_trainer_for_user(db, current_user)
    return document_service.list_trainer_documents(db, trainer.id, current_user)


@router.get("/me/documents/{document_id}/download")
def download_my_trainer_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    trainer = trainer_service.get_trainer_for_user(db, current_user)
    document, path = document_service.get_trainer_document_for_download(
        db,
        trainer.id,
        document_id,
        current_user,
    )
    return FileResponse(
        path,
        media_type=document.mime_type,
        filename=document.original_filename,
        content_disposition_type="attachment",
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post(
    "/{trainer_id}/documents",
    response_model=TrainerDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_trainer_document(
    trainer_id: int,
    request: Request,
    document_type: TrainerDocumentType = Query(...),
    filename: str = Query(..., max_length=255),
    qualification_id: int | None = Query(default=None, gt=0),
    title: str | None = Query(default=None, max_length=255),
    description: str | None = Query(default=None, max_length=5000),
    expires_on: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    return await _upload_document(
        trainer_id,
        document_type,
        filename,
        request,
        db,
        current_user,
        qualification_id,
        title,
        description,
        expires_on,
    )


@router.get(
    "/{trainer_id}/documents",
    response_model=list[TrainerDocumentResponse],
)
def list_trainer_documents(
    trainer_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*DOCUMENT_ACCESS_ROLES)),
):
    return document_service.list_trainer_documents(
        db,
        trainer_id,
        current_user,
    )


@router.get("/{trainer_id}/documents/{document_id}/download")
def download_trainer_document(
    trainer_id: int,
    document_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*DOCUMENT_ACCESS_ROLES)),
):
    document, path = document_service.get_trainer_document_for_download(
        db,
        trainer_id,
        document_id,
        current_user,
    )
    return FileResponse(
        path,
        media_type=document.mime_type,
        filename=document.original_filename,
        content_disposition_type="attachment",
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.patch(
    "/{trainer_id}/documents/{document_id}/archive",
    response_model=TrainerDocumentResponse,
)
def archive_trainer_document(
    trainer_id: int,
    document_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    return document_service.set_trainer_document_archived(
        db, trainer_id, document_id, current_user, True
    )


@router.patch(
    "/{trainer_id}/documents/{document_id}/restore",
    response_model=TrainerDocumentResponse,
)
def restore_trainer_document(
    trainer_id: int,
    document_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    return document_service.set_trainer_document_archived(
        db, trainer_id, document_id, current_user, False
    )


@router.delete(
    "/{trainer_id}/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_trainer_document(
    trainer_id: int,
    document_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*DOCUMENT_ACCESS_ROLES)),
):
    document_service.delete_trainer_document(
        db,
        trainer_id,
        document_id,
        current_user,
    )


@router.get("/me", response_model=TrainerSelfResponse)
def get_my_trainer_profile(
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    return trainer_service.get_trainer_for_user(db, current_user)


@router.put("/me", response_model=TrainerSelfResponse)
def update_my_trainer_profile(
    data: TrainerSelfUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    return trainer_service.update_trainer_for_user(
        db,
        data,
        current_user,
    )


@router.get(
    "/me/assignments",
    response_model=TrainerAssignmentHistoryResponse,
)
def get_my_trainer_assignment_history(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    return trainer_service.list_trainer_assignment_history(
        db,
        current_user,
        skip=skip,
        limit=limit,
    )


@router.get("/me/activity", response_model=AuditLogListResponse)
def get_my_trainer_activity(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    return trainer_service.list_trainer_activity_for_user(
        db,
        current_user,
        skip=skip,
        limit=limit,
    )


@router.get("/me/skills/", response_model=TrainerSkillListResponse)
def list_my_trainer_skills(
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    trainer = trainer_service.get_trainer_for_user(db, current_user)
    return trainer_service.list_trainer_skills(
        db,
        TrainerSkillFilter(trainer_id=trainer.id),
    )


@router.post("/me/skills/", response_model=TrainerSkillResponse, status_code=status.HTTP_201_CREATED)
def create_my_trainer_skill(
    data: TrainerSkillCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    return trainer_service.create_trainer_skill_for_user(
        db,
        data,
        current_user,
    )


@router.put("/me/skills/{skill_id}", response_model=TrainerSkillResponse)
def update_my_trainer_skill(
    skill_id: int,
    data: TrainerSkillUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    return trainer_service.update_trainer_skill_for_user(
        db,
        skill_id,
        data,
        current_user,
    )


@router.delete("/me/skills/{skill_id}")
def delete_my_trainer_skill(
    skill_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    return trainer_service.delete_trainer_skill_for_user(
        db,
        skill_id,
        current_user,
    )


@router.get(
    "/me/availability/",
    response_model=TrainerAvailabilityListResponse,
)
def list_my_trainer_availability(
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    trainer = trainer_service.get_trainer_for_user(db, current_user)
    return trainer_service.list_trainer_availability(
        db,
        TrainerAvailabilityFilter(trainer_id=trainer.id),
    )


@router.post(
    "/me/availability/",
    response_model=TrainerAvailabilityResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_my_trainer_availability(
    data: TrainerAvailabilityCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    return trainer_service.create_trainer_availability_for_user(
        db,
        data,
        current_user,
    )


@router.put(
    "/me/availability/{availability_id}",
    response_model=TrainerAvailabilityResponse,
)
def update_my_trainer_availability(
    availability_id: int,
    data: TrainerAvailabilityUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    return trainer_service.update_trainer_availability_for_user(
        db,
        availability_id,
        data,
        current_user,
    )


@router.delete("/me/availability/{availability_id}")
def delete_my_trainer_availability(
    availability_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    return trainer_service.delete_trainer_availability_for_user(
        db,
        availability_id,
        current_user,
    )


@router.get(
    "/me/qualifications",
    response_model=list[TrainerSelfQualificationResponse],
)
def list_my_trainer_qualifications(
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    trainer = trainer_service.get_trainer_for_user(db, current_user)
    return trainer_service.list_trainer_qualifications(db, trainer.id)


@router.post(
    "/me/qualifications",
    response_model=TrainerQualificationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_my_trainer_qualification(
    data: TrainerQualificationCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    return trainer_service.create_trainer_qualification_for_user(
        db,
        data,
        current_user,
    )


@router.put(
    "/me/qualifications/{qualification_id}",
    response_model=TrainerQualificationResponse,
)
def update_my_trainer_qualification(
    qualification_id: int,
    data: TrainerQualificationUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    return trainer_service.update_trainer_qualification_for_user(
        db,
        qualification_id,
        data,
        current_user,
    )


@router.delete("/me/qualifications/{qualification_id}")
def delete_my_trainer_qualification(
    qualification_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("TRAINER")),
):
    return trainer_service.delete_trainer_qualification_for_user(
        db,
        qualification_id,
        current_user,
    )


@router.put(
    "/qualifications/{qualification_id}",
    response_model=TrainerQualificationResponse,
)
def update_trainer_qualification(
    qualification_id: int,
    data: TrainerQualificationUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    return trainer_service.update_trainer_qualification(
        db,
        qualification_id,
        data,
        current_user,
    )


@router.delete("/qualifications/{qualification_id}")
def delete_trainer_qualification(
    qualification_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*WRITE_ROLES)),
):
    return trainer_service.delete_trainer_qualification(
        db,
        qualification_id,
        current_user,
    )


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
        data=data, current_user=current_user,
    )


@router.get(
    "/",
    response_model=TrainerListResponse,
)
def list_trainers(
    filters: TrainerFilter = Depends(),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*READ_ROLES)),
):
    result = trainer_service.list_trainers(
        db=db,
        filters=filters,
        skip=skip,
        limit=limit,
    )
    return {
        **result,
        "trainers": [
            trainer_service.serialize_trainer(
                trainer,
                include_restricted=trainer_service._can_view_internal_trainer_metadata(
                    current_user
                ),
            )
            for trainer in result["trainers"]
        ],
    }


# ============================================================
# TRAINER IDENTITY ROUTES
# Static identity paths must be registered before /{trainer_id}.
# ============================================================

router.include_router(identity_router)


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
        current_user=current_user,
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
        data=data, current_user=current_user,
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
        data=data, current_user=current_user,
    )


@router.patch("/{trainer_id}/lifecycle", response_model=TrainerResponse)
def update_trainer_lifecycle(trainer_id: int, data: TrainerLifecycleUpdate, db: Session = Depends(get_db), current_user=Depends(require_roles("ADMIN", "MANAGEMENT", "TRAINER_COORDINATOR"))):
    return trainer_service.update_trainer_lifecycle(db, trainer_id, data.lifecycle_status, data.archive_reason, current_user)


@router.post("/qualifications/", response_model=TrainerQualificationResponse, status_code=status.HTTP_201_CREATED)
def create_trainer_qualification(data: TrainerQualificationCreate, db: Session = Depends(get_db), current_user=Depends(require_roles(*WRITE_ROLES))):
    return trainer_service.create_trainer_qualification(db, data, current_user)


@router.get(
    "/{trainer_id}/qualifications",
    response_model=list[TrainerQualificationResponse],
)
def list_trainer_qualifications(
    trainer_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*READ_ROLES)),
):
    return trainer_service.list_trainer_qualifications(db, trainer_id)


@router.get(
    "/{trainer_id}/activity",
    response_model=AuditLogListResponse,
)
def get_trainer_activity(
    trainer_id: int,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*READ_ROLES)),
):
    return trainer_service.list_trainer_activity(
        db,
        trainer_id,
        skip=skip,
        limit=limit,
    )
