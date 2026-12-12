"""
IOFT CRM - Dashboard Service

Database-backed, role-aware dashboard statistics.

The service deliberately uses only fields present in the supplied ORM models.
It does not infer leave records, attendance, regional ownership, or institution
ownership because those relationships are not represented in the supplied
models.
"""

from datetime import date, datetime, time, timezone

from sqlalchemy import distinct, or_
from sqlalchemy.orm import Session, joinedload

from app.modules.institutions.institution import Institution
from app.modules.leads.lead import Lead
from app.modules.leads.follow_up import FollowUp
from app.modules.collaborations.school_partnership import SchoolPartnership
from app.modules.collaborations.college_engagement import CollegeEngagement
from app.modules.trainers.trainer import Trainer
from app.modules.trainers.trainer_availability import TrainerAvailability
from app.modules.training.training_program import TrainingProgram
from app.modules.training.batch import Batch
from app.modules.training.training_session import TrainingSession
from app.modules.training.trainer_assignment import TrainerAssignment
from app.modules.users.user import User
from app.modules.audit.models import AuditLog


ADMIN_ROLE = "ADMIN"
MANAGEMENT_ROLE = "MANAGEMENT"
EMPLOYEE_ROLE = "EMPLOYEE"
TRAINER_COORDINATOR_ROLE = "TRAINER_COORDINATOR"
TRAINER_ROLE = "TRAINER"

VALID_DASHBOARD_ROLES = {
    ADMIN_ROLE,
    MANAGEMENT_ROLE,
    EMPLOYEE_ROLE,
    TRAINER_COORDINATOR_ROLE,
    TRAINER_ROLE,
}


def get_count(db: Session, model, *conditions) -> int:
    """Return a database count, optionally applying SQLAlchemy conditions."""
    query = db.query(model)
    if conditions:
        query = query.filter(*conditions)
    return int(query.count())


def get_user_role(current_user: User) -> str:
    """Return the current user's configured role name."""
    if not current_user.role:
        return ""
    return (current_user.role.name or "").strip().upper().replace("-", "_").replace(" ", "_")


def get_institution_statistics(db: Session) -> dict:
    """Organization-wide institution counts for authorized management roles."""
    return {
        "total_institutions": get_count(db, Institution),
        "total_schools": get_count(db, Institution, Institution.institution_type == "SCHOOL"),
        "total_colleges": get_count(db, Institution, Institution.institution_type == "COLLEGE"),
        "active_institutions": get_count(db, Institution, Institution.is_active.is_(True)),
        "inactive_institutions": get_count(db, Institution, Institution.is_active.is_(False)),
    }


def get_employee_institution_statistics(db: Session, current_user: User) -> dict:
    """
    Employee-scoped institution counts.

    The supplied Institution model has no assigned_employee_id. Therefore the
    only defensible association available in the current schema is institutions
    linked to leads assigned to this employee. This is explicitly named as such.
    """
    linked_institutions = (
        db.query(Lead.institution_id)
        .filter(
            Lead.assigned_employee_id == current_user.id,
            Lead.institution_id.isnot(None),
        )
        .distinct()
        .subquery()
    )
    return {
        "institutions_linked_to_assigned_leads": db.query(linked_institutions).count(),
    }


def get_lead_statistics(db: Session, current_user: User, role: str) -> dict:
    """Employees see their own assigned leads; other roles see all leads."""
    query = db.query(Lead)
    if role == EMPLOYEE_ROLE:
        query = query.filter(Lead.assigned_employee_id == current_user.id)

    total = query.count()
    converted = query.filter(Lead.lead_status == "CONVERTED").count()
    conversion_rate = int(round((converted / total) * 100)) if total else 0

    return {
        "total_leads": total,
        "new_leads": query.filter(Lead.lead_status == "NEW").count(),
        "contacted_leads": query.filter(Lead.lead_status == "CONTACTED").count(),
        "qualified_leads": query.filter(Lead.lead_status == "QUALIFIED").count(),
        "proposal_leads": query.filter(Lead.lead_status == "PROPOSAL").count(),
        "converted_leads": converted,
        "lost_leads": query.filter(Lead.lead_status == "LOST").count(),
        "conversion_rate_percent": conversion_rate,
    }


