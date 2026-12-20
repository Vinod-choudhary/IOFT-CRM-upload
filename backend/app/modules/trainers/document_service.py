import logging
import os
import re
import uuid
import zipfile
from io import BytesIO
from pathlib import Path, PurePosixPath
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.audit.service import audit_service
from app.modules.trainers.trainer import Trainer
from app.modules.trainers.trainer_document import TrainerDocument
from app.modules.trainers.trainer_qualification import TrainerQualification
from app.modules.users.user import User


logger = logging.getLogger(__name__)

MAX_DOCUMENT_SIZE = 10 * 1024 * 1024
MANAGER_ROLES = {"ADMIN", "MANAGEMENT", "TRAINER_COORDINATOR"}
TRAINER_ROLE = "TRAINER"
DOCUMENT_MIME_TYPES = {
    ".doc": "application/msword",
    ".docx": (
        "application/vnd.openxmlformats-officedocument."
        "wordprocessingml.document"
    ),
    ".jpeg": "image/jpeg",
    ".jpg": "image/jpeg",
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".rtf": "application/rtf",
}


def _role_name(user: User) -> str:
    return (
        user.role.name.strip().upper()
        if user.role and user.role.name
        else ""
    )


def _get_trainer_for_document_access(
    db: Session,
    trainer_id: int,
    current_user: User,
) -> Trainer:
    trainer = (
        db.query(Trainer)
        .filter(Trainer.id == trainer_id)
        .first()
    )
    if trainer is None:
        raise HTTPException(status_code=404, detail="Trainer not found.")

    role = _role_name(current_user)
    if role in MANAGER_ROLES:
        return trainer
    if role == TRAINER_ROLE and trainer.user_id == current_user.id:
        return trainer

    # Do not reveal whether another trainer or their documents exist.
    raise HTTPException(status_code=404, detail="Trainer not found.")


def _get_document_for_access(
    db: Session,
    trainer_id: int,
    document_id: int,
    current_user: User,
) -> TrainerDocument:
    _get_trainer_for_document_access(db, trainer_id, current_user)
    document = (
        db.query(TrainerDocument)
        .filter(
            TrainerDocument.id == document_id,
            TrainerDocument.trainer_id == trainer_id,
        )
        .first()
    )
    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Trainer document not found.",
        )
    return document


def _storage_root() -> Path:
    configured_root = Path(settings.TRAINER_DOCUMENT_STORAGE_DIR).expanduser()
    if not configured_root.is_absolute():
        configured_root = Path(__file__).resolve().parents[4] / configured_root
    return configured_root.resolve()


def _document_path(storage_key: str, trainer_id: int) -> Path:
    relative_path = PurePosixPath(storage_key)
    if (
        relative_path.is_absolute()
        or len(relative_path.parts) != 2
        or relative_path.parts[0] != str(trainer_id)
        or any(part in {"", ".", ".."} for part in relative_path.parts)
        or not re.fullmatch(
            r"[0-9a-f]{32}\.(doc|docx|jpeg|jpg|pdf|png|rtf)",
            relative_path.parts[1],
        )
    ):
        raise HTTPException(
            status_code=500,
            detail="Trainer document storage reference is invalid.",
        )

    root = _storage_root()
    resolved_path = (root / Path(*relative_path.parts)).resolve()
    try:
        resolved_path.relative_to(root)
    except ValueError as exc:
        raise HTTPException(
            status_code=500,
            detail="Trainer document storage reference is invalid.",
        ) from exc
    return resolved_path


def _safe_original_filename(filename: str | None) -> str:
    if not filename:
        raise HTTPException(status_code=422, detail="A document filename is required.")

    safe_name = filename.replace("\\", "/").split("/")[-1]
    safe_name = "".join(
        character
        for character in safe_name
        if character.isprintable() and character not in "\r\n"
    ).strip()
    if (
        not safe_name
        or safe_name in {".", ".."}
        or len(safe_name) > 255
        or Path(safe_name).suffix.lower() not in DOCUMENT_MIME_TYPES
    ):
        raise HTTPException(
            status_code=422,
            detail="Use a supported document filename of up to 255 characters.",
        )
    return safe_name


