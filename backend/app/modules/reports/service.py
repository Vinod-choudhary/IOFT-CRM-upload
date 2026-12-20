"""
=============================================================
IOFT CRM - REPORTS SERVICE
=============================================================

Purpose:
    Generate database-driven reports.

Features:
    1. Role-based report access.
    2. Report summary statistics.
    3. Detailed database reports.
    4. Date filtering.
    5. Status filtering.
    6. Pagination.
    7. Trainer and employee data restrictions.

=============================================================
"""

from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import DateTime, or_
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session, selectinload

from app.modules.users.user import User

from app.modules.institutions.institution import Institution

from app.modules.leads.lead import Lead
from app.modules.leads.follow_up import FollowUp

from app.modules.collaborations.school_partnership import (
    SchoolPartnership,
)

from app.modules.collaborations.college_engagement import (
    CollegeEngagement,
)

from app.modules.trainers.trainer import Trainer

from app.modules.training.training_program import (
    TrainingProgram,
)

from app.modules.training.batch import Batch

from app.modules.training.training_session import (
    TrainingSession,
)

from app.modules.training.trainer_assignment import (
    TrainerAssignment,
)

from app.modules.audit.models import AuditLog

from app.modules.dashboard import service as dashboard_service
from app.core.geographic_access import apply_geographic_scope


# =============================================================
# ROLE DEFINITIONS
# =============================================================

ADMIN_ROLE = "ADMIN"
MANAGEMENT_ROLE = "MANAGEMENT"
EMPLOYEE_ROLE = "EMPLOYEE"
TRAINER_COORDINATOR_ROLE = "TRAINER_COORDINATOR"
TRAINER_ROLE = "TRAINER"
REGIONAL_MANAGER_ROLE = "REGIONAL_MANAGER"


# =============================================================
# REPORT PERMISSIONS
# =============================================================

REPORT_ACCESS = {

    ADMIN_ROLE: {
        "institutions",
        "leads",
        "trainers",
        "training",
        "batches",
        "sessions",
        "assignments",
        "collaborations",
        "follow_ups",
        "activities",
        "users",
    },

    MANAGEMENT_ROLE: {
        "institutions",
        "leads",
        "trainers",
        "training",
        "batches",
        "sessions",
        "assignments",
        "collaborations",
        "follow_ups",
        "activities",
    },

    REGIONAL_MANAGER_ROLE: {
        "institutions",
        "leads",
        "trainers",
        "training",
        "batches",
        "sessions",
        "assignments",
        "collaborations",
        "follow_ups",
        "activities",
    },

    EMPLOYEE_ROLE: {
        "institutions",
        "leads",
        "follow_ups",
        "activities",
    },

    TRAINER_COORDINATOR_ROLE: {
        "institutions",
        "trainers",
        "training",
        "batches",
        "sessions",
        "assignments",
        "collaborations",
        "activities",
    },

    TRAINER_ROLE: {
        "training",
        "batches",
        "sessions",
        "assignments",
        "activities",
    },
}


# =============================================================
# USER ROLE
# =============================================================

def get_user_role(current_user: User) -> str:

    return dashboard_service.get_user_role(current_user)


# =============================================================
# AVAILABLE REPORTS
# =============================================================

def get_allowed_reports(current_user: User) -> set[str]:

    role = get_user_role(current_user)

    return REPORT_ACCESS.get(role, set())


# =============================================================
# REPORT ACCESS VALIDATION
# =============================================================

def check_report_access(
    current_user: User,
    report_type: str,
) -> None:

    if report_type not in get_allowed_reports(current_user):

        raise HTTPException(
            status_code=403,
            detail="You do not have permission to access this report.",
        )


# =============================================================
# REPORT SUMMARY
# =============================================================

