"""Preview and transactional CSV/XLSX import for trainer profiles."""
from __future__ import annotations

import logging
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.core.tabular_import import read_tabular_rows
from app.database.session import get_db
from app.modules.audit.service import audit_service
from app.modules.trainers.schemas import TrainerCreate
from app.modules.trainers.trainer import Trainer

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/trainers/import", tags=["Trainer Import"])

IMPORT_ROLES = ("ADMIN", "MANAGEMENT", "TRAINER_COORDINATOR")
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_ROWS = 1000

# Imports create profile records only. Login credentials and account linking
# must be handled through the dedicated, permission-controlled user workflow.
ALLOWED_FIELDS = {
    "full_name", "email", "phone", "alternate_phone", "city", "state",
    "country", "address", "organisation", "designation", "specialisation",
    "trainer_type", "qualification", "experience_years", "bio", "internal_notes",
}


def _load_rows(raw: bytes, filename: str) -> list[dict[str, Any]]:
    _, source_rows = read_tabular_rows(
        raw, filename, max_bytes=MAX_FILE_BYTES, max_rows=MAX_ROWS
    )
    return [{"row_number": number, **values} for number, values in source_rows]


def _normalise_payload(row: dict[str, Any]) -> dict[str, Any]:
    payload = {key: value for key, value in row.items() if key != "row_number" and value not in (None, "")}
    if "experience_years" in payload:
        payload["experience_years"] = int(payload["experience_years"])
    if "email" in payload:
        payload["email"] = str(payload["email"]).strip().lower()
    # Never permit a spreadsheet to create/link login accounts or set IDs.
    return payload


def _validate(db: Session, rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    valid: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    seen_emails: set[str] = set()
    seen_phone_names: set[tuple[str, str]] = set()

    for row in rows:
        row_number = row["row_number"]
        try:
            payload = _normalise_payload(row)
            unsupported = sorted(set(payload) - ALLOWED_FIELDS)
            if unsupported:
                raise ValueError(f"Unsupported columns: {', '.join(unsupported)}")
            data = TrainerCreate.model_validate(payload)
            email = str(data.email).strip().lower() if data.email else None
            phone = data.phone.strip() if data.phone else None
            name = " ".join(data.full_name.split())
            city = (data.city or "").strip()

            if email:
                if email in seen_emails:
                    raise ValueError("Duplicate trainer email in this file.")
                seen_emails.add(email)
                existing = db.query(Trainer.id).filter(Trainer.email.ilike(email)).first()
                if existing:
                    raise ValueError(f"Trainer email already exists (trainer ID {existing[0]}).")
            elif phone:
                key = (phone.casefold(), name.casefold())
                if key in seen_phone_names:
                    raise ValueError("Duplicate trainer name and phone in this file.")
                seen_phone_names.add(key)
                existing = db.query(Trainer.id).filter(
                    Trainer.phone == phone,
                    Trainer.full_name.ilike(name),
                ).first()
                if existing:
                    raise ValueError(f"Possible existing trainer match (trainer ID {existing[0]}).")

            clean = data.model_dump(exclude={"user_id", "create_linked_user", "linked_user_password"}, exclude_none=True)
            valid.append({
                "row_number": row_number,
                "data": clean,
                "preview": {
                    "full_name": name,
                    "email": email,
                    "phone": phone,
                    "city": city or None,
                    "trainer_type": data.trainer_type,
                    "experience_years": data.experience_years,
                },
            })
        except (ValidationError, ValueError, TypeError) as exc:
            detail = exc.errors() if isinstance(exc, ValidationError) else str(exc)
            errors.append({"row_number": row_number, "error": detail})
    return valid, errors


async def _read_upload(file: UploadFile) -> tuple[bytes, str]:
    filename = file.filename or ""
    if not filename.lower().endswith((".csv", ".xlsx")):
        raise HTTPException(status_code=400, detail="Upload a .csv or .xlsx file.")
    raw = await file.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="Files must not exceed 5 MB.")
    return raw, filename


@router.post("/preview")
async def preview_trainer_import(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*IMPORT_ROLES)),
):
    raw, filename = await _read_upload(file)
    rows = _load_rows(raw, filename)
    valid, errors = _validate(db, rows)
    return {
        "import_type": "trainers",
        "total_rows": len(rows),
        "valid_rows": len(valid),
        "invalid_rows": len(errors),
        "can_confirm": bool(valid) and not errors,
        "preview": [item["preview"] for item in valid],
        "errors": errors,
        "message": "Preview only. No trainer records have been created or modified.",
    }


@router.post("/confirm", status_code=status.HTTP_201_CREATED)
async def confirm_trainer_import(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*IMPORT_ROLES)),
):
    raw, filename = await _read_upload(file)
    rows = _load_rows(raw, filename)
    valid, errors = _validate(db, rows)
    if errors or len(valid) != len(rows):
        raise HTTPException(status_code=422, detail={
            "message": "Import rejected. Correct all preview errors and upload the corrected file.",
            "errors": errors,
        })

    created_ids: list[int] = []
    ip_address = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    try:
        for item in valid:
            trainer = Trainer(
                **item["data"],
                trainer_code=f"TRN-{uuid4().hex[:24].upper()}",
                created_by_id=current_user.id,
            )
            db.add(trainer)
            db.flush()
            audit_service.create_log(
                db,
                action="IMPORT",
                module_name="Trainer Management",
                entity_type="Trainer",
                entity_id=trainer.id,
                actor_id=current_user.id,
                description=f"Imported trainer '{trainer.full_name}' from uploaded spreadsheet.",
                new_values={
                    "full_name": trainer.full_name,
                    "email": trainer.email,
                    "phone": trainer.phone,
                    "trainer_type": trainer.trainer_type,
                },
                ip_address=ip_address,
                user_agent=user_agent,
                commit=False,
            )
            created_ids.append(int(trainer.id))
        db.commit()
        return {
            "import_type": "trainers",
            "created_count": len(created_ids),
            "created_ids": created_ids,
            "message": "Trainer import completed successfully.",
        }
    except (IntegrityError, SQLAlchemyError):
        db.rollback()
        logger.exception("Trainer spreadsheet import transaction failed.")
        raise HTTPException(status_code=409, detail="Import was rolled back because one or more records conflicted with existing data.")
    except Exception:
        db.rollback()
        logger.exception("Unexpected trainer spreadsheet import failure.")
        raise HTTPException(status_code=500, detail="Import failed and all changes were rolled back.")
