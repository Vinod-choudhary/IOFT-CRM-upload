import os
import csv
import re
import uuid
import zipfile
from datetime import datetime, timezone
from io import BytesIO, StringIO
from pathlib import Path

from fastapi import HTTPException, UploadFile
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.modules.audit.service import audit_service
from app.modules.documents.model import CRMDocument
from app.modules.documents.version_model import CRMDocumentVersion
from app.modules.institutions.institution import Institution
from app.modules.institutions.contact import InstitutionContact
from app.modules.leads.lead import Lead
from app.modules.trainers.trainer import Trainer
from app.modules.collaborations.school_partnership import SchoolPartnership
from app.modules.collaborations.college_engagement import CollegeEngagement
from app.modules.training.training_program import TrainingProgram
from app.modules.training.batch import Batch
from app.modules.training.training_session import TrainingSession
from app.modules.training.trainer_assignment import TrainerAssignment
from app.core.geographic_access import ensure_geographic_access
from app.core.config import settings

GLOBAL_ROLES = {"ADMIN", "MANAGEMENT"}
MANAGE_ROLES = GLOBAL_ROLES | {"EMPLOYEE", "REGIONAL_MANAGER", "TRAINER_COORDINATOR"}
READ_ROLES = MANAGE_ROLES | {"TRAINER"}
ALLOWED_MODULES = {
    "INSTITUTION": Institution,
    "INSTITUTION_CONTACT": InstitutionContact,
    "LEAD": Lead,
    "TRAINER": Trainer,
    "SCHOOL_PARTNERSHIP": SchoolPartnership,
    "COLLEGE_ENGAGEMENT": CollegeEngagement,
    "TRAINING_PROGRAM": TrainingProgram,
    "BATCH": Batch,
    "TRAINING_SESSION": TrainingSession,
}
ALLOWED_TYPES = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document", ".doc": "application/msword", ".rtf": "application/rtf"}
MAX_SIZE = 10 * 1024 * 1024
PREVIEW_MIME_TYPES = {"application/pdf", "image/png", "image/jpeg"}


def _role(user):
    return user.role.name.strip().upper() if user.role and user.role.name else ""


def _storage_root():
    configured = Path(settings.CRM_DOCUMENT_STORAGE_DIR).expanduser()
    if not configured.is_absolute():
        configured = Path(__file__).resolve().parents[4] / configured
    return configured.resolve()