def get_collaboration_statistics(db: Session) -> dict:
    """School partnership and college engagement counts."""
    return {
        "total_school_partnerships": get_count(db, SchoolPartnership),
        "active_school_partnerships": get_count(
            db, SchoolPartnership,
            SchoolPartnership.partnership_status == "ACTIVE",
            SchoolPartnership.is_active.is_(True),
        ),
        "paused_school_partnerships": get_count(
            db, SchoolPartnership, SchoolPartnership.partnership_status == "PAUSED"
        ),
        "completed_school_partnerships": get_count(
            db, SchoolPartnership, SchoolPartnership.partnership_status == "COMPLETED"
        ),
        "total_college_engagements": get_count(db, CollegeEngagement),
        "active_college_engagements": get_count(
            db, CollegeEngagement,
            CollegeEngagement.engagement_status == "ACTIVE",
            CollegeEngagement.is_active.is_(True),
        ),
        "planned_college_engagements": get_count(
            db, CollegeEngagement, CollegeEngagement.engagement_status == "PLANNED"
        ),
        "completed_college_engagements": get_count(
            db, CollegeEngagement, CollegeEngagement.engagement_status == "COMPLETED"
        ),
    }


def get_trainer_statistics(db: Session) -> dict:
    """Trainer profile counts."""
    return {
        "total_trainers": get_count(db, Trainer),
        "active_trainers": get_count(db, Trainer, Trainer.is_active.is_(True)),
        "inactive_trainers": get_count(db, Trainer, Trainer.is_active.is_(False)),
        "internal_trainers": get_count(db, Trainer, Trainer.trainer_type == "INTERNAL"),
        "external_trainers": get_count(db, Trainer, Trainer.trainer_type == "EXTERNAL"),
        "freelance_trainers": get_count(db, Trainer, Trainer.trainer_type == "FREELANCE"),
    }


