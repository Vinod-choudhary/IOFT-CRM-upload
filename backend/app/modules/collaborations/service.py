from fastapi import HTTPException
from sqlalchemy import and_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.collaborations.school_partnership import SchoolPartnership
from app.modules.collaborations.college_engagement import CollegeEngagement
from app.modules.collaborations.school_partnership_academic_year import SchoolPartnershipAcademicYear

from app.modules.institutions.institution import Institution
from app.modules.users.user import User
from app.core.geographic_access import apply_geographic_scope, ensure_location_access, ensure_geographic_access, role_name


# ============================================================
# STATUS TRANSITIONS
# ============================================================

SCHOOL_PARTNERSHIP_TRANSITIONS = {
    "ACTIVE": {"PAUSED", "COMPLETED", "TERMINATED"},
    "PAUSED": {"ACTIVE", "COMPLETED", "TERMINATED"},
    "COMPLETED": set(),
    "TERMINATED": set(),
}

COLLEGE_ENGAGEMENT_TRANSITIONS = {
    "PLANNED": {"ACTIVE", "CANCELLED"},
    "ACTIVE": {"COMPLETED", "CANCELLED"},
    "COMPLETED": set(),
    "CANCELLED": set(),
}


# ============================================================
# COMMON DATABASE HELPERS
# ============================================================

def save_record(db: Session, record):
    try:
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="The record conflicts with existing database data.",
        )


def get_or_404(db: Session, model, record_id: int, label: str):
    record = (
        db.query(model)
        .filter(model.id == record_id)
        .first()
    )

    if not record:
        raise HTTPException(
            status_code=404,
            detail=f"{label} not found.",
        )

    return record


def _apply_collaboration_scope(query, db: Session, current_user):
    if current_user is None:
        return query

    query = apply_geographic_scope(query, Institution, db, current_user)
    if role_name(current_user) in {"EMPLOYEE", "INSTITUTIONAL_COORDINATOR"}:
        query = query.filter(Institution.assigned_employee_id == current_user.id)
    return query


def _get_scoped_collaboration(db: Session, model, record_id: int, label: str, current_user=None):
    query = db.query(model).join(Institution, model.institution_id == Institution.id).filter(model.id == record_id)
    query = _apply_collaboration_scope(query, db, current_user)
    record = query.first()
    if record is None:
        raise HTTPException(status_code=404, detail=f"{label} not found.")
    return record


def _validate_institution_scope(db: Session, institution_id: int, current_user):
    if current_user is None:
        return
    institution = get_or_404(db, Institution, institution_id, "Institution")
    ensure_geographic_access(db, Institution, institution, current_user)


def validate_dates(start_date, end_date, label):
    if end_date is not None and end_date < start_date:
        raise HTTPException(
            status_code=400,
            detail=f"{label} end date cannot be earlier than start date.",
        )


def validate_institution(
    db: Session,
    institution_id: int,
    expected_type: str,
):
    institution = get_or_404(
        db,
        Institution,
        institution_id,
        "Institution",
    )

    if institution.institution_type != expected_type:
        raise HTTPException(
            status_code=400,
            detail=f"Institution must be of type {expected_type}.",
        )

    if not institution.is_active:
        raise HTTPException(
            status_code=400,
            detail="Inactive institutions cannot have new collaborations.",
        )

    return institution


def validate_status_transition(
    current_status: str,
    new_status: str,
    transitions: dict,
    label: str,
):
    if current_status == new_status:
        return

    allowed_statuses = transitions.get(current_status, set())

    if new_status not in allowed_statuses:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Cannot change {label} status from "
                f"{current_status} to {new_status}."
            ),
        )


# ============================================================
# SCHOOL PARTNERSHIP SERVICES
# ============================================================

