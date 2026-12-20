from datetime import date
import csv
from io import StringIO
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session
from app.core.dependencies import get_db, get_current_user
from app.modules.documents.schemas import CRMDocumentExpiryUpdate, CRMDocumentMetadata, CRMDocumentResponse, CRMDocumentReviewRequest, CRMDocumentImportPreviewResponse
from app.modules.documents import service

router = APIRouter(prefix="/documents", tags=["Document Management"])


@router.post("/import/preview", response_model=CRMDocumentImportPreviewResponse)
async def preview_document_metadata_import(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    content = await file.read((2 * 1024 * 1024) + 1)
    return service.preview_metadata_import(db, current_user, file.filename or "", content)

@router.get("/", response_model=list[CRMDocumentResponse])
def list_documents(related_module: str | None = None, related_record_id: int | None = Query(default=None, gt=0), category: str | None = None, document_status: str | None = Query(default=None, alias="status"), search: str | None = Query(default=None, max_length=200), db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return service.list_documents(db, current_user, module=related_module, record_id=related_record_id, category=category, status=document_status, search=search)

@router.get("/export/metadata.csv")
def export_document_metadata(
    related_module: str | None = None,
    related_record_id: int | None = Query(default=None, gt=0),
    category: str | None = None,
    document_status: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None, max_length=200),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Export only metadata for documents the caller is already allowed to see.

    File bytes, private storage keys and internal security fields are never exported.
    The service applies the same record-level visibility checks as the library.
    """
    documents = service.list_documents(
        db,
        current_user,
        module=related_module,
        record_id=related_record_id,
        category=category,
        status=document_status,
        search=search,
    )
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow([
        "document_id", "document_name", "category", "description",
        "related_module", "related_record_id", "original_filename",
        "file_size_bytes", "mime_type", "status", "expiry_date",
        "uploaded_by_id", "uploaded_at", "archived_at",
    ])
    for doc in documents:
        # Prevent spreadsheet formula injection in user-controlled text fields.
        def safe(value):
            value = "" if value is None else str(value)
            return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value
        writer.writerow([
            doc.id, safe(doc.document_name), safe(doc.category), safe(doc.description),
            doc.related_module, doc.related_record_id, safe(doc.original_filename),
            doc.file_size, doc.mime_type, doc.status,
            doc.expiry_date.isoformat() if doc.expiry_date else "",
            doc.uploaded_by_id, doc.uploaded_at.isoformat() if doc.uploaded_at else "",
            doc.archived_at.isoformat() if doc.archived_at else "",
        ])
    from app.modules.audit.service import audit_service
    audit_service.create_log(
        db,
        actor_id=current_user.id,
        action="DOCUMENT_METADATA_EXPORTED",
        module_name="Document Management",
        entity_type="CRMDocumentExport",
        description=f"Exported metadata for {len(documents)} visible document(s).",
        new_values={"count": len(documents), "related_module": related_module,
                    "related_record_id": related_record_id, "category": category,
                    "status": document_status},
    )
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="ioft-document-metadata.csv"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/", response_model=CRMDocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(document_name: str = Form(..., min_length=1, max_length=200), category: str = Form(..., min_length=1, max_length=60), related_module: str = Form(...), related_record_id: int = Form(..., gt=0), description: str | None = Form(default=None, max_length=4000), expiry_date: date | None = Form(default=None), file: UploadFile = File(...), db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    metadata = CRMDocumentMetadata(document_name=document_name, category=category, related_module=related_module, related_record_id=related_record_id, description=description, expiry_date=expiry_date)
    return await service.upload_document(db, current_user, metadata, file)

@router.get("/{document_id}/download")
def download_document(document_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    document, path = service.download_document(db, current_user, document_id)
    return FileResponse(path, media_type=document.mime_type, filename=document.original_filename, content_disposition_type="attachment", headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})

@router.patch("/{document_id}/status", response_model=CRMDocumentResponse)
def update_document_status(document_id: int, document_status: str = Query(..., alias="status"), db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return service.set_document_status(db, current_user, document_id, document_status)

from app.modules.documents.schemas import CRMDocumentVersionResponse


@router.get("/{document_id}/versions", response_model=list[CRMDocumentVersionResponse])
def list_document_versions(document_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return service.list_document_versions(db, current_user, document_id)


@router.post("/{document_id}/versions", response_model=CRMDocumentVersionResponse, status_code=status.HTTP_201_CREATED)
async def upload_document_version(document_id: int, change_description: str | None = Form(default=None, max_length=4000), file: UploadFile = File(...), db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return await service.upload_document_version(db, current_user, document_id, change_description, file)


@router.get("/{document_id}/versions/{version_id}/download")
def download_document_version(document_id: int, version_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    version, path = service.download_document_version(db, current_user, document_id, version_id)
    return FileResponse(path, media_type=version.mime_type, filename=version.original_filename, content_disposition_type="attachment", headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.patch("/{document_id}/expiry", response_model=CRMDocumentResponse)
def update_document_expiry(document_id: int, payload: CRMDocumentExpiryUpdate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return service.update_document_expiry(db, current_user, document_id, payload.expiry_date)


PREVIEW_HEADERS = {
    "Cache-Control": "private, no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "SAMEORIGIN",
}

@router.get("/{document_id}/preview")
def preview_document(document_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    document, path = service.preview_document(db, current_user, document_id)
    return FileResponse(path, media_type=document.mime_type, filename=document.original_filename, content_disposition_type="inline", headers=PREVIEW_HEADERS)

@router.get("/{document_id}/versions/{version_id}/preview")
def preview_document_version(document_id: int, version_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    version, path = service.preview_document_version(db, current_user, document_id, version_id)
    return FileResponse(path, media_type=version.mime_type, filename=version.original_filename, content_disposition_type="inline", headers=PREVIEW_HEADERS)


@router.post("/{document_id}/review", response_model=CRMDocumentResponse)
def review_document(document_id: int, payload: CRMDocumentReviewRequest, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return service.review_document(db, current_user, document_id, payload.decision, payload.remarks)
