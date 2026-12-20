import logging
from datetime import datetime, timezone

from fastapi import HTTPException, Request, status
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.modules.institutions.institution import Institution
from app.modules.institutions.school_details import SchoolDetails
from app.modules.institutions.college_details import CollegeDetails

from app.modules.collaborations.school_partnership import SchoolPartnership
from app.modules.collaborations.college_engagement import CollegeEngagement
from app.modules.leads.lead import Lead
from app.modules.training.training_program import TrainingProgram
from app.modules.audit.service import audit_service
from app.core.geographic_access import apply_geographic_scope, ensure_geographic_access, ensure_location_access


logger = logging.getLogger(__name__)


# ============================================================
# NORMALIZATION HELPERS
# ============================================================

def normalize_name(name: str) -> str:
    return " ".join(name.strip().split())


def normalize_city(city: str | None) -> str | None:
    if city is None:
        return None

    normalized = " ".join(city.strip().split())
    return normalized or None


def normalize_text(value: str | None) -> str | None:
    if value is None:
        return None

    normalized = " ".join(value.strip().split())
    return normalized or None


# ============================================================
# AUDIT HELPERS
# ============================================================

def get_institution_audit_values(institution: Institution) -> dict:
    return {
        "name": institution.name,
        "official_name": institution.official_name,
        "institution_type": institution.institution_type,
        "website": institution.website,
        "official_email": institution.official_email,
        "phone": institution.phone,
        "alternate_phone": institution.alternate_phone,
        "country": institution.country,
        "state": institution.state,
        "district": institution.district,
        "city": institution.city,
        "locality": institution.locality,
        "pincode": institution.pincode,
        "address": institution.address,
        "source": institution.source,
        "assigned_employee_id": institution.assigned_employee_id,
        "status": institution.status,
        "is_active": institution.is_active,
        "notes": institution.notes,
    }


def get_request_audit_metadata(request: Request) -> dict:
    return {
        "ip_address": (
            request.client.host
            if request.client is not None
            else None
        ),
        "user_agent": request.headers.get("user-agent"),
    }


def _write_audit(
    db: Session,
    *,
    request: Request,
    current_user,
    action: str,
    institution: Institution,
    description: str,
    old_values: dict | None,
    new_values: dict | None,
) -> None:

    metadata = get_request_audit_metadata(request)

    audit_service.create_log(
        db=db,
        action=action,
        module_name="Institutions",
        entity_type="Institution",
        entity_id=institution.id,
        actor_id=current_user.id,
        description=description,
        old_values=old_values,
        new_values=new_values,
        ip_address=metadata["ip_address"],
        user_agent=metadata["user_agent"],
        commit=False,
    )


# ============================================================
# INSTITUTION RETRIEVAL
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


def get_institution(
    db: Session,
    institution_id: int,
    current_user=None,
) -> Institution:

    institution = get_institution_or_404(db, institution_id)
    ensure_geographic_access(db, Institution, institution, current_user)
    return institution


# ============================================================
# DUPLICATE DETECTION
# ============================================================

def find_duplicate_institution(
    db: Session,
    name: str,
    institution_type: str,
    city: str | None,
    exclude_id: int | None = None,
):

    query = db.query(Institution).filter(
        func.lower(Institution.name) == name.lower(),
        Institution.institution_type == institution_type,
    )

    if city is None:
        query = query.filter(Institution.city.is_(None))
    else:
        query = query.filter(
            func.lower(Institution.city) == city.lower()
        )

    if exclude_id is not None:
        query = query.filter(
            Institution.id != exclude_id
        )

    return query.first()


# ============================================================
# CATEGORY VALIDATION
# ============================================================