def get_training_statistics(db: Session, current_user: User, role: str) -> dict:
    """Program, batch, session and assignment statistics with trainer scoping."""
    program_query = db.query(TrainingProgram)
    batch_query = db.query(Batch)
    session_query = db.query(TrainingSession)
    assignment_query = db.query(TrainerAssignment)

    if role == TRAINER_ROLE:
        trainer = (
            db.query(Trainer)
            .filter(Trainer.user_id == current_user.id)
            .first()
        )
        if trainer:
            trainer_assignments = db.query(TrainerAssignment).filter(
                TrainerAssignment.trainer_id == trainer.id
            )
            program_ids = (
                db.query(TrainerAssignment.training_program_id)
                .filter(TrainerAssignment.trainer_id == trainer.id)
                .distinct()
                .subquery()
            )
            batch_ids = (
                db.query(TrainerAssignment.batch_id)
                .filter(
                    TrainerAssignment.trainer_id == trainer.id,
                    TrainerAssignment.batch_id.isnot(None),
                )
                .distinct()
                .subquery()
            )
            session_ids = (
                db.query(TrainerAssignment.training_session_id)
                .filter(
                    TrainerAssignment.trainer_id == trainer.id,
                    TrainerAssignment.training_session_id.isnot(None),
                )
                .distinct()
                .subquery()
            )
            program_query = program_query.filter(TrainingProgram.id.in_(program_ids))
            batch_query = batch_query.filter(Batch.id.in_(batch_ids))
            session_query = session_query.filter(
                or_(
                    TrainingSession.id.in_(session_ids),
                    TrainingSession.batch_id.in_(batch_ids),
                )
            )
            assignment_query = trainer_assignments
        else:
            program_query = program_query.filter(False)
            batch_query = batch_query.filter(False)
            session_query = session_query.filter(False)
            assignment_query = assignment_query.filter(False)

    today = date.today()
    total_programs = program_query.count()
    active_programs = program_query.filter(
        TrainingProgram.program_status == "ACTIVE",
        TrainingProgram.is_active.is_(True),
    ).count()
    completed_programs = program_query.filter(
        TrainingProgram.program_status == "COMPLETED"
    ).count()
    draft_programs = program_query.filter(
        TrainingProgram.program_status == "DRAFT"
    ).count()

    total_batches = batch_query.count()
    active_batches = batch_query.filter(Batch.batch_status == "ACTIVE").count()
    completed_batches = batch_query.filter(Batch.batch_status == "COMPLETED").count()

    total_sessions = session_query.count()
    upcoming_sessions = session_query.filter(
        TrainingSession.session_status == "SCHEDULED",
        TrainingSession.session_date >= today,
    ).count()
    ongoing_sessions = session_query.filter(
        TrainingSession.session_status == "ONGOING"
    ).count()
    completed_sessions = session_query.filter(
        TrainingSession.session_status == "COMPLETED"
    ).count()

    total_assignments = assignment_query.count()
    active_assignments = assignment_query.filter(
        TrainerAssignment.assignment_status.in_(["ASSIGNED", "IN_PROGRESS"])
    ).count()
    completed_assignments = assignment_query.filter(
        TrainerAssignment.assignment_status == "COMPLETED"
    ).count()

    return {
        "total_training_programs": total_programs,
        "active_training_programs": active_programs,
        "completed_training_programs": completed_programs,
        "draft_training_programs": draft_programs,
        "total_batches": total_batches,
        "active_batches": active_batches,
        "completed_batches": completed_batches,
        "total_training_sessions": total_sessions,
        "upcoming_training_sessions": upcoming_sessions,
        "ongoing_training_sessions": ongoing_sessions,
        "completed_training_sessions": completed_sessions,
        "total_trainer_assignments": total_assignments,
        "active_trainer_assignments": active_assignments,
        "completed_trainer_assignments": completed_assignments,
    }


def get_follow_up_statistics(db: Session, current_user: User, role: str) -> dict:
    """Calculate follow-up totals, scoped to assigned employee records."""
    query = db.query(FollowUp)
    if role == EMPLOYEE_ROLE:
        query = query.filter(FollowUp.assigned_user_id == current_user.id)

    now = datetime.now(timezone.utc)
    today_start = datetime.combine(date.today(), time.min, tzinfo=timezone.utc)

    pending = query.filter(FollowUp.follow_up_status == "SCHEDULED").count()
    completed = query.filter(FollowUp.follow_up_status == "COMPLETED").count()
    cancelled = query.filter(FollowUp.follow_up_status == "CANCELLED").count()
    upcoming = query.filter(
        FollowUp.follow_up_status == "SCHEDULED",
        FollowUp.next_follow_up_date.isnot(None),
        FollowUp.next_follow_up_date >= today_start,
    ).count()
    overdue = query.filter(
        FollowUp.follow_up_status == "SCHEDULED",
        FollowUp.next_follow_up_date.isnot(None),
        FollowUp.next_follow_up_date < now,
    ).count()

    return {
        "pending_follow_ups": pending,
        "completed_follow_ups": completed,
        "cancelled_follow_ups": cancelled,
        "upcoming_follow_ups": upcoming,
        "overdue_follow_ups": overdue,
    }


def get_user_statistics(db: Session) -> dict:
    """Organization-wide user counts, intended for Admin."""
    return {
        "total_users": get_count(db, User),
        "active_users": get_count(db, User, User.is_active.is_(True)),
        "inactive_users": get_count(db, User, User.is_active.is_(False)),
    }