def create_school_partnership(
    db: Session,
    data,
    current_user: User,
):
    validate_institution(db, data.institution_id, "SCHOOL")
    _validate_institution_scope(db, data.institution_id, current_user)
    validate_dates(data.start_date, data.end_date, "Partnership")

    # A partnership is a continuing institutional relationship. A new
    # academic year is attached to the existing partnership, not duplicated.
    partnership = (
        db.query(SchoolPartnership)
        .filter(
            SchoolPartnership.institution_id == data.institution_id,
            SchoolPartnership.partnership_name.ilike(data.partnership_name),
        )
        .order_by(SchoolPartnership.id.asc())
        .first()
    )

    if partnership is not None:
        if not partnership.is_active or partnership.partnership_status in {"COMPLETED", "TERMINATED"}:
            raise HTTPException(400, "A completed or terminated partnership cannot be extended.")
        duplicate_year = db.query(SchoolPartnershipAcademicYear).filter(
            SchoolPartnershipAcademicYear.school_partnership_id == partnership.id,
            SchoolPartnershipAcademicYear.academic_year.ilike(data.academic_year),
        ).first()
        if duplicate_year:
            raise HTTPException(409, "This academic year already exists for the school partnership.")
        if data.start_date < partnership.start_date:
            raise HTTPException(400, "A later academic year cannot start before the partnership start date.")
        if partnership.end_date and data.start_date > partnership.end_date:
            partnership.end_date = data.end_date
        elif data.end_date and (partnership.end_date is None or data.end_date > partnership.end_date):
            partnership.end_date = data.end_date
        academic_year = SchoolPartnershipAcademicYear(
            school_partnership_id=partnership.id,
            academic_year=data.academic_year,
            start_date=data.start_date,
            end_date=data.end_date,
            is_active=True,
            created_by_id=current_user.id,
        )
        try:
            db.add(academic_year)
            db.add(partnership)
            db.commit()
            db.refresh(partnership)
            return partnership
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "This academic year already exists for the school partnership.")

    partnership_data = data.model_dump()
    partnership = SchoolPartnership(
        **partnership_data,
        created_by_id=current_user.id,
        is_active=True,
    )
    try:
        db.add(partnership)
        db.flush()
        db.add(SchoolPartnershipAcademicYear(
            school_partnership_id=partnership.id,
            academic_year=data.academic_year,
            start_date=data.start_date,
            end_date=data.end_date,
            is_active=True,
            created_by_id=current_user.id,
        ))
        db.commit()
        db.refresh(partnership)
        return partnership
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "The partnership or academic year conflicts with existing data.")


def list_school_partnerships(
    db: Session,
    filters,
    skip: int = 0,
    limit: int = 100,
    current_user=None,
):
    query = db.query(SchoolPartnership).join(Institution, SchoolPartnership.institution_id == Institution.id)
    query = _apply_collaboration_scope(query, db, current_user)

    if filters.institution_id is not None:
        query = query.filter(
            SchoolPartnership.institution_id == filters.institution_id
        )

    if filters.partnership_status:
        query = query.filter(
            SchoolPartnership.partnership_status
            == filters.partnership_status
        )

    if filters.academic_year:
        query = query.join(
            SchoolPartnershipAcademicYear,
            SchoolPartnershipAcademicYear.school_partnership_id == SchoolPartnership.id,
        ).filter(
            SchoolPartnershipAcademicYear.academic_year == filters.academic_year
        )

    if filters.is_active is not None:
        query = query.filter(
            SchoolPartnership.is_active == filters.is_active
        )

    if filters.start_date_from:
        query = query.filter(
            SchoolPartnership.start_date >= filters.start_date_from
        )

    if filters.start_date_to:
        query = query.filter(
            SchoolPartnership.start_date <= filters.start_date_to
        )

    total = query.count()

    partnerships = (
        query
        .order_by(SchoolPartnership.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    return total, partnerships


def get_school_partnership(
    db: Session,
    partnership_id: int,
    current_user=None,
):
    return _get_scoped_collaboration(db, SchoolPartnership, partnership_id, "School partnership", current_user)


def update_school_partnership(
    db: Session,
    partnership_id: int,
    data,
    current_user=None,
):
    partnership = get_school_partnership(db, partnership_id, current_user)

    if partnership.partnership_status in {"COMPLETED", "TERMINATED"}:
        raise HTTPException(
            status_code=400,
            detail="Completed or terminated partnerships cannot be edited.",
        )

    updates = data.model_dump(exclude_unset=True)

    institution_id = updates.get(
        "institution_id",
        partnership.institution_id,
    )

    validate_institution(
        db,
        institution_id,
        "SCHOOL",
    )
    _validate_institution_scope(db, institution_id, current_user)

    start_date = updates.get(
        "start_date",
        partnership.start_date,
    )

    end_date = updates.get(
        "end_date",
        partnership.end_date,
    )

    validate_dates(
        start_date,
        end_date,
        "Partnership",
    )

    name = updates.get(
        "partnership_name",
        partnership.partnership_name,
    )

    academic_year = updates.get(
        "academic_year",
        partnership.academic_year,
    )

    duplicate = (
        db.query(SchoolPartnership)
        .filter(
            SchoolPartnership.institution_id == institution_id,
            SchoolPartnership.partnership_name.ilike(name),
            SchoolPartnership.academic_year == academic_year,
            SchoolPartnership.id != partnership_id,
        )
        .first()
    )

    if duplicate:
        raise HTTPException(
            status_code=409,
            detail="Another partnership already exists for these details.",
        )

    if "partnership_status" in updates:
        validate_status_transition(
            partnership.partnership_status,
            updates["partnership_status"],
            SCHOOL_PARTNERSHIP_TRANSITIONS,
            "partnership",
        )

    if "is_active" in updates:
        if not updates["is_active"] and partnership.partnership_status not in {
            "COMPLETED",
            "TERMINATED",
        }:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Complete or terminate the partnership "
                    "before deactivating it."
                ),
            )

        if updates["is_active"] and partnership.partnership_status in {
            "COMPLETED",
            "TERMINATED",
        }:
            raise HTTPException(
                status_code=400,
                detail="Completed or terminated partnerships cannot be reactivated.",
            )

    for key, value in updates.items():
        setattr(partnership, key, value)

    return save_record(db, partnership)