def validate_institution_type_change(
    db: Session,
    institution: Institution,
    new_type: str,
) -> None:

    if institution.institution_type == new_type:
        return

    dependencies = (
        (SchoolPartnership, "school partnership"),
        (CollegeEngagement, "college engagement"),
        (Lead, "linked lead"),
        (TrainingProgram, "linked training program"),
    )

    for model, label in dependencies:

        exists = (
            db.query(model.id)
            .filter(
                model.institution_id == institution.id
            )
            .first()
        )

        if exists:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Institution type cannot be changed because "
                    f"{label} records already exist."
                ),
            )

    # Do not silently discard category-specific information.
    if institution.institution_type == "SCHOOL":
        if institution.school_details is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Remove or migrate the existing school details "
                    "before changing the institution type."
                ),
            )

    if institution.institution_type == "COLLEGE":
        if institution.college_details is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Remove or migrate the existing college details "
                    "before changing the institution type."
                ),
            )


# ============================================================
# CATEGORY DETAIL CREATION
# ============================================================

def _create_category_details(
    db: Session,
    institution: Institution,
    data,
) -> None:

    if institution.institution_type == "SCHOOL":

        if data.school_details is not None:

            details = SchoolDetails(
                institution_id=institution.id,
                **data.school_details.model_dump(),
            )

            db.add(details)

    elif institution.institution_type == "COLLEGE":

        if data.college_details is not None:

            details = CollegeDetails(
                institution_id=institution.id,
                **data.college_details.model_dump(),
            )

            db.add(details)


# ============================================================
# CREATE INSTITUTION
# ============================================================

def create_institution(
    db: Session,
    data,
    request: Request,
    current_user,
):

    name = normalize_name(data.name)
    city = normalize_city(data.city)

    if find_duplicate_institution(
        db,
        name,
        data.institution_type,
        city,
    ):

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "An institution with the same name, type "
                "and city already exists."
            ),
        )

    institution_data = data.model_dump(
        exclude={
            "school_details",
            "college_details",
        }
    )

    institution_data["name"] = name
    institution_data["city"] = city
    institution_data["status"] = "ACTIVE"
    institution_data["is_active"] = True
    institution_data["created_by_id"] = current_user.id

    ensure_location_access(
        db, current_user, country=institution_data.get("country"),
        state=institution_data.get("state"), district=institution_data.get("district"),
        city=institution_data.get("city"),
    )
    institution = Institution(**institution_data)

    try:

        db.add(institution)
        db.flush()

        _create_category_details(
            db,
            institution,
            data,
        )

        db.flush()

        _write_audit(
            db,
            request=request,
            current_user=current_user,
            action="CREATE",
            institution=institution,
            description=(
                f"Created {institution.institution_type.lower()} "
                f"institution '{institution.name}'."
            ),
            old_values=None,
            new_values=get_institution_audit_values(institution),
        )

        db.commit()
        db.refresh(institution)

        logger.info(
            "Institution created successfully. ID=%s, Type=%s",
            institution.id,
            institution.institution_type,
        )

        return institution

    except IntegrityError:

        db.rollback()

        logger.exception(
            "Database integrity error while creating institution."
        )

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Institution could not be created because "
                "a conflicting record already exists."
            ),
        )

    except SQLAlchemyError:

        db.rollback()

        logger.exception(
            "Database or audit error while creating institution."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create institution.",
        )

    except Exception:

        db.rollback()

        logger.exception(
            "Unexpected error while creating institution."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create institution.",
        )


# ============================================================
# SEARCH, FILTER AND SORT INSTITUTIONS
# ============================================================

