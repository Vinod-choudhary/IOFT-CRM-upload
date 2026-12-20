"""Validated CSV preview and atomic creation for Lead Management."""

import csv
import io
import logging
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from pydantic import ValidationError
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.core.tabular_import import read_tabular_rows
from app.core.geographic_access import ensure_geographic_access, role_name
from app.database.models import User
from app.database.session import get_db
from app.modules.audit.service import audit_service
from app.modules.institutions.institution import Institution
from app.modules.leads import service as lead_service
from app.modules.leads.lead import Lead
from app.modules.leads.schemas import LeadCreate

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/leads/import", tags=["Lead Import"])

WRITE_ROLES = ("ADMIN", "MANAGEMENT", "EMPLOYEE", "REGIONAL_MANAGER")
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_ROWS = 1000
CSV_FIELDS = {
    "lead_name", "institution_id", "institution_name", "institution_category",
    "contact_person", "contact_number", "email", "lead_source", "priority",
    "expected_opportunity", "expected_collaboration_date", "next_follow_up_date",
    "remarks", "assigned_employee_id",
}
REQUIRED_FIELDS = {"lead_name", "institution_category"}


def _parse_csv(raw: bytes, filename: str = "upload.csv") -> list[dict[str, Any]]:
    headers, source_rows = read_tabular_rows(
        raw, filename, max_bytes=MAX_FILE_BYTES, max_rows=MAX_ROWS
    )
    unknown = sorted(set(headers) - CSV_FIELDS)
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unsupported columns: {', '.join(unknown)}")
    missing = sorted(REQUIRED_FIELDS - set(headers))
    if missing:
        raise HTTPException(status_code=400, detail=f"Required columns missing: {', '.join(missing)}")
    if not ({"institution_id", "institution_name"} & set(headers)):
        raise HTTPException(status_code=400, detail="Include institution_id or institution_name.")
    return [{"row_number": row_number, **source} for row_number, source in source_rows]


def _payload_from_row(row: dict[str, Any]) -> dict[str, Any]:
    payload = {key: value for key, value in row.items() if key != "row_number" and value != ""}
    for field in ("institution_id", "assigned_employee_id"):
        if field in payload:
            payload[field] = int(payload[field])
    return payload


def _resolve_institution(
    db: Session,
    payload: dict[str, Any],
    user: User,
    role: str,
) -> Institution | None:
    """Resolve a supplied institution ID/name and enforce role-specific access."""
    category = payload["institution_category"]
    supplied_id = payload.get("institution_id")
    supplied_name = (payload.get("institution_name") or "").strip()
    institution: Institution | None = None

    if supplied_id is not None:
        institution = lead_service.validate_institution(db, supplied_id, category)
        if supplied_name and supplied_name.casefold() != institution.name.strip().casefold():
            raise ValueError(
                "institution_name does not match the institution_id. Use the exact institution record or correct the name."
            )
    elif supplied_name:
        matches = (
            db.query(Institution)
            .filter(
                func.lower(func.trim(Institution.name)) == supplied_name.casefold(),
                Institution.institution_type == category,
            )
            .order_by(Institution.id.asc())
            .all()
        )
        if len(matches) > 1:
            ids = ", ".join(str(item.id) for item in matches)
            raise ValueError(
                f"More than one {category.lower()} institution matches '{supplied_name}'. "
                f"Specify institution_id to identify the correct record (matching IDs: {ids})."
            )
        if len(matches) == 1:
            institution = matches[0]
            payload["institution_id"] = institution.id
            payload["institution_name"] = institution.name
        # Admin/Management may still register an unregistered prospect by name.
        # Employee and Regional Manager leads must always link to an existing record.
    else:
        raise ValueError("Provide institution_id or institution_name.")

    if institution is not None:
        # Always persist the canonical institution name alongside the FK.
        payload["institution_id"] = institution.id
        payload["institution_name"] = institution.name

    if role == "EMPLOYEE":
        if institution is None:
            raise ValueError("Employees must link leads to an existing institution assigned to them.")
        if institution.assigned_employee_id != user.id:
            raise ValueError("Institution is not assigned to the current employee.")
        if payload.get("assigned_employee_id") not in (None, user.id):
            raise ValueError("Employees cannot assign leads to another employee.")
        payload["assigned_employee_id"] = user.id

    elif role == "REGIONAL_MANAGER":
        if institution is None:
            raise ValueError("Regional Managers must link leads to an existing institution within their assigned region.")
        ensure_geographic_access(db, Institution, institution, user)

    return institution