def update_school_partnership_status(
    db: Session,
    partnership_id: int,
    new_status: str,
    current_user=None,
):
    partnership = get_school_partnership(db, partnership_id, current_user)

    validate_status_transition(
        partnership.partnership_status,
        new_status,
        SCHOOL_PARTNERSHIP_TRANSITIONS,
        "partnership",
    )

    partnership.partnership_status = new_status

    if new_status in {"COMPLETED", "TERMINATED"}:
        partnership.is_active = False

    elif new_status == "ACTIVE":
        partnership.is_active = True

    return save_record(db, partnership)


def update_school_partnership_active_status(
    db: Session,
    partnership_id: int,
    is_active: bool,
    current_user=None,
):
    partnership = get_school_partnership(db, partnership_id, current_user)

    if partnership.partnership_status in {"COMPLETED", "TERMINATED"}:
        raise HTTPException(
            status_code=400,
            detail="Completed or terminated partnerships cannot be reactivated.",
        )

    if not is_active and partnership.partnership_status != "PAUSED":
        raise HTTPException(
            status_code=400,
            detail="Pause the partnership before deactivating it.",
        )

    partnership.is_active = is_active

    return save_record(db, partnership)




# ============================================================
# SCHOOL PARTNERSHIP ACADEMIC YEAR SERVICES
# ============================================================

def create_school_partnership_academic_year(
    db: Session,
    partnership_id: int,
    data,
    current_user: User,
):
    partnership = get_school_partnership(db, partnership_id, current_user)
    if not partnership.is_active or partnership.partnership_status not in {"ACTIVE", "PAUSED"}:
        raise HTTPException(400, "Academic years can only be added to an active or paused partnership.")

    validate_dates(data.start_date, data.end_date, "Academic year")
    if data.start_date < partnership.start_date:
        raise HTTPException(400, "Academic year cannot start before the partnership.")
    if partnership.end_date and (data.end_date is None or data.end_date > partnership.end_date):
        raise HTTPException(400, "Academic year must remain within the partnership dates.")

    duplicate = db.query(SchoolPartnershipAcademicYear).filter(
        SchoolPartnershipAcademicYear.school_partnership_id == partnership_id,
        SchoolPartnershipAcademicYear.academic_year.ilike(data.academic_year),
    ).first()
    if duplicate:
        raise HTTPException(409, "This academic year already exists for the school partnership.")

    record = SchoolPartnershipAcademicYear(
        school_partnership_id=partnership_id,
        **data.model_dump(),
        created_by_id=current_user.id,
    )
    return save_record(db, record)


def list_school_partnership_academic_years(db: Session, partnership_id: int, current_user=None):
    get_school_partnership(db, partnership_id, current_user)
    return (
        db.query(SchoolPartnershipAcademicYear)
        .filter(SchoolPartnershipAcademicYear.school_partnership_id == partnership_id)
        .order_by(SchoolPartnershipAcademicYear.start_date.desc())
        .all()
    )


# ============================================================
# COLLEGE ENGAGEMENT SERVICES
# ============================================================

def create_college_engagement(
    db: Session,
    data,
    current_user: User,
):
    validate_institution(
        db,
        data.institution_id,
        "COLLEGE",
    )
    _validate_institution_scope(db, data.institution_id, current_user)

    validate_dates(
        data.start_date,
        data.end_date,
        "Engagement",
    )

    # Prevent exact duplicate engagement records while allowing
    # multiple different engagements for the same college.
    duplicate = (
        db.query(CollegeEngagement)
        .filter(
            CollegeEngagement.institution_id == data.institution_id,
            CollegeEngagement.engagement_name.ilike(
                data.engagement_name
            ),
            CollegeEngagement.engagement_type == data.engagement_type,
            CollegeEngagement.start_date == data.start_date,
        )
        .first()
    )

    if duplicate:
        raise HTTPException(
            status_code=409,
            detail="This college engagement already exists.",
        )

    engagement = CollegeEngagement(
        **data.model_dump(),
        created_by_id=current_user.id,
        is_active=True,
    )

    return save_record(db, engagement)