def list_institutions(
    db: Session,
    *,
    skip: int = 0,
    limit: int = 100,
    institution_type: str | None = None,
    city: str | None = None,
    state: str | None = None,
    is_active: bool | None = None,
    search: str | None = None,
    district: str | None = None,
    status_filter: str | None = None,
    assigned_employee_id: int | None = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
    current_user=None,
) -> dict:

    query = db.query(Institution)
    query = apply_geographic_scope(query, Institution, db, current_user)

    if institution_type:

        institution_type = institution_type.strip().upper()

        if institution_type not in {"SCHOOL", "COLLEGE"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Institution type must be SCHOOL or COLLEGE.",
            )

        query = query.filter(
            Institution.institution_type == institution_type
        )

    if status_filter:

        status_filter = status_filter.strip().upper()

        allowed_statuses = {
            "ACTIVE",
            "INACTIVE",
            "PROSPECT",
            "ARCHIVED",
        }

        if status_filter not in allowed_statuses:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid institution status.",
            )

        query = query.filter(
            Institution.status == status_filter
        )

    if city:
        query = query.filter(
            func.lower(Institution.city)
            == normalize_city(city).lower()
        )

    if state:
        query = query.filter(
            func.lower(Institution.state)
            == state.strip().lower()
        )

    if district:
        query = query.filter(
            func.lower(Institution.district)
            == district.strip().lower()
        )

    if is_active is not None:
        query = query.filter(
            Institution.is_active == is_active
        )

    if assigned_employee_id is not None:
        query = query.filter(
            Institution.assigned_employee_id
            == assigned_employee_id
        )

    if search:

        search_term = f"%{search.strip()}%"

        query = query.filter(
            or_(
                Institution.name.ilike(search_term),
                Institution.official_name.ilike(search_term),
                Institution.city.ilike(search_term),
                Institution.district.ilike(search_term),
                Institution.state.ilike(search_term),
                Institution.official_email.ilike(search_term),
                Institution.phone.ilike(search_term),
            )
        )

    sortable_columns = {
        "name": Institution.name,
        "city": Institution.city,
        "district": Institution.district,
        "state": Institution.state,
        "created_at": Institution.created_at,
        "updated_at": Institution.updated_at,
        "status": Institution.status,
    }

    if sort_by not in sortable_columns:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid sorting field.",
        )

    sort_column = sortable_columns[sort_by]

    if sort_order.lower() == "asc":
        query = query.order_by(sort_column.asc())
    elif sort_order.lower() == "desc":
        query = query.order_by(sort_column.desc())
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Sort order must be asc or desc.",
        )

    total = query.count()

    institutions = (
        query
        .order_by(
            sort_column.asc()
            if sort_order.lower() == "asc"
            else sort_column.desc(),
            Institution.id.desc(),
        )
        .offset(skip)
        .limit(limit)
        .all()
    )

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "institutions": institutions,
    }


# ============================================================
# UPDATE INSTITUTION
# ============================================================

def _update_category_details(
    db: Session,
    institution: Institution,
    *,
    school_details_data=None,
    college_details_data=None,
) -> None:
    """Create or update the detail record matching the institution category."""
    if school_details_data is not None:
        if institution.institution_type != "SCHOOL":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="School details can only be saved for a school institution.",
            )
        values = school_details_data.model_dump(exclude_unset=True)
        details = institution.school_details
        if details is None:
            details = SchoolDetails(institution_id=institution.id, **values)
            db.add(details)
        else:
            for field, value in values.items():
                setattr(details, field, value)

    if college_details_data is not None:
        if institution.institution_type != "COLLEGE":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="College details can only be saved for a college institution.",
            )
        values = college_details_data.model_dump(exclude_unset=True)
        details = institution.college_details
        if details is None:
            details = CollegeDetails(institution_id=institution.id, **values)
            db.add(details)
        else:
            for field, value in values.items():
                setattr(details, field, value)


