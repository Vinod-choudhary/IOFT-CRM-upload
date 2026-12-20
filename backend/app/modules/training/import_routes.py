"""Permission-aware CSV/XLSX batch import with preview and atomic confirmation."""
from __future__ import annotations

from datetime import date
from io import BytesIO

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_roles
from app.modules.audit.service import audit_service
from app.modules.training.batch import Batch
from app.modules.training.batch_schemas import BatchCreate
from app.modules.training import service as training_service
from app.modules.users.user import User
from app.core.tabular_import import read_tabular_rows

router = APIRouter(prefix="/training/import", tags=["Training Management - Import"])
WRITE_ROLES = ("ADMIN", "MANAGEMENT", "TRAINER_COORDINATOR")
MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 1000
ALLOWED_COLUMNS = {
    "training_program_id", "batch_name", "batch_code", "start_date", "end_date",
    "capacity", "expected_student_count", "actual_student_count", "batch_status",
    "location", "remarks",
}


def _parse(raw: bytes, filename: str, db: Session, user: User):
    headers, rows = read_tabular_rows(raw, filename, max_bytes=MAX_BYTES, max_rows=MAX_ROWS)
    unknown = sorted(set(headers) - ALLOWED_COLUMNS)
    if unknown:
        raise HTTPException(400, detail=f"Unsupported columns: {', '.join(unknown)}")
    if not {"training_program_id", "batch_name", "batch_code", "start_date"}.issubset(headers):
        raise HTTPException(400, detail="Required columns: training_program_id, batch_name, batch_code, start_date.")

    seen_codes: set[str] = set()
    parsed = []
    errors = []
    for row_number, values in rows:
        try:
            payload = {k: v for k, v in values.items() if k in ALLOWED_COLUMNS and v not in (None, "")}
            for field in ("training_program_id", "capacity", "expected_student_count", "actual_student_count"):
                if field in payload:
                    payload[field] = int(payload[field])
            data = BatchCreate.model_validate(payload)
            code = data.batch_code.casefold()
            if code in seen_codes or db.query(Batch).filter(Batch.batch_code == data.batch_code).first():
                raise ValueError("Batch code already exists in the file or CRM.")
            seen_codes.add(code)
            program = training_service.get_program(db, data.training_program_id, user)
            training_service.validate_batch_program(db, data.training_program_id)
            training_service.validate_batch_dates(program, data.start_date, data.end_date)
            if data.actual_student_count > data.capacity:
                raise ValueError("Actual student count cannot exceed batch capacity.")
            parsed.append((row_number, data))
        except (ValidationError, ValueError, TypeError, HTTPException) as exc:
            detail = exc.detail if isinstance(exc, HTTPException) else str(exc)
            if isinstance(exc, ValidationError):
                detail = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
            errors.append({"row": row_number, "error": detail})
    return parsed, errors


@router.post("/batches/preview")
async def preview_batch_import(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    raw = await file.read(MAX_BYTES + 1)
    parsed, errors = _parse(raw, file.filename or "upload", db, current_user)
    return {"filename": file.filename, "total_rows": len(parsed) + len(errors), "valid_rows": len(parsed), "invalid_rows": len(errors), "errors": errors, "preview": [{"row": n, **d.model_dump(mode="json")} for n, d in parsed[:20]], "can_import": bool(parsed) and not errors}


@router.post("/batches/confirm")
async def confirm_batch_import(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    raw = await file.read(MAX_BYTES + 1)
    parsed, errors = _parse(raw, file.filename or "upload", db, current_user)
    if errors:
        raise HTTPException(422, detail={"message": "Import rejected. Correct all errors and upload again.", "errors": errors})
    created = []
    try:
        for row_number, data in parsed:
            record = Batch(**data.model_dump())
            db.add(record)
            db.flush()
            audit_service.create_log(db, action="IMPORT", module_name="training", entity_type="batch", entity_id=record.id, actor_id=current_user.id, description=f"Batch imported from spreadsheet row {row_number}.", new_values=data.model_dump(mode="json"), ip_address=request.client.host if request.client else None, user_agent=request.headers.get("user-agent"), commit=False)
            created.append(record.id)
        db.commit()
    except Exception as exc:
        db.rollback()
        if isinstance(exc, IntegrityError):
            raise HTTPException(409, detail="Import was rolled back because a database constraint or duplicate batch code was detected.") from exc
        raise
    return {"message": "Batch import completed.", "created_count": len(created), "created_ids": created}