def _validate_rows(db: Session, rows: list[dict[str, Any]], user: User):
    valid: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    seen: set[tuple[Any, ...]] = set()
    role = role_name(user)

    for row in rows:
        row_no = row["row_number"]
        try:
            payload = _payload_from_row(row)
            institution = _resolve_institution(db, payload, user, role)

            data = LeadCreate.model_validate(payload)
            # Recheck category and existence through the established service validator.
            if data.institution_id is not None:
                institution = lead_service.validate_institution(
                    db, data.institution_id, data.institution_category
                )
            lead_service.validate_employee(db, data.assigned_employee_id)

            normalized_email = str(data.email).strip().casefold() if data.email else None
            if normalized_email:
                duplicate_key = (data.institution_category, "email", normalized_email)
            elif data.institution_id is not None:
                duplicate_key = (data.institution_category, "institution_id", data.institution_id)
            else:
                duplicate_key = (
                    data.institution_category,
                    "institution_name",
                    (data.institution_name or "").strip().casefold(),
                )

            if duplicate_key in seen:
                raise ValueError("Duplicate lead row in this CSV file.")
            seen.add(duplicate_key)

            try:
                lead_service.check_duplicate_lead(
                    db,
                    data.institution_id,
                    data.institution_name,
                    data.institution_category,
                    str(data.email) if data.email else None,
                )
            except HTTPException as exc:
                raise ValueError(exc.detail) from exc

            valid.append({
                "row_number": row_no,
                "data": data.model_dump(),
                "preview": {
                    "lead_name": data.lead_name,
                    "institution_name": data.institution_name or (institution.name if institution else None),
                    "institution_id": data.institution_id,
                    "institution_category": data.institution_category,
                    "contact_person": data.contact_person,
                    "email": str(data.email) if data.email else None,
                    "priority": data.priority,
                },
            })
        except (ValidationError, ValueError, TypeError) as exc:
            detail = exc.errors() if isinstance(exc, ValidationError) else str(exc)
            errors.append({"row_number": row_no, "error": detail})
        except HTTPException as exc:
            errors.append({"row_number": row_no, "error": exc.detail})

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
async def preview_lead_import(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    raw, filename = await _read_upload(file)
    rows = _parse_csv(raw, filename)
    valid, errors = _validate_rows(db, rows, current_user)
    return {
        "import_type": "leads",
        "total_rows": len(rows),
        "valid_rows": len(valid),
        "invalid_rows": len(errors),
        "possible_duplicates": sum(
            1 for item in errors
            if "duplicate" in str(item["error"]).casefold()
            or "similar active lead" in str(item["error"]).casefold()
        ),
        "can_confirm": bool(valid) and not errors,
        "preview": [item["preview"] for item in valid],
        "errors": errors,
        "message": "Preview only. No leads have been created or modified.",
    }


@router.post("/confirm", status_code=status.HTTP_201_CREATED)
async def confirm_lead_import(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    # Re-parse and revalidate at confirmation time; preview is never trusted as state.
    raw, filename = await _read_upload(file)
    rows = _parse_csv(raw, filename)
    valid, errors = _validate_rows(db, rows, current_user)
    if errors or len(valid) != len(rows):
        raise HTTPException(status_code=422, detail={
            "message": "Import rejected. Correct all preview errors and upload the corrected file.",
            "errors": errors,
        })

    created_ids: list[int] = []
    try:
        for item in valid:
            payload = dict(item["data"])
            if role_name(current_user) == "EMPLOYEE":
                payload["assigned_employee_id"] = current_user.id
            payload["created_by_id"] = current_user.id
            payload["lead_status"] = "NEW"

            lead = Lead(**payload)
            db.add(lead)
            db.flush()

            audit_service.create_log(
                db,
                action="IMPORT",
                module_name="Lead Management",
                entity_type="Lead",
                entity_id=lead.id,
                actor_id=current_user.id,
                description=f"Imported lead '{lead.lead_name}' from uploaded spreadsheet.",
                new_values={
                    "lead_name": lead.lead_name,
                    "institution_id": lead.institution_id,
                    "institution_name": lead.institution_name,
                    "institution_category": lead.institution_category,
                    "assigned_employee_id": lead.assigned_employee_id,
                },
                ip_address=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent"),
                commit=False,
            )
            created_ids.append(int(lead.id))

        db.commit()
        return {
            "import_type": "leads",
            "created_count": len(created_ids),
            "created_ids": created_ids,
            "message": "Lead import completed successfully.",
        }
    except (IntegrityError, SQLAlchemyError):
        db.rollback()
        logger.exception("Lead CSV import transaction failed.")
        raise HTTPException(
            status_code=409,
            detail="Import was rolled back because one or more records conflicted with existing data.",
        )
    except Exception:
        db.rollback()
        logger.exception("Unexpected lead CSV import failure.")
        raise HTTPException(status_code=500, detail="Import failed and all changes were rolled back.")
