"""Permission-scoped CSV/XLSX import for school partnerships and college engagements."""
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_roles
from app.core.tabular_import import read_tabular_rows
from app.modules.users.user import User
from app.modules.collaborations import service
from app.modules.collaborations.school_partnership_schemas import SchoolPartnershipCreate
from app.modules.collaborations.college_engagement_schemas import CollegeEngagementCreate

router = APIRouter(prefix="/collaborations/import", tags=["Collaborations Import"])
WRITE_ROLES = ("ADMIN", "MANAGEMENT", "TRAINER_COORDINATOR", "REGIONAL_MANAGER")
MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 1000
SCHOOL_FIELDS = {"institution_id", "partnership_name", "start_date", "end_date", "partnership_status", "academic_year", "description"}
COLLEGE_FIELDS = {"institution_id", "engagement_name", "engagement_type", "start_date", "end_date", "engagement_status", "academic_year", "description"}


def _parse_date(value: Any):
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value).strip()[:10])
    except ValueError as exc:
        raise ValueError("Use YYYY-MM-DD for dates.") from exc


def _normalise(row: dict[str, Any], kind: str) -> dict[str, Any]:
    allowed = SCHOOL_FIELDS if kind == "school-partnerships" else COLLEGE_FIELDS
    unknown = sorted(set(row) - allowed)
    if unknown:
        raise ValueError("Unsupported columns: " + ", ".join(unknown))
    payload = {key: value for key, value in row.items() if key in allowed and value not in (None, "")}
    if "institution_id" in payload:
        payload["institution_id"] = int(payload["institution_id"])
    payload["start_date"] = _parse_date(payload.get("start_date"))
    payload["end_date"] = _parse_date(payload.get("end_date"))
    if kind == "school-partnerships":
        return SchoolPartnershipCreate.model_validate(payload).model_dump()
    return CollegeEngagementCreate.model_validate(payload).model_dump()


def _validate_scope(db: Session, payload: dict[str, Any], kind: str, user: User):
    expected = "SCHOOL" if kind == "school-partnerships" else "COLLEGE"
    institution = service.validate_institution(db, payload["institution_id"], expected)
    service._validate_institution_scope(db, institution.id, user)
    if kind == "school-partnerships":
        duplicate = db.query(service.SchoolPartnership).filter(
            service.SchoolPartnership.institution_id == institution.id,
            service.SchoolPartnership.partnership_name.ilike(payload["partnership_name"]),
            service.SchoolPartnership.academic_year.ilike(payload["academic_year"]),
        ).first()
        if duplicate:
            raise ValueError("This school partnership academic year already exists.")
    else:
        duplicate = db.query(service.CollegeEngagement).filter(
            service.CollegeEngagement.institution_id == institution.id,
            service.CollegeEngagement.engagement_name.ilike(payload["engagement_name"]),
            service.CollegeEngagement.engagement_type == payload["engagement_type"],
            service.CollegeEngagement.start_date == payload["start_date"],
        ).first()
        if duplicate:
            raise ValueError("This college engagement already exists.")


def _read(file: UploadFile):
    raw = file.file.read(MAX_BYTES + 1)
    return read_tabular_rows(raw, file.filename or "upload.csv", max_bytes=MAX_BYTES, max_rows=MAX_ROWS)


@router.post("/{kind}/preview")
def preview_import(kind: str, file: UploadFile = File(...), db: Session = Depends(get_db), current_user: User = Depends(require_roles(*WRITE_ROLES))):
    if kind not in {"school-partnerships", "college-engagements"}:
        raise HTTPException(404, "Unknown collaboration import type.")
    _, rows = _read(file)
    results = []
    valid_count = 0
    for row_number, row in rows:
        try:
            payload = _normalise(row, kind)
            _validate_scope(db, payload, kind, current_user)
            results.append({"row": row_number, "valid": True, "data": payload, "errors": []})
            valid_count += 1
        except (ValueError, TypeError, ValidationError, HTTPException) as exc:
            detail = getattr(exc, "detail", None) or str(exc)
            if isinstance(detail, list):
                detail = "; ".join(str(item.get("msg", item)) for item in detail)
            results.append({"row": row_number, "valid": False, "data": row, "errors": [str(detail)]})
    return {"kind": kind, "total_rows": len(rows), "valid_rows": valid_count, "invalid_rows": len(rows)-valid_count, "rows": results}


@router.post("/{kind}/confirm")
def confirm_import(kind: str, file: UploadFile = File(...), db: Session = Depends(get_db), current_user: User = Depends(require_roles(*WRITE_ROLES))):
    if kind not in {"school-partnerships", "college-engagements"}:
        raise HTTPException(404, "Unknown collaboration import type.")
    _, rows = _read(file)
    created, skipped, errors = [], [], []
    for row_number, row in rows:
        try:
            payload = _normalise(row, kind)
            _validate_scope(db, payload, kind, current_user)
            if kind == "school-partnerships":
                record = service.create_school_partnership(db, SchoolPartnershipCreate.model_validate(payload), current_user)
            else:
                record = service.create_college_engagement(db, CollegeEngagementCreate.model_validate(payload), current_user)
            created.append({"row": row_number, "id": record.id})
        except (ValueError, TypeError, ValidationError, HTTPException) as exc:
            detail = getattr(exc, "detail", None) or str(exc)
            if isinstance(detail, list):
                detail = "; ".join(str(item.get("msg", item)) for item in detail)
            errors.append({"row": row_number, "error": str(detail)})
            skipped.append(row_number)
    return {"kind": kind, "created_count": len(created), "skipped_count": len(skipped), "created": created, "errors": errors}