def get_trainer_coordinator_statistics(db: Session) -> dict:
    """
    Availability and workload indicators supported by current schema.

    Unavailable weekly slots are not equivalent to leave records. The schema
    contains no leave table, so this function does not label them as leave.
    """
    active_trainers = db.query(Trainer).filter(Trainer.is_active.is_(True))
    trainers_with_available_slots = (
        db.query(distinct(TrainerAvailability.trainer_id))
        .join(Trainer, Trainer.id == TrainerAvailability.trainer_id)
        .filter(
            Trainer.is_active.is_(True),
            TrainerAvailability.is_available.is_(True),
        )
        .count()
    )
    trainers_with_unavailable_slots = (
        db.query(distinct(TrainerAvailability.trainer_id))
        .join(Trainer, Trainer.id == TrainerAvailability.trainer_id)
        .filter(
            Trainer.is_active.is_(True),
            TrainerAvailability.is_available.is_(False),
        )
        .count()
    )
    trainers_with_active_assignments = (
        db.query(distinct(TrainerAssignment.trainer_id))
        .join(Trainer, Trainer.id == TrainerAssignment.trainer_id)
        .filter(
            Trainer.is_active.is_(True),
            TrainerAssignment.assignment_status.in_(["ASSIGNED", "IN_PROGRESS"]),
        )
        .count()
    )
    pending_assignments = get_count(
        db, TrainerAssignment, TrainerAssignment.assignment_status == "ASSIGNED"
    )

    return {
        "active_trainers": active_trainers.count(),
        "trainers_with_available_slots": trainers_with_available_slots,
        "trainers_with_unavailable_slots": trainers_with_unavailable_slots,
        "trainers_with_active_assignments": trainers_with_active_assignments,
        "pending_trainer_assignments": pending_assignments,
        "total_availability_slots": get_count(db, TrainerAvailability),
    }


def get_management_statistics(db: Session, current_user: User) -> dict:
    """Additional business indicators for the Management dashboard."""
    leads = get_lead_statistics(db, current_user, MANAGEMENT_ROLE)
    trainers = get_trainer_statistics(db)
    training = get_training_statistics(db, current_user, MANAGEMENT_ROLE)

    active_trainers = trainers["active_trainers"]
    trainers_assigned = (
        db.query(distinct(TrainerAssignment.trainer_id))
        .join(Trainer, Trainer.id == TrainerAssignment.trainer_id)
        .filter(
            Trainer.is_active.is_(True),
            TrainerAssignment.assignment_status.in_(["ASSIGNED", "IN_PROGRESS"]),
        )
        .count()
    )
    utilization = (
        int(round((trainers_assigned / active_trainers) * 100))
        if active_trainers
        else 0
    )

    return {
        "lead_conversion_rate_percent": leads["conversion_rate_percent"],
        "active_trainers_with_assignments": trainers_assigned,
        "active_trainer_assignment_utilization_percent": utilization,
        "upcoming_training_sessions": training["upcoming_training_sessions"],
        "ongoing_training_sessions": training["ongoing_training_sessions"],
        "completed_training_programs": training["completed_training_programs"],
    }


def get_recent_activities(
    db: Session,
    current_user: User,
    role: str,
    limit: int = 6,
) -> list[dict]:
    """Return recent audit events permitted for the current role."""
    query = db.query(AuditLog).options(joinedload(AuditLog.actor))
    if role not in {ADMIN_ROLE, MANAGEMENT_ROLE}:
        query = query.filter(AuditLog.actor_id == current_user.id)

    records = (
        query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": record.id,
            "action": record.action,
            "module_name": record.module_name,
            "entity_type": record.entity_type,
            "entity_id": record.entity_id,
            "description": record.description,
            "actor_name": record.actor.full_name if record.actor else None,
            "created_at": record.created_at,
        }
        for record in records
    ]