def _validate_document_content(
    filename: str,
    content: bytes,
) -> tuple[str, str]:
    if not content:
        raise HTTPException(status_code=422, detail="The uploaded document is empty.")
    if len(content) > MAX_DOCUMENT_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Trainer documents cannot exceed 10 MB.",
        )

    extension = Path(filename).suffix.lower()
    valid_content = False
    if extension == ".pdf":
        valid_content = content.startswith(b"%PDF-")
    elif extension == ".doc":
        valid_content = content.startswith(bytes.fromhex("D0CF11E0A1B11AE1"))
    elif extension == ".docx":
        try:
            with zipfile.ZipFile(BytesIO(content)) as archive:
                names = set(archive.namelist())
                valid_content = (
                    "[Content_Types].xml" in names
                    and "word/document.xml" in names
                )
        except (OSError, zipfile.BadZipFile):
            valid_content = False
    elif extension == ".rtf":
        valid_content = content.lstrip().startswith(b"{\\rtf")
    elif extension == ".png":
        valid_content = content.startswith(
            bytes.fromhex("89504E470D0A1A0A")
        )
    elif extension in {".jpg", ".jpeg"}:
        valid_content = content.startswith(bytes.fromhex("FFD8FF"))

    if not valid_content:
        raise HTTPException(
            status_code=422,
            detail="The document content does not match its supported file format.",
        )
    return extension[1:].upper(), DOCUMENT_MIME_TYPES[extension]


def _audit_document(
    db: Session,
    current_user: User,
    action: str,
    document: TrainerDocument,
) -> None:
    audit_service.create_log(
        db,
        actor_id=current_user.id,
        action=action,
        module_name="Trainer Management",
        entity_type="Trainer",
        entity_id=document.trainer_id,
        description=(
            f"{action.replace('_', ' ').lower().capitalize()}: "
            f"{document.original_filename}."
        ),
        new_values={
            "document_id": document.id,
            "document_type": document.document_type,
            "original_filename": document.original_filename,
            "file_size": document.file_size,
            "title": document.title,
            "document_status": document.document_status,
            "expires_on": document.expires_on.isoformat() if document.expires_on else None,
        }
        if action != "TRAINER_DOCUMENT_DELETED"
        else None,
        old_values={
            "document_id": document.id,
            "document_type": document.document_type,
            "original_filename": document.original_filename,
            "file_size": document.file_size,
            "title": document.title,
            "document_status": document.document_status,
            "expires_on": document.expires_on.isoformat() if document.expires_on else None,
        }
        if action == "TRAINER_DOCUMENT_DELETED"
        else None,
        commit=False,
    )


def list_trainer_documents(
    db: Session,
    trainer_id: int,
    current_user: User,
) -> list[TrainerDocument]:
    _get_trainer_for_document_access(db, trainer_id, current_user)
    return (
        db.query(TrainerDocument)
        .filter(TrainerDocument.trainer_id == trainer_id)
        .order_by(TrainerDocument.uploaded_at.desc(), TrainerDocument.id.desc())
        .all()
    )


def upload_trainer_document(
    db: Session,
    trainer_id: int,
    document_type: str,
    original_filename: str | None,
    content: bytes,
    current_user: User,
    qualification_id: int | None = None,
    title: str | None = None,
    description: str | None = None,
    expires_on=None,
) -> TrainerDocument:
    _get_trainer_for_document_access(db, trainer_id, current_user)
    if document_type not in {
        "RESUME",
        "QUALIFICATION_CERTIFICATE",
        "PROFESSIONAL_CERTIFICATION",
        "OTHER",
    }:
        raise HTTPException(
            status_code=422,
            detail="Unsupported trainer document category.",
        )

    qualification = None
    if qualification_id is not None:
        qualification = db.query(TrainerQualification).filter(
            TrainerQualification.id == qualification_id,
            TrainerQualification.trainer_id == trainer_id,
        ).first()
        if qualification is None:
            raise HTTPException(
                status_code=404,
                detail="Trainer qualification or certification not found.",
            )
        if qualification.supporting_document_id is not None:
            raise HTTPException(
                status_code=409,
                detail="This qualification or certification already has a supporting document.",
            )

    filename = _safe_original_filename(original_filename)
    safe_title = (title or Path(filename).stem).strip()
    if not safe_title or len(safe_title) > 255:
        raise HTTPException(status_code=422, detail="Document title must contain 1 to 255 characters.")
    clean_description = (description or "").strip() or None
    if clean_description is not None and len(clean_description) > 5000:
        raise HTTPException(status_code=422, detail="Document description cannot exceed 5000 characters.")
    file_format, mime_type = _validate_document_content(filename, content)
    extension = Path(filename).suffix.lower()
    storage_key = f"{trainer_id}/{uuid.uuid4().hex}{extension}"
    path = _document_path(storage_key, trainer_id)

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            path.parent.chmod(0o700)
        with path.open("xb") as stored_file:
            stored_file.write(content)
        if os.name != "nt":
            path.chmod(0o600)
    except OSError as exc:
        logger.exception("Could not store trainer document for trainer %s", trainer_id)
        raise HTTPException(
            status_code=500,
            detail="The trainer document could not be stored.",
        ) from exc

    document = TrainerDocument(
        trainer_id=trainer_id,
        document_type=document_type,
        original_filename=filename,
        storage_key=storage_key,
        file_size=len(content),
        mime_type=mime_type,
        uploaded_by_id=current_user.id,
        title=safe_title,
        description=clean_description,
        document_status="ACTIVE",
        expires_on=expires_on,
    )
    try:
        db.add(document)
        db.flush()
        if qualification is not None:
            qualification.supporting_document_id = document.id
        _audit_document(
            db,
            current_user,
            "TRAINER_DOCUMENT_UPLOADED",
            document,
        )
        db.commit()
        db.refresh(document)
    except IntegrityError as exc:
        db.rollback()
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.exception(
                "Could not remove unreferenced trainer document %s",
                storage_key,
            )
        raise HTTPException(
            status_code=409,
            detail="The trainer document conflicts with an existing record.",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.exception(
                "Could not remove unreferenced trainer document %s",
                storage_key,
            )
        raise HTTPException(
            status_code=500,
            detail="Trainer document metadata could not be saved.",
        ) from exc

    return document


def get_trainer_document_for_download(
    db: Session,
    trainer_id: int,
    document_id: int,
    current_user: User,
) -> tuple[TrainerDocument, Path]:
    document = _get_document_for_access(
        db,
        trainer_id,
        document_id,
        current_user,
    )
    path = _document_path(document.storage_key, trainer_id)
    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Trainer document file is unavailable.",
        )

    _audit_document(
        db,
        current_user,
        "TRAINER_DOCUMENT_DOWNLOADED",
        document,
    )
    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Trainer document access could not be recorded.",
        ) from exc
    return document, path


