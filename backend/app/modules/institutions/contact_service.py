import logging
from datetime import datetime, timezone

from fastapi import HTTPException, Request, status
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.modules.institutions.institution import Institution
from app.modules.institutions.contact import InstitutionContact
from app.modules.institutions.contact_schemas import (
    InstitutionContactCreate,
    InstitutionContactUpdate,
)
from app.modules.audit.service import audit_service


logger = logging.getLogger(__name__)


# ============================================================
# COMMON HELPERS
# ============================================================

def get_request_metadata(request: Request) -> dict:
    return {
        "ip_address": (
            request.client.host
            if request.client is not None
            else None
        ),
        "user_agent": request.headers.get("user-agent"),
    }


def get_contact_values(contact: InstitutionContact) -> dict:
    return {
        "institution_id": contact.institution_id,
        "full_name": contact.full_name,
        "designation": contact.designation,
        "department": contact.department,
        "email": contact.email,
        "phone": contact.phone,
        "alternate_phone": contact.alternate_phone,
        "is_primary": contact.is_primary,
        "preferred_communication": contact.preferred_communication,
        "decision_making_authority": contact.decision_making_authority,
        "contact_status": contact.contact_status,
        "notes": contact.notes,
        "archived_at": (
            contact.archived_at.isoformat()
            if contact.archived_at
            else None
        ),
    }


def write_contact_audit(
    db: Session,
    *,
    request: Request,
    current_user,
    action: str,
    contact: InstitutionContact,
    description: str,
    old_values: dict | None,
    new_values: dict | None,
) -> None:
    metadata = get_request_metadata(request)

    audit_service.create_log(
        db=db,
        action=action,
        module_name="Institution Contacts",
        entity_type="InstitutionContact",
        entity_id=contact.id,
        actor_id=current_user.id,
        description=description,
        old_values=old_values,
        new_values=new_values,
        ip_address=metadata["ip_address"],
        user_agent=metadata["user_agent"],
        commit=False,
    )


def _normalize_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    return value.strip() or None


def _normalize_email(value) -> str | None:
    if value is None:
        return None
    return str(value).strip().lower() or None


def _raise_database_error(action: str, exc: SQLAlchemyError) -> None:
    logger.exception("Database error while %s institution contact.", action)
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=f"Unable to {action} institution contact.",
    ) from exc


# ============================================================
# INSTITUTION AND CONTACT RETRIEVAL
# ============================================================

def get_institution_or_404(
    db: Session,
    institution_id: int,
) -> Institution:
    institution = (
        db.query(Institution)
        .filter(Institution.id == institution_id)
        .first()
    )

    if institution is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Institution not found.",
        )

    return institution


def get_contact_or_404(
    db: Session,
    institution_id: int,
    contact_id: int,
    *,
    include_archived: bool = False,
) -> InstitutionContact:
    query = db.query(InstitutionContact).filter(
        InstitutionContact.id == contact_id,
        InstitutionContact.institution_id == institution_id,
    )

    if not include_archived:
        query = query.filter(InstitutionContact.archived_at.is_(None))

    contact = query.first()

    if contact is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Institution contact not found.",
        )

    return contact


# ============================================================
# DUPLICATE EMAIL VALIDATION
# ============================================================

def check_duplicate_email(
    db: Session,
    institution_id: int,
    email: str | None,
    exclude_contact_id: int | None = None,
):
    """Find a case-insensitive email match, including archived contacts."""
    if not email:
        return None

    query = db.query(InstitutionContact).filter(
        InstitutionContact.institution_id == institution_id,
        func.lower(InstitutionContact.email) == email.strip().lower(),
    )

    if exclude_contact_id is not None:
        query = query.filter(InstitutionContact.id != exclude_contact_id)

    # Archived contacts are included: the existing unique constraint keeps
    # their email reserved so historical records cannot collide on restore.
    return query.first()


# ============================================================
# CREATE CONTACT
# ============================================================

