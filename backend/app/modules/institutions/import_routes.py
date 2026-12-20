"""CSV preview and transactional import for institutions and their contacts.

The confirmation endpoint revalidates the uploaded file. Preview data is never
trusted as an instruction to write records, and no import is performed by the
preview endpoint.
"""

import csv
import io
import logging
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.core.tabular_import import read_tabular_rows
from app.core.geographic_access import ensure_location_access, role_name
from app.database.session import get_db
from app.modules.audit.service import audit_service
from app.modules.institutions.contact import InstitutionContact
from app.modules.institutions.contact_routes import authorize_institution_scope
from app.modules.institutions.contact_schemas import InstitutionContactCreate
from app.modules.institutions.institution import Institution
from app.modules.institutions.schemas import InstitutionCreate
from app.modules.users.user import User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/institutions/import", tags=["Institution Import"])

INSTITUTION_ROLES = ("ADMIN", "MANAGEMENT", "EMPLOYEE", "REGIONAL_MANAGER")
CONTACT_ROLES = ("ADMIN", "MANAGEMENT", "EMPLOYEE", "REGIONAL_MANAGER")
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_ROWS = 1000

INSTITUTION_FIELDS = {
    "name", "official_name", "institution_type", "website", "official_email",
    "phone", "alternate_phone", "country", "state", "district", "city",
    "locality", "pincode", "address", "source", "assigned_employee_id", "notes",
}
CONTACT_FIELDS = {
    "institution_id", "full_name", "designation", "department", "email", "phone",
    "alternate_phone", "is_primary", "preferred_communication",
    "decision_making_authority", "contact_status", "notes",
}


def _parse_csv(raw: bytes, import_type: str, filename: str = "upload.csv") -> list[dict[str, Any]]:
    headers, source_rows = read_tabular_rows(
        raw, filename, max_bytes=MAX_FILE_BYTES, max_rows=MAX_ROWS
    )
    fields = INSTITUTION_FIELDS if import_type == "institutions" else CONTACT_FIELDS
    unknown = sorted(set(headers) - fields)
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unsupported columns: {', '.join(unknown)}")
    required = {"name", "institution_type"} if import_type == "institutions" else {"institution_id", "full_name"}
    missing = sorted(required - set(headers))
    if missing:
        raise HTTPException(status_code=400, detail=f"Required columns missing: {', '.join(missing)}")
    rows = [{"row_number": row_number, **source} for row_number, source in source_rows]
    return rows


def _bool_value(value: str, field: str) -> bool:
    if value == "":
        return False
    normalized = value.strip().lower()
    if normalized in {"true", "1", "yes", "y"}:
        return True
    if normalized in {"false", "0", "no", "n"}:
        return False
    raise ValueError(f"{field} must be true or false.")


def _row_payload(row: dict[str, Any], import_type: str) -> dict[str, Any]:
    payload = {key: value for key, value in row.items() if key != "row_number" and value != ""}
    if import_type == "institutions" and "assigned_employee_id" in payload:
        payload["assigned_employee_id"] = int(payload["assigned_employee_id"])
    if import_type == "contacts":
        payload["institution_id"] = int(payload["institution_id"])
        for field in ("is_primary", "decision_making_authority"):
            payload[field] = _bool_value(payload.get(field, ""), field)
    return payload