def get_upcoming_follow_up_records(
    db: Session,
    current_user: User,
    role: str,
    limit: int = 6,
) -> list[dict]:
    """Return scheduled follow-ups visible to the authenticated role."""
    if role == TRAINER_ROLE:
        return []

    query = db.query(FollowUp).options(
        joinedload(FollowUp.institution),
        joinedload(FollowUp.contact),
        joinedload(FollowUp.assigned_user),
    ).filter(
        FollowUp.follow_up_status == "SCHEDULED",
        FollowUp.next_follow_up_date.isnot(None),
        FollowUp.next_follow_up_date >= datetime.now(timezone.utc),
    )

    if role == EMPLOYEE_ROLE:
        query = query.filter(FollowUp.assigned_user_id == current_user.id)

    records = (
        query.order_by(FollowUp.next_follow_up_date.asc(), FollowUp.id.asc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": record.id,
            "lead_id": record.lead_id,
            "institution_id": record.institution_id,
            "institution_name": record.institution.name if record.institution else None,
            "contact_name": record.contact.full_name if record.contact else None,
            "assigned_user_name": (
                record.assigned_user.full_name if record.assigned_user else None
            ),
            "interaction_type": record.interaction_type,
            "next_follow_up_date": record.next_follow_up_date,
            "notes": record.notes,
        }
        for record in records
    ]


def get_dashboard_summary(db: Session, current_user: User) -> dict:
    """Build a role-scoped dashboard response using live PostgreSQL data."""
    role = get_user_role(current_user)

    if role not in VALID_DASHBOARD_ROLES:
        return {
            "role": role,
            "user_id": current_user.id,
            "user_name": current_user.full_name,
            "message": "No dashboard permissions configured.",
            "statistics": {},
            "recent_activities": [],
            "upcoming_follow_ups": [],
        }

    statistics = {}

    if role == ADMIN_ROLE:
        statistics["institutions"] = get_institution_statistics(db)
        statistics["leads"] = get_lead_statistics(db, current_user, role)
        statistics["collaborations"] = get_collaboration_statistics(db)
        statistics["trainers"] = get_trainer_statistics(db)
        statistics["training"] = get_training_statistics(db, current_user, role)
        statistics["follow_ups"] = get_follow_up_statistics(db, current_user, role)
        statistics["users"] = get_user_statistics(db)

    elif role == MANAGEMENT_ROLE:
        statistics["institutions"] = get_institution_statistics(db)
        statistics["leads"] = get_lead_statistics(db, current_user, role)
        statistics["collaborations"] = get_collaboration_statistics(db)
        statistics["trainers"] = get_trainer_statistics(db)
        statistics["training"] = get_training_statistics(db, current_user, role)
        statistics["follow_ups"] = get_follow_up_statistics(db, current_user, role)
        statistics["management"] = get_management_statistics(db, current_user)

    elif role == EMPLOYEE_ROLE:
        statistics["institutions"] = get_employee_institution_statistics(db, current_user)
        statistics["leads"] = get_lead_statistics(db, current_user, role)
        statistics["follow_ups"] = get_follow_up_statistics(db, current_user, role)

    elif role == TRAINER_COORDINATOR_ROLE:
        statistics["institutions"] = get_institution_statistics(db)
        statistics["collaborations"] = get_collaboration_statistics(db)
        statistics["trainers"] = get_trainer_statistics(db)
        statistics["training"] = get_training_statistics(db, current_user, role)
        statistics["trainer_coordination"] = get_trainer_coordinator_statistics(db)

    elif role == TRAINER_ROLE:
        statistics["training"] = get_training_statistics(db, current_user, role)

    return {
        "role": role,
        "user_id": current_user.id,
        "user_name": current_user.full_name,
        "statistics": statistics,
        "recent_activities": get_recent_activities(db, current_user, role),
        "upcoming_follow_ups": get_upcoming_follow_up_records(db, current_user, role),
    }
