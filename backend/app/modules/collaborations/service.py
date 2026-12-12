from fastapi import HTTPException
from sqlalchemy import and_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.collaborations.school_partnership import SchoolPartnership
from app.modules.collaborations.college_engagement import CollegeEngagement

from app.modules.institutions.institution import Institution
from app.modules.users.user import User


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
    validate_institution(
        db,
        data.institution_id,
        "SCHOOL",
    )

    validate_dates(
        data.start_date,
        data.end_date,
        "Partnership",
    )

    # Prevent duplicate partnership records for the same
    # school, partnership name and academic year.
    duplicate = (
        db.query(SchoolPartnership)
        .filter(
            SchoolPartnership.institution_id == data.institution_id,
            SchoolPartnership.partnership_name.ilike(
                data.partnership_name
            ),
            SchoolPartnership.academic_year == data.academic_year,
        )
        .first()
    )

    if duplicate:
        raise HTTPException(
            status_code=409,
            detail=(
                "A partnership with this name already exists "
                "for this school and academic year."
            ),
        )

    partnership = SchoolPartnership(
        **data.model_dump(),
        created_by_id=current_user.id,
        is_active=True,
    )

    return save_record(db, partnership)


def list_school_partnerships(
    db: Session,
    filters,
    skip: int = 0,
    limit: int = 100,
):
    query = db.query(SchoolPartnership)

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
        query = query.filter(
            SchoolPartnership.academic_year == filters.academic_year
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
):
    return get_or_404(
        db,
        SchoolPartnership,
        partnership_id,
        "School partnership",
    )


def update_school_partnership(
    db: Session,
    partnership_id: int,
    data,
):
    partnership = get_school_partnership(
        db,
        partnership_id,
    )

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
):
    partnership = get_school_partnership(
        db,
        partnership_id,
    )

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
):
    partnership = get_school_partnership(
        db,
        partnership_id,
    )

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
):
    query = db.query(CollegeEngagement)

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
):
    return get_or_404(
        db,
        CollegeEngagement,
        engagement_id,
        "College engagement",
    )


def update_college_engagement(
    db: Session,
    engagement_id: int,
    data,
):
    engagement = get_college_engagement(
        db,
        engagement_id,
    )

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
):
    engagement = get_college_engagement(
        db,
        engagement_id,
    )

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
):
    engagement = get_college_engagement(
        db,
        engagement_id,
    )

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