def list_college_engagements(
    db: Session,
    filters,
    skip: int = 0,
    limit: int = 100,
    current_user=None,
):
    query = db.query(CollegeEngagement).join(Institution, CollegeEngagement.institution_id == Institution.id)
    query = _apply_collaboration_scope(query, db, current_user)

    if filters.institution_id is not None:
        query = query.filter(
            CollegeEngagement.institution_id == filters.institution_id
        )

    if filters.engagement_type:
        query = query.filter(
            CollegeEngagement.engagement_type == filters.engagement_type
        )

    if filters.engagement_status:
        query = query.filter(
            CollegeEngagement.engagement_status
            == filters.engagement_status
        )

    if filters.academic_year:
        query = query.filter(
            CollegeEngagement.academic_year == filters.academic_year
        )

    if filters.is_active is not None:
        query = query.filter(
            CollegeEngagement.is_active == filters.is_active
        )

    if filters.start_date_from:
        query = query.filter(
            CollegeEngagement.start_date >= filters.start_date_from
        )

    if filters.start_date_to:
        query = query.filter(
            CollegeEngagement.start_date <= filters.start_date_to
        )

    total = query.count()

    engagements = (
        query
        .order_by(CollegeEngagement.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    return total, engagements


def get_college_engagement(
    db: Session,
    engagement_id: int,
    current_user=None,
):
    return _get_scoped_collaboration(db, CollegeEngagement, engagement_id, "College engagement", current_user)


def update_college_engagement(
    db: Session,
    engagement_id: int,
    data,
    current_user=None,
):
    engagement = get_college_engagement(db, engagement_id, current_user)

    if engagement.engagement_status in {"COMPLETED", "CANCELLED"}:
        raise HTTPException(
            status_code=400,
            detail="Completed or cancelled engagements cannot be edited.",
        )

    updates = data.model_dump(exclude_unset=True)

    institution_id = updates.get(
        "institution_id",
        engagement.institution_id,
    )

    validate_institution(
        db,
        institution_id,
        "COLLEGE",
    )
    _validate_institution_scope(db, institution_id, current_user)

    start_date = updates.get(
        "start_date",
        engagement.start_date,
    )

    end_date = updates.get(
        "end_date",
        engagement.end_date,
    )

    validate_dates(
        start_date,
        end_date,
        "Engagement",
    )

    name = updates.get(
        "engagement_name",
        engagement.engagement_name,
    )

    engagement_type = updates.get(
        "engagement_type",
        engagement.engagement_type,
    )

    duplicate = (
        db.query(CollegeEngagement)
        .filter(
            CollegeEngagement.institution_id == institution_id,
            CollegeEngagement.engagement_name.ilike(name),
            CollegeEngagement.engagement_type == engagement_type,
            CollegeEngagement.start_date == start_date,
            CollegeEngagement.id != engagement_id,
        )
        .first()
    )

    if duplicate:
        raise HTTPException(
            status_code=409,
            detail="Another engagement already exists for these details.",
        )

    if "engagement_status" in updates:
        validate_status_transition(
            engagement.engagement_status,
            updates["engagement_status"],
            COLLEGE_ENGAGEMENT_TRANSITIONS,
            "engagement",
        )

    if "is_active" in updates:
        if not updates["is_active"] and engagement.engagement_status not in {
            "COMPLETED",
            "CANCELLED",
        }:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Complete or cancel the engagement "
                    "before deactivating it."
                ),
            )

        if updates["is_active"] and engagement.engagement_status in {
            "COMPLETED",
            "CANCELLED",
        }:
            raise HTTPException(
                status_code=400,
                detail="Completed or cancelled engagements cannot be reactivated.",
            )

    for key, value in updates.items():
        setattr(engagement, key, value)

    return save_record(db, engagement)


def update_college_engagement_status(
    db: Session,
    engagement_id: int,
    new_status: str,
    current_user=None,
):
    engagement = get_college_engagement(db, engagement_id, current_user)

    validate_status_transition(
        engagement.engagement_status,
        new_status,
        COLLEGE_ENGAGEMENT_TRANSITIONS,
        "engagement",
    )

    engagement.engagement_status = new_status

    if new_status in {"COMPLETED", "CANCELLED"}:
        engagement.is_active = False

    elif new_status in {"PLANNED", "ACTIVE"}:
        engagement.is_active = True

    return save_record(db, engagement)


def update_college_engagement_active_status(
    db: Session,
    engagement_id: int,
    is_active: bool,
    current_user=None,
):
    engagement = get_college_engagement(db, engagement_id, current_user)

    if engagement.engagement_status in {"COMPLETED", "CANCELLED"}:
        raise HTTPException(
            status_code=400,
            detail="Completed or cancelled engagements cannot be reactivated.",
        )

    if not is_active and engagement.engagement_status != "PLANNED":
        raise HTTPException(
            status_code=400,
            detail="Only planned engagements can be deactivated directly.",
        )

    engagement.is_active = is_active

    return save_record(db, engagement)