def create_contact(
    db: Session,
    institution_id: int,
    data: InstitutionContactCreate,
    request: Request,
    current_user,
) -> InstitutionContact:
    institution = get_institution_or_404(db, institution_id)
    email = _normalize_email(data.email)

    if check_duplicate_email(db, institution_id, email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A contact with this email already exists for this institution.",
        )

    try:
        contact = InstitutionContact(
            institution_id=institution_id,
            full_name=data.full_name.strip(),
            designation=_normalize_optional_text(data.designation),
            department=_normalize_optional_text(data.department),
            email=email,
            phone=_normalize_optional_text(data.phone),
            alternate_phone=_normalize_optional_text(data.alternate_phone),
            is_primary=data.is_primary,
            preferred_communication=_normalize_optional_text(
                data.preferred_communication
            ),
            decision_making_authority=data.decision_making_authority,
            contact_status=data.contact_status,
            notes=_normalize_optional_text(data.notes),
        )

        db.add(contact)
        db.flush()

        write_contact_audit(
            db,
            request=request,
            current_user=current_user,
            action="CREATE",
            contact=contact,
            description=(
                f"Created contact '{contact.full_name}' "
                f"for institution '{institution.name}'."
            ),
            old_values=None,
            new_values=get_contact_values(contact),
        )

        db.commit()
        db.refresh(contact)
        return contact

    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Contact conflicts with an existing database record.",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        _raise_database_error("create", exc)
    except Exception:
        db.rollback()
        logger.exception("Unexpected error while creating institution contact.")
        raise


# ============================================================
# LIST CONTACTS
# ============================================================

def list_contacts(
    db: Session,
    institution_id: int,
    *,
    skip: int = 0,
    limit: int = 100,
    search: str | None = None,
    include_archived: bool = False,
) -> dict:
    get_institution_or_404(db, institution_id)

    if skip < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Skip cannot be negative.",
        )

    if limit < 1 or limit > 500:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Limit must be between 1 and 500.",
        )

    query = db.query(InstitutionContact).filter(
        InstitutionContact.institution_id == institution_id
    )

    if not include_archived:
        query = query.filter(InstitutionContact.archived_at.is_(None))

    if search and search.strip():
        search_term = f"%{search.strip()}%"
        searchable_columns = (
            InstitutionContact.full_name,
            InstitutionContact.designation,
            InstitutionContact.department,
            InstitutionContact.email,
            InstitutionContact.phone,
            InstitutionContact.alternate_phone,
            InstitutionContact.preferred_communication,
            InstitutionContact.contact_status,
            InstitutionContact.notes,
        )

        query = query.filter(
            or_(
                *[
                    func.coalesce(column, "").ilike(search_term)
                    for column in searchable_columns
                ]
            )
        )

    total = query.count()

    contacts = (
        query.order_by(
            InstitutionContact.is_primary.desc(),
            InstitutionContact.full_name.asc(),
            InstitutionContact.id.asc(),
        )
        .offset(skip)
        .limit(limit)
        .all()
    )

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "contacts": contacts,
    }


# ============================================================
# GET CONTACT
# ============================================================

def get_contact(
    db: Session,
    institution_id: int,
    contact_id: int,
) -> InstitutionContact:
    return get_contact_or_404(db, institution_id, contact_id)


# ============================================================
# UPDATE CONTACT
# ============================================================