def _validate_rows(db: Session, rows: list[dict[str, Any]], import_type: str, user) -> tuple[list[dict], list[dict]]:
    valid: list[dict] = []
    errors: list[dict] = []
    seen: set[tuple] = set()
    role = role_name(user)
    for row in rows:
        row_no = row["row_number"]
        try:
            payload = _row_payload(row, import_type)
            if import_type == "institutions":
                # Employees cannot choose an assignee during import; force ownership
                # before schema validation so an irrelevant CSV value cannot reject it.
                if role == "EMPLOYEE":
                    payload["assigned_employee_id"] = user.id
                data = InstitutionCreate.model_validate(payload)
                name = " ".join(data.name.split())
                city = " ".join((data.city or "").split()) or None
                key = (name.casefold(), data.institution_type, (city or "").casefold())
                if key in seen:
                    raise ValueError("Duplicate institution row in this file.")
                seen.add(key)
                duplicate = db.query(Institution).filter(
                    Institution.name.ilike(name),
                    Institution.institution_type == data.institution_type,
                    Institution.city.ilike(city) if city else Institution.city.is_(None),
                ).first()
                if duplicate:
                    raise ValueError(f"Institution already exists (ID {duplicate.id}).")
                if role != "EMPLOYEE" and payload.get("assigned_employee_id") is not None:
                    assignee = db.query(User).filter(User.id == payload["assigned_employee_id"]).first()
                    if not assignee:
                        raise ValueError("assigned_employee_id does not identify an existing user.")
                ensure_location_access(db, user, country=data.country, state=data.state, district=data.district, city=data.city)
                valid.append({"row_number": row_no, "data": data.model_dump(exclude_none=True), "preview": {"name": name, "institution_type": data.institution_type, "city": city}})
            else:
                # institution_id belongs to the CSV relationship, not the contact
                # create schema. Validate it separately and keep it alongside data.
                institution_id = payload.pop("institution_id")
                data = InstitutionContactCreate.model_validate(payload)
                institution = db.query(Institution).filter(Institution.id == institution_id).first()
                if not institution:
                    raise ValueError("institution_id does not identify an existing institution.")
                authorize_institution_scope(db, institution.id, user)
                email = str(data.email).strip().lower() if data.email else None
                key = (institution.id, email) if email else (institution.id, data.full_name.casefold())
                if key in seen:
                    raise ValueError("Duplicate contact row in this file.")
                seen.add(key)
                if email:
                    duplicate = db.query(InstitutionContact).filter(
                        InstitutionContact.institution_id == institution.id,
                        InstitutionContact.email.ilike(email),
                    ).first()
                    if duplicate:
                        raise ValueError(f"Contact already exists for this institution (ID {duplicate.id}).")
                valid.append({"row_number": row_no, "data": data.model_dump(exclude_none=True), "institution_id": institution.id, "preview": {"institution_id": institution.id, "institution_name": institution.name, "full_name": data.full_name, "email": email}})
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
async def preview_import(
    import_type: str = Form(..., pattern="^(institutions|contacts)$"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*INSTITUTION_ROLES)),
):
    raw, filename = await _read_upload(file)
    rows = _parse_csv(raw, import_type, filename)
    valid, errors = _validate_rows(db, rows, import_type, current_user)
    return {
        "import_type": import_type,
        "total_rows": len(rows),
        "valid_rows": len(valid),
        "invalid_rows": len(errors),
        "can_confirm": bool(valid) and not errors,
        "preview": [item["preview"] for item in valid],
        "errors": errors,
        "message": "Preview only. No records have been created or modified.",
    }


@router.post("/confirm", status_code=status.HTTP_201_CREATED)
async def confirm_import(
    request: Request,
    import_type: str = Form(..., pattern="^(institutions|contacts)$"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*INSTITUTION_ROLES)),
):
    raw, filename = await _read_upload(file)
    rows = _parse_csv(raw, import_type, filename)
    valid, errors = _validate_rows(db, rows, import_type, current_user)
    if errors or len(valid) != len(rows):
        raise HTTPException(status_code=422, detail={"message": "Import rejected. Correct all preview errors and upload the corrected file.", "errors": errors})

    metadata = {
        "ip_address": request.client.host if request.client else None,
        "user_agent": request.headers.get("user-agent"),
    }
    created_ids = []
    try:
        for item in valid:
            data = dict(item["data"])
            if import_type == "institutions":
                data.pop("school_details", None)
                data.pop("college_details", None)
                if role_name(current_user) == "EMPLOYEE":
                    data["assigned_employee_id"] = current_user.id
                institution = Institution(**data, created_by_id=current_user.id)
                db.add(institution)
                db.flush()
                audit_service.create_log(
                    db=db, action="IMPORT", module_name="Institutions", entity_type="Institution",
                    entity_id=institution.id, actor_id=current_user.id,
                    description=f"Imported institution '{institution.name}' from uploaded spreadsheet.",
                    new_values={"name": institution.name, "institution_type": institution.institution_type, "city": institution.city},
                    ip_address=metadata["ip_address"], user_agent=metadata["user_agent"], commit=False,
                )
            else:
                contact = InstitutionContact(institution_id=item["institution_id"], **data)
                db.add(contact)
                db.flush()
                audit_service.create_log(
                    db=db, action="IMPORT", module_name="Institution Contacts", entity_type="InstitutionContact",
                    entity_id=contact.id, actor_id=current_user.id,
                    description=f"Imported contact '{contact.full_name}' from uploaded spreadsheet.",
                    new_values={"institution_id": contact.institution_id, "full_name": contact.full_name, "email": contact.email},
                    ip_address=metadata["ip_address"], user_agent=metadata["user_agent"], commit=False,
                )
            created_ids.append(int(institution.id if import_type == "institutions" else contact.id))
        db.commit()
        return {"import_type": import_type, "created_count": len(created_ids), "created_ids": created_ids, "message": "Import completed successfully."}
    except (IntegrityError, SQLAlchemyError):
        db.rollback()
        logger.exception("Institution CSV import transaction failed.")
        raise HTTPException(status_code=409, detail="Import was rolled back because one or more records conflicted with existing data.")
    except Exception:
        db.rollback()
        logger.exception("Unexpected institution CSV import failure.")
        raise HTTPException(status_code=500, detail="Import failed and all changes were rolled back.")