def get_reports_summary(
    db: Session,
    current_user: User,
) -> dict:

    role = get_user_role(current_user)

    allowed_reports = get_allowed_reports(current_user)

    statistics = {}

    if "institutions" in allowed_reports:

        statistics["institutions"] = (
            dashboard_service.get_institution_statistics(db, current_user)
        )

    if "leads" in allowed_reports:

        statistics["leads"] = (
            dashboard_service.get_lead_statistics(
                db,
                current_user,
                role,
            )
        )

    if "trainers" in allowed_reports:

        statistics["trainers"] = (
            dashboard_service.get_trainer_statistics(db, current_user)
        )

    if "training" in allowed_reports:

        statistics["training"] = (
            dashboard_service.get_training_statistics(
                db,
                current_user,
                role,
            )
        )

    if "collaborations" in allowed_reports:

        statistics["collaborations"] = (
            dashboard_service.get_collaboration_statistics(db, current_user)
        )

    if "follow_ups" in allowed_reports:

        statistics["follow_ups"] = (
            dashboard_service.get_follow_up_statistics(
                db,
                current_user,
                role,
            )
        )

    if "users" in allowed_reports:

        statistics["users"] = (
            dashboard_service.get_user_statistics(db)
        )

    return {
        "role": role,
        "user_id": current_user.id,
        "user_name": current_user.full_name,
        "available_reports": sorted(allowed_reports),
        "statistics": statistics,
    }


# =============================================================
# COMMON DATE FILTER
# =============================================================

def apply_date_filter(
    query,
    column,
    start_date: date | None,
    end_date: date | None,
):
    """
    Apply inclusive date filters to both SQL DATE and DATETIME columns.

    For DATETIME columns, the end boundary is the start of the next day
    and uses a half-open range. This includes every time on end_date.
    """

    is_datetime = isinstance(column.type, DateTime)

    if is_datetime:
        use_timezone = bool(column.type.timezone)

        if start_date:
            start_bound = datetime.combine(
                start_date,
                time.min,
                tzinfo=timezone.utc if use_timezone else None,
            )
            query = query.filter(column >= start_bound)

        if end_date:
            end_bound = datetime.combine(
                end_date + timedelta(days=1),
                time.min,
                tzinfo=timezone.utc if use_timezone else None,
            )
            query = query.filter(column < end_bound)

    else:
        if start_date:
            query = query.filter(column >= start_date)

        if end_date:
            query = query.filter(column <= end_date)

    return query


# =============================================================
# COMMON PAGINATION
# =============================================================

def paginate_query(
    query,
    skip: int,
    limit: int,
):

    total = query.order_by(None).count()
    entity = query.column_descriptions[0]["entity"]

    records = (
        query
        .order_by(entity.id)
        .offset(skip)
        .limit(limit)
        .all()
    )

    return total, records


# =============================================================
# REPORT SERIALIZATION
# =============================================================

def serialize_institution(record: Institution) -> dict:

    return {
        "id": record.id,
        "name": record.name,
        "institution_type": record.institution_type,
        "city": record.city,
        "state": record.state,
        "is_active": record.is_active,
        "created_at": record.created_at,
    }


def serialize_lead(record: Lead) -> dict:

    return {
        "id": record.id,
        "lead_name": record.lead_name,
        "institution_name": record.institution_name,
        "institution_category": record.institution_category,
        "contact_person": record.contact_person,
        "email": record.email,
        "lead_source": record.lead_source,
        "lead_status": record.lead_status,
        "priority": record.priority,
        "assigned_employee_id": record.assigned_employee_id,
        "expected_collaboration_date": record.expected_collaboration_date,
        "created_at": record.created_at,
    }


def serialize_trainer(record: Trainer) -> dict:

    return {
        "id": record.id,
        "user_id": record.user_id,
        "full_name": record.full_name,
        "email": record.email,
        "phone": record.phone,
        "trainer_type": record.trainer_type,
        "qualification": record.qualification,
        "experience_years": record.experience_years,
        "bio": record.bio,
        "skills": [
            {
                "skill_name": skill.skill_name,
                "proficiency_level": skill.proficiency_level,
            }
            for skill in record.skills
        ],
        "availability": [
            {
                "day_of_week": slot.day_of_week,
                "start_time": slot.start_time,
                "end_time": slot.end_time,
                "is_available": slot.is_available,
            }
            for slot in record.availability
        ],
        "is_active": record.is_active,
        "created_at": record.created_at,
    }


def serialize_training_program(
    record: TrainingProgram,
) -> dict:

    return {
        "id": record.id,
        "program_name": record.program_name,
        "program_code": record.program_code,
        "program_category": record.program_category,
        "institution_id": record.institution_id,
        "start_date": record.start_date,
        "end_date": record.end_date,
        "program_status": record.program_status,
        "is_active": record.is_active,
        "created_at": record.created_at,
    }