def update_contact(
    db: Session,
    institution_id: int,
    contact_id: int,
    data: InstitutionContactUpdate,
    request: Request,
    current_user,
) -> InstitutionContact:
    contact = get_contact_or_404(db, institution_id, contact_id)
    update_data = data.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No update information was provided.",
        )

    old_values = get_contact_values(contact)

    # These database columns are non-nullable. Reject explicit JSON nulls
    # instead of allowing a database constraint error later.
    non_nullable_fields = (
        "full_name",
        "is_primary",
        "decision_making_authority",
        "contact_status",
    )
    for field in non_nullable_fields:
        if field in update_data and update_data[field] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"{field} cannot be null.",
            )

    if "email" in update_data:
        update_data["email"] = _normalize_email(update_data["email"])

    text_fields = (
        "full_name",
        "designation",
        "department",
        "phone",
        "alternate_phone",
        "preferred_communication",
        "notes",
    )

    for field in text_fields:
        if field in update_data and update_data[field] is not None:
            normalized = _normalize_optional_text(update_data[field])
            if field == "full_name" and normalized is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Contact full name cannot be empty.",
                )
            update_data[field] = normalized

    proposed_email = update_data.get("email", contact.email)
    if check_duplicate_email(
        db,
        institution_id,
        proposed_email,
        exclude_contact_id=contact_id,
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another contact already uses this email for this institution.",
        )

    try:
        for field, value in update_data.items():
            setattr(contact, field, value)

        db.flush()
        new_values = get_contact_values(contact)

        if old_values != new_values:
            write_contact_audit(
                db,
                request=request,
                current_user=current_user,
                action="UPDATE",
                contact=contact,
                description=(
                    f"Updated contact '{contact.full_name}' "
                    f"for institution ID {institution_id}."
                ),
                old_values=old_values,
                new_values=new_values,
            )

        db.commit()
        db.refresh(contact)
        return contact

    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Contact update conflicts with an existing database record.",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        _raise_database_error("update", exc)
    except Exception:
        db.rollback()
        logger.exception("Unexpected error while updating institution contact.")
        raise


# ============================================================
# ARCHIVE CONTACT
# ============================================================

def archive_contact(
    db: Session,
    institution_id: int,
    contact_id: int,
    request: Request,
    current_user,
) -> InstitutionContact:
    contact = get_contact_or_404(
        db,
        institution_id,
        contact_id,
        include_archived=True,
    )

    if contact.archived_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Contact is already archived.",
        )

    old_values = get_contact_values(contact)

    try:
        contact.archived_at = datetime.now(timezone.utc)
        # Archived contacts cannot remain primary.
        contact.is_primary = False

        db.flush()

        write_contact_audit(
            db,
            request=request,
            current_user=current_user,
            action="ARCHIVE",
            contact=contact,
            description=(
                f"Archived contact '{contact.full_name}' "
                f"from institution ID {institution_id}."
            ),
            old_values=old_values,
            new_values=get_contact_values(contact),
        )

        db.commit()
        db.refresh(contact)
        return contact

    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Contact archive conflicts with an existing database record.",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        _raise_database_error("archive", exc)
    except Exception:
        db.rollback()
        logger.exception("Unexpected error while archiving institution contact.")
        raise


# ============================================================
# RESTORE CONTACT
# ============================================================

def restore_contact(
    db: Session,
    institution_id: int,
    contact_id: int,
    request: Request,
    current_user,
) -> InstitutionContact:
    contact = get_contact_or_404(
        db,
        institution_id,
        contact_id,
        include_archived=True,
    )

    if contact.archived_at is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Contact is not archived.",
        )

    if check_duplicate_email(
        db,
        institution_id,
        contact.email,
        exclude_contact_id=contact_id,
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Contact cannot be restored because its email is already in use.",
        )

    old_values = get_contact_values(contact)

    try:
        contact.archived_at = None
        # Restored contacts return as non-primary; the user may designate
        # them as primary separately. Multiple primary contacts are allowed.
        contact.is_primary = False

        db.flush()

        write_contact_audit(
            db,
            request=request,
            current_user=current_user,
            action="RESTORE",
            contact=contact,
            description=(
                f"Restored contact '{contact.full_name}' "
                f"for institution ID {institution_id}."
            ),
            old_values=old_values,
            new_values=get_contact_values(contact),
        )

        db.commit()
        db.refresh(contact)
        return contact

    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Contact cannot be restored because it conflicts with an existing record.",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        _raise_database_error("restore", exc)
    except Exception:
        db.rollback()
        logger.exception("Unexpected error while restoring institution contact.")
        raise
