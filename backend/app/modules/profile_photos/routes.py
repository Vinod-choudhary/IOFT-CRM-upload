from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_db, require_roles
from app.modules.profile_photos import service
from app.modules.profile_photos.schemas import (
    ProfilePhotoConfigResponse,
    ProfilePhotoResponse,
)
from app.modules.profile_photos.storage import (
    accepted_photo_mime_types,
    max_photo_size_bytes,
)
from app.modules.trainers.trainer_service import get_trainer_for_user
from app.modules.users.user import User


router = APIRouter(prefix="/profile-photos", tags=["Profile Photos"])
PRIVATE_PHOTO_HEADERS = {
    "Cache-Control": "private, no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'; sandbox",
}


async def _read_photo(request: Request) -> bytes:
    content = bytearray()
    maximum_size = max_photo_size_bytes()
    async for chunk in request.stream():
        content.extend(chunk)
        if len(content) > maximum_size:
            raise HTTPException(
                status_code=413,
                detail="The uploaded photograph exceeds the configured size limit.",
            )
    return bytes(content)


def _photo_file(path, mime_type: str) -> FileResponse:
    return FileResponse(
        path,
        media_type=mime_type,
        headers=PRIVATE_PHOTO_HEADERS,
    )


@router.get("/config", response_model=ProfilePhotoConfigResponse)
def get_profile_photo_config(
    current_user: User = Depends(get_current_user),
):
    return ProfilePhotoConfigResponse(
        max_size_bytes=max_photo_size_bytes(),
        accepted_mime_types=accepted_photo_mime_types(),
    )


@router.get("/me")
def get_own_user_photo(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    path, mime_type = service.get_user_photo(db, current_user.id, current_user)
    return _photo_file(path, mime_type)


@router.post("/me", response_model=ProfilePhotoResponse, status_code=201)
async def upload_own_user_photo(
    request: Request,
    filename: str = Query(..., min_length=1, max_length=255),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.upload_own_user_photo(
        db,
        current_user,
        filename,
        request.headers.get("content-type"),
        await _read_photo(request),
    )


@router.delete("/me", status_code=204)
def delete_own_user_photo(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service.delete_own_user_photo(db, current_user)
    return Response(status_code=204)


@router.get("/users/{user_id}")
def get_user_photo(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    path, mime_type = service.get_user_photo(db, user_id, current_user)
    return _photo_file(path, mime_type)


@router.post(
    "/users/{user_id}",
    response_model=ProfilePhotoResponse,
    status_code=201,
)
async def upload_user_photo(
    user_id: int,
    request: Request,
    filename: str = Query(..., min_length=1, max_length=255),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN")),
):
    return service.upload_user_photo(
        db,
        user_id,
        current_user,
        filename,
        request.headers.get("content-type"),
        await _read_photo(request),
    )


@router.delete("/users/{user_id}", status_code=204)
def delete_user_photo(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN")),
):
    service.delete_user_photo(db, user_id, current_user)
    return Response(status_code=204)


@router.get(
    "/trainers/{trainer_id}",
)
def get_trainer_photo(
    trainer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*service.TRAINER_READ_ROLES, "TRAINER")
    ),
):
    path, mime_type = service.get_trainer_photo(db, trainer_id, current_user)
    return _photo_file(path, mime_type)


@router.post(
    "/trainers/{trainer_id}",
    response_model=ProfilePhotoResponse,
    status_code=201,
)
async def upload_trainer_photo(
    trainer_id: int,
    request: Request,
    filename: str = Query(..., min_length=1, max_length=255),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*service.TRAINER_WRITE_ROLES)),
):
    return service.upload_trainer_photo(
        db,
        trainer_id,
        current_user,
        filename,
        request.headers.get("content-type"),
        await _read_photo(request),
    )


@router.delete("/trainers/{trainer_id}", status_code=204)
def delete_trainer_photo(
    trainer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*service.TRAINER_WRITE_ROLES)),
):
    service.delete_trainer_photo(db, trainer_id, current_user)
    return Response(status_code=204)


@router.get("/me/trainer")
def get_own_trainer_photo(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("TRAINER")),
):
    trainer = get_trainer_for_user(db, current_user)
    path, mime_type = service.get_trainer_photo(db, trainer.id, current_user)
    return _photo_file(path, mime_type)