def serialize_batch(record: Batch) -> dict:
    return {
        "id": record.id,
        "training_program_id": record.training_program_id,
        "batch_name": record.batch_name,
        "batch_code": record.batch_code,
        "start_date": record.start_date,
        "end_date": record.end_date,
        "capacity": record.capacity,
        "batch_status": record.batch_status,
        "location": record.location,
        "created_at": record.created_at,
    }


def serialize_training_session(record: TrainingSession) -> dict:
    return {
        "id": record.id,
        "batch_id": record.batch_id,
        "session_title": record.session_title,
        "session_date": record.session_date,
        "start_time": record.start_time,
        "end_time": record.end_time,
        "duration_minutes": record.duration_minutes,
        "session_status": record.session_status,
        "topic": record.topic,
        "location": record.location,
        "created_at": record.created_at,
    }


def serialize_trainer_assignment(record: TrainerAssignment) -> dict:
    return {
        "id": record.id,
        "trainer_id": record.trainer_id,
        "training_program_id": record.training_program_id,
        "batch_id": record.batch_id,
        "training_session_id": record.training_session_id,
        "assignment_title": record.assignment_title,
        "start_date": record.start_date,
        "end_date": record.end_date,
        "assignment_status": record.assignment_status,
        "remarks": record.remarks,
        "created_at": record.created_at,
    }


def serialize_follow_up(record: FollowUp) -> dict:

    return {
        "id": record.id,
        "lead_id": record.lead_id,
        "institution_id": record.institution_id,
        "assigned_user_id": record.assigned_user_id,
        "interaction_type": record.interaction_type,
        "interaction_date": record.interaction_date,
        "next_follow_up_date": record.next_follow_up_date,
        "follow_up_status": record.follow_up_status,
        "outcome": record.outcome,
        "created_at": record.created_at,
    }


def serialize_activity(record: AuditLog) -> dict:

    return {
        "id": record.id,
        "actor_id": record.actor_id,
        "action": record.action,
        "module_name": record.module_name,
        "entity_type": record.entity_type,
        "entity_id": record.entity_id,
        "description": record.description,
        "created_at": record.created_at,
    }



def serialize_user(record: User) -> dict:
    """
    Return safe user fields for the ADMIN-only users report.
    Authentication secrets and token version are never serialized.
    """

    return {
        "id": record.id,
        "full_name": record.full_name,
        "email": record.email,
        "role": record.role.name if record.role else None,
        "is_active": record.is_active,
        "created_at": record.created_at,
        "updated_at": record.updated_at,
    }


# =============================================================
# COLLABORATION REPORT SERIALIZATION
# =============================================================

def get_collaboration_records(
    db: Session,
    current_user: User,
    start_date: date | None,
    end_date: date | None,
    status: str | None,
    skip: int,
    limit: int,
) -> tuple[int, list[dict]]:

    school_query = db.query(SchoolPartnership)

    college_query = db.query(CollegeEngagement)
    if get_user_role(current_user) == "REGIONAL_MANAGER":
        scoped_institutions = apply_geographic_scope(db.query(Institution), Institution, db, current_user).with_entities(Institution.id).subquery()
        school_query = school_query.filter(SchoolPartnership.institution_id.in_(scoped_institutions))
        college_query = college_query.filter(CollegeEngagement.institution_id.in_(scoped_institutions))

    if start_date:
        school_query = school_query.filter(
            SchoolPartnership.start_date >= start_date
        )

        college_query = college_query.filter(
            CollegeEngagement.start_date >= start_date
        )

    if end_date:
        school_query = school_query.filter(
            SchoolPartnership.start_date <= end_date
        )

        college_query = college_query.filter(
            CollegeEngagement.start_date <= end_date
        )

    if status:

        school_query = school_query.filter(
            SchoolPartnership.partnership_status == status.upper()
        )

        college_query = college_query.filter(
            CollegeEngagement.engagement_status == status.upper()
        )

    total = school_query.count() + college_query.count()

    school_records = school_query.all()

    college_records = college_query.all()

    combined = []

    for record in school_records:

        combined.append({
            "id": record.id,
            "record_type": "SCHOOL_PARTNERSHIP",
            "institution_id": record.institution_id,
            "name": record.partnership_name,
            "status": record.partnership_status,
            "start_date": record.start_date,
            "end_date": record.end_date,
            "created_at": record.created_at,
        })

    for record in college_records:

        combined.append({
            "id": record.id,
            "record_type": "COLLEGE_ENGAGEMENT",
            "institution_id": record.institution_id,
            "name": record.engagement_name,
            "status": record.engagement_status,
            "start_date": record.start_date,
            "end_date": record.end_date,
            "created_at": record.created_at,
        })

    combined.sort(
        key=lambda item: (
            item["start_date"] or date.min,
            item["id"],
        ),
        reverse=True,
    )

    return total, combined[skip:skip + limit]