def _path(key: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{2}/[0-9a-f]{32}\.(pdf|png|jpg|jpeg|docx|doc|rtf)", key):
        raise HTTPException(status_code=500, detail="Document storage reference is invalid.")
    root = _storage_root()
    result = (root / key).resolve()
    try:
        result.relative_to(root)
    except ValueError as exc:
        raise HTTPException(status_code=500, detail="Document storage reference is invalid.") from exc
    return result


def _record(db: Session, module: str, record_id: int):
    model = ALLOWED_MODULES.get(module)
    if model is None:
        raise HTTPException(status_code=422, detail="Unsupported related CRM module.")
    record = db.query(model).filter(model.id == record_id).first()
    if record is None:
        raise HTTPException(status_code=404, detail="Related CRM record not found.")
    return record


def _record_access(db: Session, user, module: str, record, *, write: bool = False) -> bool:
    """Enforce document access using relationships that exist in the CRM schema.

    Regional Managers are restricted through the shared geographic-scope
    policy on the linked Institution record. Employee access remains assignment-based.
    """
    role = _role(user)
    if role in GLOBAL_ROLES:
        return True

    def institution_allowed(institution_id: int | None) -> bool:
        if not institution_id:
            return False
        institution = db.query(Institution).filter(Institution.id == institution_id).first()
        if institution is None:
            return False
        if role == "REGIONAL_MANAGER":
            try:
                ensure_geographic_access(db, Institution, institution, user)
                return True
            except HTTPException:
                return False
        return institution.assigned_employee_id == user.id

    if module == "INSTITUTION":
        if role == "REGIONAL_MANAGER":
            allowed = institution_allowed(record.id)
        else:
            allowed = getattr(record, "assigned_employee_id", None) == user.id
    elif module == "INSTITUTION_CONTACT":
        allowed = institution_allowed(getattr(record, "institution_id", None))
    elif module == "LEAD":
        if role == "REGIONAL_MANAGER":
            allowed = institution_allowed(getattr(record, "institution_id", None))
        else:
            allowed = getattr(record, "assigned_employee_id", None) == user.id
    elif module == "TRAINER":
        # Match the existing Trainer module's authorization contract:
        # ADMIN, MANAGEMENT and TRAINER_COORDINATOR manage trainer records;
        # a TRAINER may read only their own linked profile. Other CRM roles
        # (including EMPLOYEE and REGIONAL_MANAGER) do not gain trainer access
        # merely because they created the trainer record.
        if role in GLOBAL_ROLES | {"TRAINER_COORDINATOR"}:
            allowed = True
        elif role == "TRAINER":
            allowed = getattr(record, "user_id", None) == user.id and not write
        else:
            allowed = False
    elif module in {"SCHOOL_PARTNERSHIP", "COLLEGE_ENGAGEMENT"}:
        allowed = institution_allowed(getattr(record, "institution_id", None))
    elif module == "TRAINING_PROGRAM":
        institution_id = getattr(record, "institution_id", None)
        if not institution_id and getattr(record, "school_partnership_academic_year_id", None):
            from app.modules.collaborations.school_partnership_academic_year import SchoolPartnershipAcademicYear
            year = db.query(SchoolPartnershipAcademicYear).filter(SchoolPartnershipAcademicYear.id == record.school_partnership_academic_year_id).first()
            partnership = db.query(SchoolPartnership).filter(SchoolPartnership.id == year.school_partnership_id).first() if year else None
            institution_id = partnership.institution_id if partnership else None
        if not institution_id and getattr(record, "college_engagement_id", None):
            engagement = db.query(CollegeEngagement).filter(CollegeEngagement.id == record.college_engagement_id).first()
            institution_id = engagement.institution_id if engagement else None
        allowed = institution_allowed(institution_id)
        if role == "TRAINER":
            allowed = db.query(TrainerAssignment.id).join(Trainer).filter(
                TrainerAssignment.training_program_id == record.id,
                Trainer.user_id == user.id,
            ).first() is not None
    elif module in {"BATCH", "TRAINING_SESSION"}:
        batch = record if module == "BATCH" else db.query(Batch).filter(Batch.id == record.batch_id).first()
        program = db.query(TrainingProgram).filter(TrainingProgram.id == batch.training_program_id).first() if batch else None
        allowed = bool(program and _record_access(db, user, "TRAINING_PROGRAM", program, write=write))
        if role == "TRAINER" and batch:
            allowed = db.query(TrainerAssignment.id).join(Trainer).filter(
                TrainerAssignment.batch_id == batch.id,
                Trainer.user_id == user.id,
            ).first() is not None
    else:
        allowed = False

    if role == "TRAINER" and write:
        return False
    if role == "TRAINER_COORDINATOR" and module not in {"TRAINER", "TRAINING_PROGRAM", "BATCH", "TRAINING_SESSION"}:
        return False
    return bool(allowed)


def _record_security_denial(db: Session, user, *, module: str, record_id: int | str | None, operation: str) -> None:
    """Persist a minimal security event without recording file contents or secrets.

    Security telemetry must never hide the original authorization failure.
    """
    try:
        audit_service.create_log(
            db,
            actor_id=getattr(user, "id", None),
            action="DOCUMENT_ACCESS_DENIED",
            module_name="Document Management",
            entity_type="CRMDocumentAccessAttempt",
            entity_id=record_id,
            description="A document operation was denied by record-level authorization.",
            new_values={
                "related_module": str(module)[:50],
                "operation": str(operation)[:30],
                "result": "DENIED",
            },
            commit=True,
        )
    except Exception:
        # Do not leak telemetry/database errors or turn them into authorization bypasses.
        try:
            db.rollback()
        except Exception:
            pass


def _require_document_access(db: Session, user, module: str, record_id: int, *, write: bool = False):
    record = _record(db, module, record_id)
    if not _record_access(db, user, module, record, write=write):
        _record_security_denial(db, user, module=module, record_id=record_id, operation="WRITE" if write else "READ")
        raise HTTPException(status_code=403, detail="You do not have access to the related CRM record.")
    return record


def _require_existing_document_access(db: Session, user, doc, *, write: bool = False):
    try:
        return _require_document_access(db, user, doc.related_module, doc.related_record_id, write=write)
    except HTTPException:
        # _require_document_access already records authorization denials.
        raise


def _audit(db, user, action, document):
    audit_service.create_log(db, actor_id=user.id, action=action, module_name="Document Management", entity_type="CRMDocument", entity_id=document.id, description=f"{action.replace('_', ' ').title()}: {document.document_name}", new_values={"related_module": document.related_module, "related_record_id": document.related_record_id, "category": document.category, "status": document.status}, commit=False)


def list_documents(db: Session, user, *, module=None, record_id=None, category=None, status=None, search=None):
    if _role(user) not in READ_ROLES:
        raise HTTPException(status_code=403, detail="You do not have permission to access the document library.")
    query = db.query(CRMDocument)
    if module:
        query = query.filter(CRMDocument.related_module == module.upper())
    if record_id is not None:
        query = query.filter(CRMDocument.related_record_id == record_id)
    if category:
        query = query.filter(CRMDocument.category == category)
    if status:
        query = query.filter(CRMDocument.status == status.upper())
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(or_(CRMDocument.document_name.ilike(term), CRMDocument.original_filename.ilike(term), CRMDocument.description.ilike(term)))
    documents = query.order_by(CRMDocument.uploaded_at.desc(), CRMDocument.id.desc()).limit(500).all()
    visible = []
    for document in documents:
        try:
            record = _record(db, document.related_module, document.related_record_id)
        except HTTPException:
            continue
        if _record_access(db, user, document.related_module, record, write=False):
            visible.append(document)
    return visible


async def upload_document(db: Session, user, metadata, upload: UploadFile):
    if _role(user) not in MANAGE_ROLES:
        raise HTTPException(status_code=403, detail="You do not have permission to upload documents.")
    _require_document_access(db, user, metadata.related_module.upper(), metadata.related_record_id, write=True)
    filename = (upload.filename or "").replace("\\", "/").split("/")[-1].strip()
    extension = Path(filename).suffix.lower()
    if not filename or len(filename) > 255 or extension not in ALLOWED_TYPES:
        raise HTTPException(status_code=422, detail="Unsupported document filename or file type.")
    content = await upload.read(MAX_SIZE + 1)
    if not content or len(content) > MAX_SIZE:
        raise HTTPException(status_code=413, detail="Documents must be between 1 byte and 10 MB.")
    valid = {
        ".pdf": content.startswith(b"%PDF-"),
        ".png": content.startswith(bytes.fromhex("89504E470D0A1A0A")),
        ".jpg": content.startswith(bytes.fromhex("FFD8FF")),
        ".jpeg": content.startswith(bytes.fromhex("FFD8FF")),
        ".doc": content.startswith(bytes.fromhex("D0CF11E0A1B11AE1")),
        ".rtf": content.lstrip().startswith(b"{\\rtf"),
    }.get(extension)
    if extension == ".docx":
        try:
            with zipfile.ZipFile(BytesIO(content)) as archive:
                names = set(archive.namelist())
                valid = "[Content_Types].xml" in names and "word/document.xml" in names
        except (OSError, zipfile.BadZipFile):
            valid = False
    if not valid:
        raise HTTPException(status_code=422, detail="File content does not match its extension.")
    key = f"{uuid.uuid4().hex[:2]}/{uuid.uuid4().hex}{extension}"
    path = _path(key)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if os.name != "nt": path.parent.chmod(0o700)
        with path.open("xb") as handle: handle.write(content)
        if os.name != "nt": path.chmod(0o600)
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Document could not be stored.") from exc
    doc = CRMDocument(document_name=metadata.document_name.strip(), category=metadata.category.strip().upper(), description=metadata.description, related_module=metadata.related_module.upper(), related_record_id=metadata.related_record_id, original_filename=filename, storage_key=key, file_size=len(content), mime_type=ALLOWED_TYPES[extension], uploaded_by_id=user.id, status="ACTIVE", expiry_date=metadata.expiry_date)
    try:
        db.add(doc)
        db.flush()
        # Every document starts with an immutable version 1 snapshot.
        db.add(CRMDocumentVersion(
            document_id=doc.id,
            version_number=1,
            original_filename=filename,
            storage_key=key,
            file_size=len(content),
            mime_type=ALLOWED_TYPES[extension],
            change_description="Initial document upload.",
            uploaded_by_id=user.id,
        ))
        _audit(db, user, "DOCUMENT_UPLOADED", doc)
        db.commit()
        db.refresh(doc)
    except Exception:
        db.rollback(); path.unlink(missing_ok=True); raise
    return doc


def download_document(db: Session, user, document_id: int):
    if _role(user) not in READ_ROLES:
        raise HTTPException(status_code=403, detail="You do not have permission to download documents.")
    doc = db.query(CRMDocument).filter(CRMDocument.id == document_id).first()
    if doc is None: raise HTTPException(status_code=404, detail="Document not found.")
    _require_existing_document_access(db, user, doc, write=False)
    path = _path(doc.storage_key)
    if not path.is_file(): raise HTTPException(status_code=404, detail="Document file is unavailable.")
    _audit(db, user, "DOCUMENT_DOWNLOADED", doc); db.commit()
    return doc, path


def set_document_status(db: Session, user, document_id: int, status: str):
    if _role(user) not in MANAGE_ROLES:
        raise HTTPException(status_code=403, detail="You do not have permission to manage documents.")
    allowed = {"ACTIVE", "ARCHIVED", "PENDING_VERIFICATION", "VERIFIED", "REJECTED", "EXPIRED", "SUPERSEDED"}
    status = status.upper()
    if status not in allowed: raise HTTPException(status_code=422, detail="Unsupported document status.")
    doc = db.query(CRMDocument).filter(CRMDocument.id == document_id).first()
    if doc is None: raise HTTPException(status_code=404, detail="Document not found.")
    _require_existing_document_access(db, user, doc, write=True)
    old = doc.status; doc.status = status
    doc.archived_at = datetime.now(timezone.utc) if status == "ARCHIVED" else None
    doc.archived_by_id = user.id if status == "ARCHIVED" else None
    audit_service.create_log(db, actor_id=user.id, action="DOCUMENT_STATUS_CHANGED", module_name="Document Management", entity_type="CRMDocument", entity_id=doc.id, description=f"Document status changed from {old} to {status}.", old_values={"status": old}, new_values={"status": status}, commit=False)
    db.commit(); db.refresh(doc)
    return doc

# Immutable file history for the central document library.
def list_document_versions(db: Session, user, document_id: int):
    from app.modules.documents.version_model import CRMDocumentVersion
    if _role(user) not in READ_ROLES:
        raise HTTPException(status_code=403, detail="You do not have permission to view document history.")
    doc = db.query(CRMDocument).filter(CRMDocument.id == document_id).first()
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    _require_existing_document_access(db, user, doc, write=False)
    return db.query(CRMDocumentVersion).filter(CRMDocumentVersion.document_id == document_id).order_by(CRMDocumentVersion.version_number.desc()).all()


async def upload_document_version(db: Session, user, document_id: int, change_description: str | None, upload: UploadFile):
    from app.modules.documents.version_model import CRMDocumentVersion
    if _role(user) not in MANAGE_ROLES:
        raise HTTPException(status_code=403, detail="You do not have permission to upload a new document version.")
    doc = db.query(CRMDocument).filter(CRMDocument.id == document_id).with_for_update().first()
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    _require_existing_document_access(db, user, doc, write=False)
    _require_existing_document_access(db, user, doc, write=True)
    if doc.status == "ARCHIVED":
        raise HTTPException(status_code=409, detail="Restore the document before uploading a new version.")
    filename = (upload.filename or "").replace("\\", "/").split("/")[-1].strip()
    extension = Path(filename).suffix.lower()
    if not filename or len(filename) > 255 or extension not in ALLOWED_TYPES:
        raise HTTPException(status_code=422, detail="Unsupported document filename or file type.")
    content = await upload.read(MAX_SIZE + 1)
    if not content or len(content) > MAX_SIZE:
        raise HTTPException(status_code=413, detail="Documents must be between 1 byte and 10 MB.")
    valid = {
        ".pdf": content.startswith(b"%PDF-"), ".png": content.startswith(bytes.fromhex("89504E470D0A1A0A")),
        ".jpg": content.startswith(bytes.fromhex("FFD8FF")), ".jpeg": content.startswith(bytes.fromhex("FFD8FF")),
        ".doc": content.startswith(bytes.fromhex("D0CF11E0A1B11AE1")), ".rtf": content.lstrip().startswith(b"{\\rtf"),
    }.get(extension)
    if extension == ".docx":
        try:
            with zipfile.ZipFile(BytesIO(content)) as archive:
                names = set(archive.namelist())
                valid = "[Content_Types].xml" in names and "word/document.xml" in names
        except (OSError, zipfile.BadZipFile):
            valid = False
    if not valid:
        raise HTTPException(status_code=422, detail="File content does not match its extension.")
    current = db.query(CRMDocumentVersion).filter(CRMDocumentVersion.document_id == doc.id).order_by(CRMDocumentVersion.version_number.desc()).first()
    if current is None:
        # Defensive compatibility for any legacy document missed by the migration backfill.
        db.add(CRMDocumentVersion(document_id=doc.id, version_number=1, original_filename=doc.original_filename, storage_key=doc.storage_key, file_size=doc.file_size, mime_type=doc.mime_type, change_description="Initial version preserved during version-history initialization.", uploaded_by_id=doc.uploaded_by_id, uploaded_at=doc.uploaded_at))
        db.flush()
        current = db.query(CRMDocumentVersion).filter(CRMDocumentVersion.document_id == doc.id).order_by(CRMDocumentVersion.version_number.desc()).first()
    version_number = current.version_number + 1
    key = f"{uuid.uuid4().hex[:2]}/{uuid.uuid4().hex}{extension}"
    path = _path(key)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if os.name != "nt": path.parent.chmod(0o700)
        with path.open("xb") as handle: handle.write(content)
        if os.name != "nt": path.chmod(0o600)
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Document version could not be stored.") from exc
    version = CRMDocumentVersion(document_id=doc.id, version_number=version_number, original_filename=filename, storage_key=key, file_size=len(content), mime_type=ALLOWED_TYPES[extension], change_description=change_description, uploaded_by_id=user.id)
    try:
        db.add(version)
        doc.original_filename = filename
        doc.storage_key = key
        doc.file_size = len(content)
        doc.mime_type = ALLOWED_TYPES[extension]
        db.flush()
        audit_service.create_log(db, actor_id=user.id, action="DOCUMENT_VERSION_UPLOADED", module_name="Document Management", entity_type="CRMDocument", entity_id=doc.id, description=f"Uploaded version {version_number} of {doc.document_name}.", new_values={"version_number": version_number, "change_description": change_description}, commit=False)
        db.commit(); db.refresh(version)
    except Exception:
        db.rollback(); path.unlink(missing_ok=True); raise
    return version


def download_document_version(db: Session, user, document_id: int, version_id: int):
    from app.modules.documents.version_model import CRMDocumentVersion
    if _role(user) not in READ_ROLES:
        raise HTTPException(status_code=403, detail="You do not have permission to download document versions.")
    doc = db.query(CRMDocument).filter(CRMDocument.id == document_id).first()
    version = db.query(CRMDocumentVersion).filter(CRMDocumentVersion.id == version_id, CRMDocumentVersion.document_id == document_id).first()
    if doc is None or version is None:
        raise HTTPException(status_code=404, detail="Document version not found.")
    _require_existing_document_access(db, user, doc, write=False)
    path = _path(version.storage_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Document version file is unavailable.")
    audit_service.create_log(db, actor_id=user.id, action="DOCUMENT_VERSION_DOWNLOADED", module_name="Document Management", entity_type="CRMDocument", entity_id=doc.id, description=f"Downloaded version {version.version_number} of {doc.document_name}.", new_values={"version_id": version.id, "version_number": version.version_number}, commit=False)
    db.commit()
    return version, path


def update_document_expiry(db: Session, user, document_id: int, expiry_date):
    if _role(user) not in MANAGE_ROLES:
        raise HTTPException(status_code=403, detail="You do not have permission to manage document expiry.")
    doc = db.query(CRMDocument).filter(CRMDocument.id == document_id).first()
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    _require_existing_document_access(db, user, doc, write=False)
    _require_existing_document_access(db, user, doc, write=True)
    old_expiry = doc.expiry_date
    doc.expiry_date = expiry_date
    if expiry_date is not None and doc.status == "EXPIRED" and expiry_date >= datetime.now(timezone.utc).date():
        doc.status = "ACTIVE"
    audit_service.create_log(
        db, actor_id=user.id, action="DOCUMENT_EXPIRY_UPDATED",
        module_name="Document Management", entity_type="CRMDocument",
        entity_id=doc.id, description="Document expiry date updated.",
        old_values={"expiry_date": old_expiry.isoformat() if old_expiry else None},
        new_values={"expiry_date": expiry_date.isoformat() if expiry_date else None, "status": doc.status},
        commit=False,
    )
    db.commit(); db.refresh(doc)
    return doc



def preview_document(db: Session, user, document_id: int):
    """Return only explicitly supported, non-active-content formats for inline preview."""
    if _role(user) not in READ_ROLES:
        raise HTTPException(status_code=403, detail="You do not have permission to preview documents.")
    doc = db.query(CRMDocument).filter(CRMDocument.id == document_id).first()
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    _require_existing_document_access(db, user, doc, write=False)
    if doc.mime_type not in PREVIEW_MIME_TYPES:
        raise HTTPException(status_code=415, detail="Preview is available only for PDF and image documents.")
    path = _path(doc.storage_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Document file is unavailable.")
    audit_service.create_log(db, actor_id=user.id, action="DOCUMENT_PREVIEWED", module_name="Document Management", entity_type="CRMDocument", entity_id=doc.id, description=f"Previewed {doc.document_name}.", new_values={"mime_type": doc.mime_type}, commit=False)
    db.commit()
    return doc, path

def preview_document_version(db: Session, user, document_id: int, version_id: int):
    from app.modules.documents.version_model import CRMDocumentVersion
    if _role(user) not in READ_ROLES:
        raise HTTPException(status_code=403, detail="You do not have permission to preview document versions.")
    doc = db.query(CRMDocument).filter(CRMDocument.id == document_id).first()
    version = db.query(CRMDocumentVersion).filter(CRMDocumentVersion.id == version_id, CRMDocumentVersion.document_id == document_id).first()
    if doc is None or version is None:
        raise HTTPException(status_code=404, detail="Document version not found.")
    _require_existing_document_access(db, user, doc, write=False)
    if version.mime_type not in PREVIEW_MIME_TYPES:
        raise HTTPException(status_code=415, detail="Preview is available only for PDF and image documents.")
    path = _path(version.storage_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Document version file is unavailable.")
    audit_service.create_log(db, actor_id=user.id, action="DOCUMENT_VERSION_PREVIEWED", module_name="Document Management", entity_type="CRMDocument", entity_id=doc.id, description=f"Previewed version {version.version_number} of {doc.document_name}.", new_values={"version_id": version.id, "version_number": version.version_number}, commit=False)
    db.commit()
    return version, path


DOCUMENT_IMPORT_REQUIRED_COLUMNS = {
    "document_name", "category", "related_module", "related_record_id", "original_filename"
}


def preview_metadata_import(db: Session, user, filename: str, content: bytes):
    """Validate a CSV document metadata manifest without creating documents.

    Metadata CSV files cannot restore private binary files. Uploads remain subject to
    the existing secure document upload flow. This function uses the current module's
    _record_access policy, preserving geographic and record-level authorization.
    """
    if _role(user) not in MANAGE_ROLES:
        raise HTTPException(status_code=403, detail="You do not have permission to import document metadata.")
    if not filename or Path(filename).suffix.lower() != ".csv":
        raise HTTPException(status_code=422, detail="Upload a CSV document metadata manifest.")
    if not content or len(content) > 2 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="The metadata manifest must be between 1 byte and 2 MB.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=422, detail="The CSV must use UTF-8 encoding.") from exc
    try:
        reader = csv.DictReader(StringIO(text, newline=""))
        headers = {str(h or "").strip().lower() for h in (reader.fieldnames or [])}
        missing = sorted(DOCUMENT_IMPORT_REQUIRED_COLUMNS - headers)
        if missing:
            raise HTTPException(status_code=422, detail=f"Missing required CSV columns: {', '.join(missing)}")
        rows = []
        seen = set()
        duplicate_count = 0
        for row_number, raw in enumerate(reader, start=2):
            if len(rows) >= 500:
                raise HTTPException(status_code=413, detail="A maximum of 500 metadata rows can be previewed at once.")
            normalized = {str(k or "").strip().lower(): (v or "").strip() for k, v in raw.items() if k is not None}
            errors, warnings = [], []
            name = normalized.get("document_name", "")
            category = normalized.get("category", "")
            module = normalized.get("related_module", "").upper()
            record_text = normalized.get("related_record_id", "")
            original_filename = normalized.get("original_filename", "")
            record_id = None
            if not name or len(name) > 200:
                errors.append("Document name is required and must be at most 200 characters.")
            if not category or len(category) > 60:
                errors.append("Category is required and must be at most 60 characters.")
            if not original_filename or len(original_filename) > 255:
                errors.append("Original filename is required and must be at most 255 characters.")
            try:
                record_id = int(record_text)
                if record_id <= 0:
                    raise ValueError
            except (TypeError, ValueError):
                errors.append("Related record ID must be a positive integer.")
            if module not in ALLOWED_MODULES:
                errors.append("Related module is not supported.")
            elif record_id is not None and record_id > 0:
                try:
                    record = _record(db, module, record_id)
                    if not _record_access(db, user, module, record, write=True):
                        errors.append("You do not have permission to attach documents to this CRM record.")
                except HTTPException as exc:
                    errors.append("Related CRM record does not exist." if exc.status_code == 404 else "Related CRM record is invalid.")
            expiry = normalized.get("expiry_date", "")
            if expiry:
                try:
                    from datetime import date as _date
                    _date.fromisoformat(expiry)
                except ValueError:
                    errors.append("Expiry date must use YYYY-MM-DD format.")
            status_value = normalized.get("status", "ACTIVE").upper()
            if status_value not in {"ACTIVE", "ARCHIVED", "PENDING_VERIFICATION", "VERIFIED", "REJECTED", "EXPIRED", "SUPERSEDED"}:
                errors.append("Document status is not supported.")
            duplicate_key = (module, record_id, name.casefold(), original_filename.casefold())
            if duplicate_key in seen:
                duplicate_count += 1
                errors.append("Duplicate row in this import manifest.")
            else:
                seen.add(duplicate_key)
            if record_id is not None:
                existing = db.query(CRMDocument.id).filter(
                    CRMDocument.related_module == module,
                    CRMDocument.related_record_id == record_id,
                    CRMDocument.document_name == name,
                    CRMDocument.original_filename == original_filename,
                ).first()
                if existing:
                    warnings.append("A document with the same name and filename is already attached to this record; review before uploading.")
            rows.append({
                "row_number": row_number, "document_name": name or None,
                "related_module": module or None, "related_record_id": record_id,
                "original_filename": original_filename or None,
                "valid": not errors, "errors": errors, "warnings": warnings,
            })
    except csv.Error as exc:
        raise HTTPException(status_code=422, detail="The CSV file could not be parsed.") from exc
    valid_count = sum(1 for row in rows if row["valid"])
    audit_service.create_log(
        db, actor_id=user.id, action="DOCUMENT_METADATA_IMPORT_PREVIEWED",
        module_name="Document Management", entity_type="CRMDocumentImport",
        description=f"Previewed {len(rows)} document metadata row(s); {valid_count} valid.",
        new_values={"filename": Path(filename).name[:255], "total_rows": len(rows),
                    "valid_rows": valid_count, "invalid_rows": len(rows) - valid_count},
        commit=True,
    )
    return {
        "filename": Path(filename).name, "total_rows": len(rows),
        "valid_rows": valid_count, "invalid_rows": len(rows) - valid_count,
        "duplicate_rows": duplicate_count, "execution_supported": False,
        "message": "Preview only. CSV metadata does not contain private document files; upload each file through the secure Document Library before creating its document record.",
        "rows": rows,
    }
