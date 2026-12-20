import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.modules.audit.service import audit_service
from app.modules.profile_photos.storage import (
    delete_stored_photo,
    photo_path,
    store_photo,
    validate_photo,
)
from app.modules.trainers.trainer import Trainer
from app.modules.users.user import User


logger = logging.getLogger(__name__)
ADMIN_ROLE = "ADMIN"
TRAINER_READ_ROLES = (
    "ADMIN",
    "MANAGEMENT",
    "EMPLOYEE",
    "TRAINER_COORDINATOR",
)
TRAINER_WRITE_ROLES = ("ADMIN", "MANAGEMENT", "TRAINER_COORDINATOR")


def _role_name(user: User) -> str:
    return user.role.name.strip().upper() if user.role and user.role.name else ""


def _get_user(db: Session, user_id: int) -> User:
    user = db.query(User).options(joinedload(User.role)).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    return user


def _get_trainer(db: Session, trainer_id: int) -> Trainer:
    trainer = (
        db.query(Trainer)
        .options(joinedload(Trainer.user).joinedload(User.role))
        .filter(Trainer.id == trainer_id)
        .first()
    )
    if trainer is None:
        raise HTTPException(status_code=404, detail="Trainer not found.")
    return trainer


def _write_audit(
    db: Session,
    *,
    actor: User,
    entity_type: str,
    entity_id: int,
    action: str,
    old_mime_type: str | None,
    new_mime_type: str | None,
) -> None:
    audit_service.create_log(
        db,
        actor_id=actor.id,
        action=action,
        module_name="Profile Photos",
        entity_type=entity_type,
        entity_id=entity_id,
        description=f"{action.replace('_', ' ').lower().capitalize()}.",
        old_values=(
            {"photo_available": True, "photo_mime_type": old_mime_type}
            if old_mime_type
            else None
        ),
        new_values=(
            {"photo_available": True, "photo_mime_type": new_mime_type}
            if new_mime_type
            else None
        ),
        commit=False,
    )


def _photo_response(record: User | Trainer) -> dict[str, str]:
    photo_url = record.photo_url
    if not photo_url:
        raise HTTPException(status_code=500, detail="Profile photo URL is unavailable.")
    return {"photo_url": photo_url}


def _replace_photo(
    db: Session,
    record: User | Trainer,
    *,
    entity_type: str,
    actor: User,
    filename: str,
    content_type: str | None,
    content: bytes,
) -> dict[str, str]:
    extension, mime_type = validate_photo(filename, content_type, content)
    new_key, _ = store_photo(content, extension)
    old_key = record.photo_storage_key
    old_mime_type = record.photo_mime_type

    record.photo_storage_key = new_key
    record.photo_mime_type = mime_type
    record.photo_updated_at = datetime.now(timezone.utc)

    try:
        _write_audit(
            db,
            actor=actor,
            entity_type=entity_type,
            entity_id=record.id,
            action=f"{entity_type.upper()}_PHOTO_UPLOADED",
            old_mime_type=old_mime_type,
            new_mime_type=mime_type,
        )
        db.commit()
        db.refresh(record)
    except SQLAlchemyError as exc:
        db.rollback()
        try:
            delete_stored_photo(new_key)
        except HTTPException:
            logger.exception("Failed upload left an unreferenced profile photo.")
        raise HTTPException(
            status_code=500,
            detail="Profile photograph metadata could not be saved.",
        ) from exc

    if old_key:
        delete_stored_photo(old_key)
    return _photo_response(record)


def _delete_photo(
    db: Session,
    record: User | Trainer,
    *,
    entity_type: str,
    actor: User,
) -> None:
    old_key = record.photo_storage_key
    old_mime_type = record.photo_mime_type
    if not old_key:
        return

    old_path = photo_path(old_key)
    tombstone = old_path.with_name(f"{old_path.name}.deleting-{uuid.uuid4().hex}")
    staged = False
    try:
        if old_path.exists():
            os.replace(old_path, tombstone)
            staged = True
    except OSError as exc:
        logger.exception("Could not stage profile photo deletion.")
        raise HTTPException(
            status_code=500,
            detail="The profile photograph could not be deleted.",
        ) from exc

    record.photo_storage_key = None
    record.photo_mime_type = None
    record.photo_updated_at = None
    try:
        _write_audit(
            db,
            actor=actor,
            entity_type=entity_type,
            entity_id=record.id,
            action=f"{entity_type.upper()}_PHOTO_DELETED",
            old_mime_type=old_mime_type,
            new_mime_type=None,
        )
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        if staged:
            try:
                os.replace(tombstone, old_path)
            except OSError:
                logger.exception("Could not restore a photo after failed deletion.")
        raise HTTPException(
            status_code=500,
            detail="Profile photograph deletion could not be recorded.",
        ) from exc

    if staged:
        try:
            tombstone.unlink()
        except OSError as exc:
            logger.exception("Photo metadata was deleted but file cleanup failed.")
            raise HTTPException(
                status_code=500,
                detail="Photo metadata was deleted, but private file cleanup failed.",
            ) from exc