# =============================================================
# MAIN DETAILED REPORT FUNCTION
# =============================================================

def get_detailed_report(
    db: Session,
    current_user: User,
    report_type: str,
    start_date: date | None = None,
    end_date: date | None = None,
    status: str | None = None,
    skip: int = 0,
    limit: int = 100,
) -> dict[str, Any]:
    """
    Retrieve detailed records for a permitted report.

    Date filtering uses:
        Institutions: created_at
        Leads: created_at
        Trainers: created_at
        Training: program start_date
        Collaborations: partnership/engagement start_date
        Follow-ups: interaction_date
        Activities: created_at

    Employee and trainer records are restricted
    to their permitted data scope.
    """

    report_type = report_type.strip().lower()

    check_report_access(
        current_user,
        report_type,
    )

    role = get_user_role(current_user)

    # ---------------------------------------------------------
    # INSTITUTIONS
    # ---------------------------------------------------------

    if report_type == "institutions":

        query = apply_geographic_scope(db.query(Institution), Institution, db, current_user)

        query = apply_date_filter(
            query,
            Institution.created_at,
            start_date,
            end_date,
        )

        if status:
            normalized = status.upper()

            if normalized in {"ACTIVE", "INACTIVE"}:
                query = query.filter(
                    Institution.is_active.is_(
                        normalized == "ACTIVE"
                    )
                )
            else:
                query = query.filter(
                    Institution.institution_type == normalized
                )

        total, records = paginate_query(
            query,
            skip,
            limit,
        )

        data = [
            serialize_institution(record)
            for record in records
        ]

    # ---------------------------------------------------------
    # LEADS
    # ---------------------------------------------------------

    elif report_type == "leads":

        query = db.query(Lead)

        if role == "REGIONAL_MANAGER":
            scoped_institutions = apply_geographic_scope(db.query(Institution), Institution, db, current_user).with_entities(Institution.id).subquery()
            query = query.filter(Lead.institution_id.in_(scoped_institutions))

        if role == EMPLOYEE_ROLE:
            query = query.filter(
                Lead.assigned_employee_id == current_user.id
            )

        query = apply_date_filter(
            query,
            Lead.created_at,
            start_date,
            end_date,
        )

        if status:
            query = query.filter(
                Lead.lead_status == status.upper()
            )

        total, records = paginate_query(
            query,
            skip,
            limit,
        )

        data = [
            serialize_lead(record)
            for record in records
        ]

    # ---------------------------------------------------------
    # TRAINERS
    # ---------------------------------------------------------

    elif report_type == "trainers":

        query = db.query(Trainer).options(
            selectinload(Trainer.skills),
            selectinload(Trainer.availability),
        )
        query = apply_geographic_scope(query, Trainer, db, current_user)

        query = apply_date_filter(
            query,
            Trainer.created_at,
            start_date,
            end_date,
        )

        if status:

            normalized = status.upper()

            if normalized in {"ACTIVE", "INACTIVE"}:
                query = query.filter(
                    Trainer.is_active.is_(
                        normalized == "ACTIVE"
                    )
                )
            else:
                query = query.filter(
                    Trainer.trainer_type == normalized
                )

        total, records = paginate_query(
            query,
            skip,
            limit,
        )

        data = [
            serialize_trainer(record)
            for record in records
        ]

    # ---------------------------------------------------------
    # TRAINING PROGRAMS
    # ---------------------------------------------------------

    elif report_type == "training":

        query = db.query(TrainingProgram)
        if role == "REGIONAL_MANAGER":
            scoped_institutions = apply_geographic_scope(db.query(Institution), Institution, db, current_user).with_entities(Institution.id).subquery()
            query = query.filter(TrainingProgram.institution_id.in_(scoped_institutions))

        if role == TRAINER_ROLE:

            trainer = db.query(Trainer).filter(
                Trainer.user_id == current_user.id
            ).first()

            if trainer is None:

                query = query.filter(False)

            else:

                assigned_program_ids = (
                    db.query(
                        TrainerAssignment.training_program_id
                    )
                    .filter(
                        TrainerAssignment.trainer_id == trainer.id
                    )
                    .distinct()
                )

                query = query.filter(
                    TrainingProgram.id.in_(
                        assigned_program_ids
                    )
                )

        query = apply_date_filter(
            query,
            TrainingProgram.start_date,
            start_date,
            end_date,
        )

        if status:
            query = query.filter(
                TrainingProgram.program_status == status.upper()
            )

        total, records = paginate_query(
            query,
            skip,
            limit,
        )

        data = [
            serialize_training_program(record)
            for record in records
        ]

    # ---------------------------------------------------------
    # TRAINING BATCHES
    # ---------------------------------------------------------

    elif report_type == "batches":

        query = db.query(Batch)
        if role == "REGIONAL_MANAGER":
            scoped_programs = db.query(TrainingProgram.id).filter(TrainingProgram.institution_id.in_(apply_geographic_scope(db.query(Institution), Institution, db, current_user).with_entities(Institution.id).subquery()))
            query = query.filter(Batch.training_program_id.in_(scoped_programs))

        if role == TRAINER_ROLE:

            trainer = db.query(Trainer).filter(
                Trainer.user_id == current_user.id
            ).first()

            if trainer is None:
                query = query.filter(False)
            else:
                assigned_batch_ids = (
                    db.query(TrainerAssignment.batch_id)
                    .filter(
                        TrainerAssignment.trainer_id == trainer.id,
                        TrainerAssignment.batch_id.isnot(None),
                    )
                )
                assigned_session_batch_ids = (
                    db.query(TrainingSession.batch_id)
                    .join(
                        TrainerAssignment,
                        TrainerAssignment.training_session_id
                        == TrainingSession.id,
                    )
                    .filter(TrainerAssignment.trainer_id == trainer.id)
                )
                query = query.filter(
                    or_(
                        Batch.id.in_(assigned_batch_ids),
                        Batch.id.in_(assigned_session_batch_ids),
                    )
                )

        query = apply_date_filter(
            query,
            Batch.start_date,
            start_date,
            end_date,
        )

        if status:
            query = query.filter(Batch.batch_status == status.upper())

        total, records = paginate_query(query, skip, limit)
        data = [serialize_batch(record) for record in records]

    # ---------------------------------------------------------
    # TRAINING SESSIONS
    # ---------------------------------------------------------

    elif report_type == "sessions":

        query = db.query(TrainingSession)
        if role == "REGIONAL_MANAGER":
            scoped_batches = db.query(Batch.id).filter(Batch.training_program_id.in_(db.query(TrainingProgram.id).filter(TrainingProgram.institution_id.in_(apply_geographic_scope(db.query(Institution), Institution, db, current_user).with_entities(Institution.id).subquery()))))
            query = query.filter(TrainingSession.batch_id.in_(scoped_batches))

        if role == TRAINER_ROLE:

            trainer = db.query(Trainer).filter(
                Trainer.user_id == current_user.id
            ).first()

            if trainer is None:
                query = query.filter(False)
            else:
                assigned_session_ids = (
                    db.query(TrainerAssignment.training_session_id)
                    .filter(
                        TrainerAssignment.trainer_id == trainer.id,
                        TrainerAssignment.training_session_id.isnot(None),
                    )
                    .distinct()
                )
                assigned_batch_ids = (
                    db.query(TrainerAssignment.batch_id)
                    .filter(
                        TrainerAssignment.trainer_id == trainer.id,
                        TrainerAssignment.batch_id.isnot(None),
                    )
                    .distinct()
                )
                query = query.filter(
                    or_(
                        TrainingSession.id.in_(assigned_session_ids),
                        TrainingSession.batch_id.in_(assigned_batch_ids),
                    )
                )

        query = apply_date_filter(
            query,
            TrainingSession.session_date,
            start_date,
            end_date,
        )

        if status:
            query = query.filter(TrainingSession.session_status == status.upper())

        total, records = paginate_query(query, skip, limit)
        data = [serialize_training_session(record) for record in records]

    # ---------------------------------------------------------
    # TRAINER ASSIGNMENTS
    # ---------------------------------------------------------

    elif report_type == "assignments":

        query = db.query(TrainerAssignment)
        if role == "REGIONAL_MANAGER":
            scoped_institutions = apply_geographic_scope(
                db.query(Institution), Institution, db, current_user
            ).with_entities(Institution.id).subquery()
            scoped_programs = db.query(TrainingProgram.id).filter(
                TrainingProgram.institution_id.in_(scoped_institutions)
            )
            scoped_batches = db.query(Batch.id).filter(
                Batch.training_program_id.in_(scoped_programs)
            )
            scoped_sessions = db.query(TrainingSession.id).filter(
                TrainingSession.batch_id.in_(scoped_batches)
            )
            query = query.filter(or_(
                TrainerAssignment.training_program_id.in_(scoped_programs),
                TrainerAssignment.batch_id.in_(scoped_batches),
                TrainerAssignment.training_session_id.in_(scoped_sessions),
            ))

        if role == TRAINER_ROLE:

            trainer = db.query(Trainer).filter(
                Trainer.user_id == current_user.id
            ).first()

            if trainer is None:
                query = query.filter(False)
            else:
                query = query.filter(
                    TrainerAssignment.trainer_id == trainer.id
                )

        query = apply_date_filter(
            query,
            TrainerAssignment.start_date,
            start_date,
            end_date,
        )

        if status:
            query = query.filter(
                TrainerAssignment.assignment_status == status.upper()
            )

        total, records = paginate_query(query, skip, limit)
        data = [serialize_trainer_assignment(record) for record in records]

    # ---------------------------------------------------------
    # COLLABORATIONS
    # ---------------------------------------------------------

    elif report_type == "collaborations":

        total, data = get_collaboration_records(
            db=db,
            current_user=current_user,
            start_date=start_date,
            end_date=end_date,
            status=status,
            skip=skip,
            limit=limit,
        )

    # ---------------------------------------------------------
    # FOLLOW-UPS
    # ---------------------------------------------------------

    elif report_type == "follow_ups":

        query = db.query(FollowUp)
        if role == "REGIONAL_MANAGER":
            scoped_institutions = apply_geographic_scope(db.query(Institution), Institution, db, current_user).with_entities(Institution.id).subquery()
            query = query.filter(or_(FollowUp.institution_id.in_(scoped_institutions), FollowUp.lead_id.in_(db.query(Lead.id).filter(Lead.institution_id.in_(scoped_institutions)))) )

        if role == EMPLOYEE_ROLE:

            query = query.filter(
                FollowUp.assigned_user_id == current_user.id
            )

        query = apply_date_filter(
            query,
            FollowUp.interaction_date,
            start_date,
            end_date,
        )

        if status:
            query = query.filter(
                FollowUp.follow_up_status == status.upper()
            )

        total, records = paginate_query(
            query,
            skip,
            limit,
        )

        data = [
            serialize_follow_up(record)
            for record in records
        ]

    # ---------------------------------------------------------
    # ACTIVITIES
    # ---------------------------------------------------------

    elif report_type == "activities":

        query = db.query(AuditLog)

        if role not in {
            ADMIN_ROLE,
            MANAGEMENT_ROLE,
        }:

            query = query.filter(
                AuditLog.actor_id == current_user.id
            )

        query = apply_date_filter(
            query,
            AuditLog.created_at,
            start_date,
            end_date,
        )

        if status:
            query = query.filter(
                AuditLog.action == status.upper()
            )

        total, records = paginate_query(
            query,
            skip,
            limit,
        )

        data = [
            serialize_activity(record)
            for record in records
        ]

    # ---------------------------------------------------------
    # USERS (ADMIN ONLY)
    # ---------------------------------------------------------

    elif report_type == "users":

        query = db.query(User)

        query = apply_date_filter(
            query,
            User.created_at,
            start_date,
            end_date,
        )

        if status:
            normalized = status.strip().upper()

            if normalized in {"ACTIVE", "INACTIVE"}:
                query = query.filter(
                    User.is_active.is_(normalized == "ACTIVE")
                )
            else:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid user status filter. Use ACTIVE or INACTIVE.",
                )

        total, records = paginate_query(
            query,
            skip,
            limit,
        )

        data = [
            serialize_user(record)
            for record in records
        ]

    else:

        raise HTTPException(
            status_code=400,
            detail="Unsupported report type.",
        )

    return {
        "report_type": report_type,
        "total": total,
        "skip": skip,
        "limit": limit,
        "records": data,
    }


# =============================================================
# REPORT SERVICE COMPLETE
# =============================================================