def delete_trainer_document(
    db: Session,
    trainer_id: int,
    document_id: int,
    current_user: User,
) -> None:
    role = _role_name(current_user)
    if role not in MANAGER_ROLES and role != TRAINER_ROLE:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to delete trainer documents.",
        )

    # Managers may delete documents for any trainer. A trainer must first
    # pass the profile-ownership check and may delete only documents they
    # personally uploaded. This prevents trainers from deleting documents
    # uploaded or administratively controlled by management.
    document = _get_document_for_access(
        db,
        trainer_id,
        document_id,
        current_user,
    )

    if role == TRAINER_ROLE and document.uploaded_by_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You can only delete documents that you uploaded yourself.",
        )
    path = _document_path(document.storage_key, trainer_id)
    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Trainer document file is unavailable.",
        )

    tombstone = path.with_name(f"{path.name}.deleting-{uuid.uuid4().hex}")
    try:
        os.replace(path, tombstone)
    except OSError as exc:
        logger.exception("Could not stage trainer document deletion %s", document_id)
        raise HTTPException(
            status_code=500,
            detail="The trainer document could not be deleted.",
        ) from exc

    try:
        qualification = db.query(TrainerQualification).filter(
            TrainerQualification.supporting_document_id == document.id
        ).first()
        if qualification is not None:
            qualification.supporting_document_id = None
        _audit_document(
            db,
            current_user,
            "TRAINER_DOCUMENT_DELETED",
            document,
        )
        db.delete(document)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        try:
            os.replace(tombstone, path)
        except OSError:
            logger.exception(
                "Could not restore trainer document after a failed delete: %s",
                document_id,
            )
        raise HTTPException(
            status_code=409,
            detail="The trainer document could not be deleted.",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        try:
            os.replace(tombstone, path)
        except OSError:
            logger.exception(
                "Could not restore trainer document after a failed delete: %s",
                document_id,
            )
        raise HTTPException(
            status_code=500,
            detail="Trainer document deletion could not be recorded.",
        ) from exc

    try:
        tombstone.unlink()
    except OSError as exc:
        logger.exception(
            "Trainer document metadata was removed but file cleanup failed: %s",
            document_id,
        )
        raise HTTPException(
            status_code=500,
            detail="Document metadata was deleted, but private file cleanup failed.",
        ) from exc


def set_trainer_document_archived(
    db: Session, trainer_id: int, document_id: int, current_user: User, archived: bool
) -> TrainerDocument:
    if _role_name(current_user) not in MANAGER_ROLES:
        raise HTTPException(status_code=403, detail="Only authorized managers can change document archive status.")
    document = _get_document_for_access(db, trainer_id, document_id, current_user)
    if archived:
        document.document_status = "ARCHIVED"
        document.archived_at = datetime.now(timezone.utc)
        action = "TRAINER_DOCUMENT_ARCHIVED"
    else:
        document.document_status = "ACTIVE"
        document.archived_at = None
        action = "TRAINER_DOCUMENT_RESTORED"
    _audit_document(db, current_user, action, document)
    try:
        db.commit()
        db.refresh(document)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Document archive status could not be saved.") from exc
    return document