def upload_own_user_photo(
    db: Session,
    actor: User,
    filename: str,
    content_type: str | None,
    content: bytes,
) -> dict[str, str]:
    return _replace_photo(
        db,
        actor,
        entity_type="USER",
        actor=actor,
        filename=filename,
        content_type=content_type,
        content=content,
    )


def upload_user_photo(
    db: Session,
    user_id: int,
    actor: User,
    filename: str,
    content_type: str | None,
    content: bytes,
) -> dict[str, str]:
    if _role_name(actor) != ADMIN_ROLE:
        raise HTTPException(status_code=403, detail="Administrator access is required.")
    user = _get_user(db, user_id)
    return _replace_photo(
        db,
        user,
        entity_type="USER",
        actor=actor,
        filename=filename,
        content_type=content_type,
        content=content,
    )


def delete_own_user_photo(db: Session, actor: User) -> None:
    _delete_photo(db, actor, entity_type="USER", actor=actor)


def delete_user_photo(db: Session, user_id: int, actor: User) -> None:
    if _role_name(actor) != ADMIN_ROLE:
        raise HTTPException(status_code=403, detail="Administrator access is required.")
    _delete_photo(db, _get_user(db, user_id), entity_type="USER", actor=actor)


def get_user_photo(
    db: Session,
    user_id: int,
    actor: User,
) -> tuple[Path, str]:
    user = _get_user(db, user_id)
    if user.id != actor.id and _role_name(actor) != ADMIN_ROLE:
        raise HTTPException(status_code=404, detail="Profile photograph not found.")
    if not user.photo_storage_key or not user.photo_mime_type:
        raise HTTPException(status_code=404, detail="Profile photograph not found.")
    path = photo_path(user.photo_storage_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Profile photograph not found.")
    return path, user.photo_mime_type


def get_trainer_photo(
    db: Session,
    trainer_id: int,
    actor: User,
) -> tuple[Path, str]:
    trainer = _get_trainer(db, trainer_id)
    role = _role_name(actor)
    if role == "TRAINER":
        if trainer.user_id != actor.id:
            raise HTTPException(status_code=404, detail="Trainer photograph not found.")
    elif role not in TRAINER_READ_ROLES:
        raise HTTPException(status_code=403, detail="You cannot access trainer photographs.")

    photo_owner: User | Trainer = trainer
    if trainer.user_id is not None:
        if trainer.user is None:
            raise HTTPException(status_code=404, detail="Trainer photograph not found.")
        photo_owner = trainer.user

    if not photo_owner.photo_storage_key or not photo_owner.photo_mime_type:
        raise HTTPException(status_code=404, detail="Trainer photograph not found.")
    path = photo_path(photo_owner.photo_storage_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Trainer photograph not found.")
    return path, photo_owner.photo_mime_type


def upload_trainer_photo(
    db: Session,
    trainer_id: int,
    actor: User,
    filename: str,
    content_type: str | None,
    content: bytes,
) -> dict[str, str]:
    if _role_name(actor) not in TRAINER_WRITE_ROLES:
        raise HTTPException(status_code=403, detail="You cannot manage trainer photographs.")
    trainer = _get_trainer(db, trainer_id)
    if trainer.user_id is not None:
        raise HTTPException(
            status_code=409,
            detail="Linked trainers use their CRM user's photograph.",
        )
    return _replace_photo(
        db,
        trainer,
        entity_type="TRAINER",
        actor=actor,
        filename=filename,
        content_type=content_type,
        content=content,
    )


def delete_trainer_photo(db: Session, trainer_id: int, actor: User) -> None:
    if _role_name(actor) not in TRAINER_WRITE_ROLES:
        raise HTTPException(status_code=403, detail="You cannot manage trainer photographs.")
    trainer = _get_trainer(db, trainer_id)
    if trainer.user_id is not None:
        raise HTTPException(
            status_code=409,
            detail="Linked trainers use their CRM user's photograph.",
        )
    _delete_photo(db, trainer, entity_type="TRAINER", actor=actor)


def delete_trainer_photo_file(storage_key: str) -> None:
    delete_stored_photo(storage_key)