def update_institution(
    db: Session,
    institution_id: int,
    data,
    request: Request,
    current_user,
) -> Institution:
    institution = get_institution_or_404(db, institution_id)
    ensure_geographic_access(db, Institution, institution, current_user)

    updates = data.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields were provided for updating.",
        )

    school_details_data = updates.pop("school_details", None)
    college_details_data = updates.pop("college_details", None)

    required_fields = {
        "name", "institution_type", "country", "state", "district", "city",
    }
    for field in required_fields:
        if field in updates and updates[field] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Institution {field} cannot be NULL.",
            )

    new_name = normalize_name(updates.get("name", institution.name))
    new_type = updates.get("institution_type", institution.institution_type)
    new_city = normalize_city(updates.get("city", institution.city))
    ensure_location_access(
        db, current_user,
        country=updates.get("country", institution.country),
        state=updates.get("state", institution.state),
        district=updates.get("district", institution.district),
        city=new_city,
    )

    validate_institution_type_change(db, institution, new_type)

    if school_details_data is not None and new_type != "SCHOOL":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="School details can only be supplied for a SCHOOL institution.",
        )
    if college_details_data is not None and new_type != "COLLEGE":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="College details can only be supplied for a COLLEGE institution.",
        )

    duplicate = find_duplicate_institution(
        db, name=new_name, institution_type=new_type,
        city=new_city, exclude_id=institution_id,
    )
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Another institution with the same name, "
                "type and city already exists."
            ),
        )

    old_values = get_institution_audit_values(institution)
    updates["name"] = new_name
    updates["city"] = new_city
    updates["updated_by_id"] = current_user.id

    try:
        for field, value in updates.items():
            setattr(institution, field, value)

        db.flush()
        _update_category_details(
            db, institution,
            school_details_data=school_details_data,
            college_details_data=college_details_data,
        )
        db.flush()

        new_values = get_institution_audit_values(institution)
        if school_details_data is not None:
            new_values["school_details"] = school_details_data.model_dump(exclude_unset=True)
        if college_details_data is not None:
            new_values["college_details"] = college_details_data.model_dump(exclude_unset=True)

        if old_values != new_values or school_details_data is not None or college_details_data is not None:
            _write_audit(
                db, request=request, current_user=current_user,
                action="UPDATE", institution=institution,
                description=f"Updated institution '{institution.name}'.",
                old_values=old_values, new_values=new_values,
            )

        db.commit()
        db.refresh(institution)
        logger.info("Institution updated successfully. ID=%s", institution.id)
        return institution

    except HTTPException:
        db.rollback()
        raise
    except IntegrityError:
        db.rollback()
        logger.exception("Database integrity error while updating institution.")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Institution could not be updated because "
                "a conflicting record already exists."
            ),
        )
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Database or audit error while updating institution.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update institution.",
        )
    except Exception:
        db.rollback()
        logger.exception("Unexpected error while updating institution.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update institution.",
        )


# ============================================================
# STATUS MANAGEMENT
# ============================================================

def set_institution_status(
    db: Session,
    institution_id: int,
    new_status: str,
    request: Request,
    current_user,
) -> Institution:

    institution = get_institution_or_404(
        db,
        institution_id,
    )

    new_status = new_status.strip().upper()

    allowed_statuses = {
        "ACTIVE",
        "INACTIVE",
        "PROSPECT",
        "ARCHIVED",
    }

    if new_status not in allowed_statuses:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid institution status.",
        )

    if institution.status == "ARCHIVED" and new_status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Archived institutions can only be restored to ACTIVE."
            ),
        )

    if institution.status == new_status:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Institution is already {new_status.lower()}.",
        )

    old_values = {
        "status": institution.status,
        "is_active": institution.is_active,
    }

    institution.status = new_status

    # Compatibility mapping for older modules using is_active.
    institution.is_active = new_status in {
        "ACTIVE",
        "PROSPECT",
    }

    institution.archived_at = (
        datetime.now(timezone.utc)
        if new_status == "ARCHIVED"
        else None
    )

    institution.updated_by_id = current_user.id

    new_values = {
        "status": institution.status,
        "is_active": institution.is_active,
    }

    try:

        db.flush()

        _write_audit(
            db,
            request=request,
            current_user=current_user,
            action=f"STATUS_{new_status}",
            institution=institution,
            description=(
                f"Changed institution '{institution.name}' "
                f"status to {new_status}."
            ),
            old_values=old_values,
            new_values=new_values,
        )

        db.commit()
        db.refresh(institution)

        return institution

    except SQLAlchemyError:

        db.rollback()

        logger.exception(
            "Database or audit error while changing institution status."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update institution status.",
        )


def update_institution_status(
    db: Session,
    institution_id: int,
    *,
    is_active: bool,
    request: Request,
    current_user,
) -> Institution:

    institution = get_institution_or_404(
        db,
        institution_id,
    )

    if is_active:
        new_status = "ACTIVE"
    else:
        new_status = "INACTIVE"

    return set_institution_status(
        db=db,
        institution_id=institution_id,
        new_status=new_status,
        request=request,
        current_user=current_user,
    )