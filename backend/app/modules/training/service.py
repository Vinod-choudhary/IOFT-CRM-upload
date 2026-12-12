from datetime import date, datetime, time, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import and_, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.training.training_program import TrainingProgram
from app.modules.training.batch import Batch
from app.modules.training.training_session import TrainingSession
from app.modules.training.trainer_assignment import TrainerAssignment

from app.modules.trainers.trainer import Trainer
from app.modules.trainers.trainer_availability import TrainerAvailability
from app.modules.institutions.institution import Institution
from app.modules.users.user import User


# ============================================================
# CONSTANTS
# ============================================================

PROGRAM_STATUSES = {
    "DRAFT": {"ACTIVE", "CANCELLED"},
    "ACTIVE": {"COMPLETED", "CANCELLED"},
    "COMPLETED": set(),
    "CANCELLED": set(),
}

ASSIGNMENT_STATUSES = {
    "ASSIGNED": {"IN_PROGRESS", "COMPLETED", "CANCELLED"},
    "IN_PROGRESS": {"COMPLETED", "CANCELLED"},
    "COMPLETED": set(),
    "CANCELLED": set(),
}


# ============================================================
# COMMON HELPERS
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
            status_code=status.HTTP_409_CONFLICT,
            detail="The record conflicts with existing database data.",
        )


def get_or_404(db: Session, model, record_id: int, label: str):
    record = db.query(model).filter(model.id == record_id).first()

    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{label} not found.",
        )

    return record


def validate_date_range(start_date, end_date, label):
    if end_date is not None and end_date < start_date:
        raise HTTPException(
            status_code=400,
            detail=f"{label} end date cannot be earlier than start date.",
        )


def _trainer_user(current_user: User | None) -> bool:
    return (
        current_user is not None
        and str(
            getattr(getattr(current_user, "role", None), "name", "") or ""
        ).upper() == "TRAINER"
    )


def _trainer_profile_id(db: Session, current_user: User) -> int | None:
    return db.query(Trainer.id).filter(
        Trainer.user_id == current_user.id
    ).scalar()


def _scope_program_query(db: Session, query, current_user: User | None):
    if not _trainer_user(current_user):
        return query
    trainer_id = _trainer_profile_id(db, current_user)
    if trainer_id is None:
        return query.filter(False)
    program_ids = db.query(
        TrainerAssignment.training_program_id
    ).filter(TrainerAssignment.trainer_id == trainer_id).distinct()
    return query.filter(TrainingProgram.id.in_(program_ids))


def _scope_batch_query(db: Session, query, current_user: User | None):
    if not _trainer_user(current_user):
        return query
    trainer_id = _trainer_profile_id(db, current_user)
    if trainer_id is None:
        return query.filter(False)
    assigned_batch_ids = db.query(TrainerAssignment.batch_id).filter(
        TrainerAssignment.trainer_id == trainer_id,
        TrainerAssignment.batch_id.isnot(None),
    )
    assigned_session_batch_ids = (
        db.query(TrainingSession.batch_id)
        .join(
            TrainerAssignment,
            TrainerAssignment.training_session_id == TrainingSession.id,
        )
        .filter(TrainerAssignment.trainer_id == trainer_id)
    )
    return query.filter(
        or_(
            Batch.id.in_(assigned_batch_ids),
            Batch.id.in_(assigned_session_batch_ids),
        )
    )


def _scope_session_query(db: Session, query, current_user: User | None):
    if not _trainer_user(current_user):
        return query
    trainer_id = _trainer_profile_id(db, current_user)
    if trainer_id is None:
        return query.filter(False)
    assigned_session_ids = db.query(
        TrainerAssignment.training_session_id
    ).filter(
        TrainerAssignment.trainer_id == trainer_id,
        TrainerAssignment.training_session_id.isnot(None),
    )
    assigned_batch_ids = db.query(TrainerAssignment.batch_id).filter(
        TrainerAssignment.trainer_id == trainer_id,
        TrainerAssignment.batch_id.isnot(None),
    )
    return query.filter(
        or_(
            TrainingSession.id.in_(assigned_session_ids),
            TrainingSession.batch_id.in_(assigned_batch_ids),
        )
    )


# ============================================================
# TRAINING PROGRAM SERVICES
# ============================================================

def create_program(db: Session, data, current_user: User):
    if db.query(TrainingProgram).filter(
        TrainingProgram.program_code == data.program_code
    ).first():
        raise HTTPException(409, "Program code already exists.")

    if data.institution_id is not None:
        institution = get_or_404(
            db, Institution, data.institution_id, "Institution"
        )

        if not institution.is_active:
            raise HTTPException(400, "Institution is inactive.")

    validate_date_range(
        data.start_date or date.min,
        data.end_date,
        "Program",
    )

    program = TrainingProgram(
        **data.model_dump(),
        created_by_id=current_user.id,
        is_active=True,
    )

    return save_record(db, program)


def list_programs(
    db: Session,
    filters,
    skip=0,
    limit=100,
    current_user: User | None = None,
):
    query = _scope_program_query(db, db.query(TrainingProgram), current_user)

    if filters.program_status:
        query = query.filter(
            TrainingProgram.program_status == filters.program_status
        )

    if filters.institution_id:
        query = query.filter(
            TrainingProgram.institution_id == filters.institution_id
        )

    if filters.program_category:
        query = query.filter(
            TrainingProgram.program_category.ilike(
                f"%{filters.program_category}%"
            )
        )

    if filters.is_active is not None:
        query = query.filter(
            TrainingProgram.is_active == filters.is_active
        )

    if filters.start_date_from:
        query = query.filter(
            TrainingProgram.start_date >= filters.start_date_from
        )

    if filters.start_date_to:
        query = query.filter(
            TrainingProgram.start_date <= filters.start_date_to
        )

    total = query.count()

    programs = (
        query.order_by(TrainingProgram.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    return total, programs


def get_program(
    db: Session,
    program_id: int,
    current_user: User | None = None,
):
    program = _scope_program_query(
        db,
        db.query(TrainingProgram),
        current_user,
    ).filter(TrainingProgram.id == program_id).first()
    if program is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Training program not found.",
        )
    return program


def update_program(db: Session, program_id: int, data):
    program = get_program(db, program_id)

    if program.program_status in {"COMPLETED", "CANCELLED"}:
        raise HTTPException(
            400,
            "Completed or cancelled programs cannot be edited.",
        )

    updates = data.model_dump(exclude_unset=True)

    if "program_code" in updates:
        existing = db.query(TrainingProgram).filter(
            TrainingProgram.program_code == updates["program_code"],
            TrainingProgram.id != program_id,
        ).first()

        if existing:
            raise HTTPException(409, "Program code already exists.")

    institution_id = updates.get(
        "institution_id", program.institution_id
    )

    if institution_id is not None:
        institution = get_or_404(
            db, Institution, institution_id, "Institution"
        )

        if not institution.is_active:
            raise HTTPException(400, "Institution is inactive.")

    start_date = updates.get("start_date", program.start_date)
    end_date = updates.get("end_date", program.end_date)

    if start_date is not None:
        validate_date_range(start_date, end_date, "Program")

    for key, value in updates.items():
        setattr(program, key, value)

    return save_record(db, program)


def update_program_status(db: Session, program_id: int, new_status: str):
    program = get_program(db, program_id)

    if new_status != program.program_status:
        allowed = PROGRAM_STATUSES.get(program.program_status, set())

        if new_status not in allowed:
            raise HTTPException(
                400,
                f"Cannot change program status from "
                f"{program.program_status} to {new_status}.",
            )

    program.program_status = new_status
    return save_record(db, program)


def update_program_active_status(
    db: Session,
    program_id: int,
    is_active: bool,
):
    program = get_program(db, program_id)

    if not is_active:
        active_batches = db.query(Batch).filter(
            Batch.training_program_id == program_id,
            Batch.batch_status.in_(["PLANNED", "ACTIVE"]),
        ).count()

        if active_batches:
            raise HTTPException(
                400,
                "Complete or cancel active batches before deactivating "
                "this program.",
            )

    program.is_active = is_active
    return save_record(db, program)


# ============================================================
# BATCH SERVICES
# ============================================================

def validate_batch_program(db: Session, program_id: int):
    program = get_program(db, program_id)

    if not program.is_active or program.program_status in {
        "COMPLETED", "CANCELLED"
    }:
        raise HTTPException(
            400,
            "Cannot add or modify batches under an inactive or "
            "closed program.",
        )

    return program


def validate_batch_dates(program, start_date, end_date):
    validate_date_range(start_date, end_date, "Batch")

    if program.start_date and start_date < program.start_date:
        raise HTTPException(
            400,
            "Batch cannot start before the training program.",
        )

    if program.end_date and (
        end_date is None or end_date > program.end_date
    ):
        raise HTTPException(
            400,
            "Batch dates must remain within the program dates.",
        )


def create_batch(db: Session, data):
    program = validate_batch_program(
        db, data.training_program_id
    )

    validate_batch_dates(
        program, data.start_date, data.end_date
    )

    if db.query(Batch).filter(
        Batch.batch_code == data.batch_code
    ).first():
        raise HTTPException(409, "Batch code already exists.")

    batch = Batch(**data.model_dump())

    return save_record(db, batch)


def list_batches(
    db: Session,
    filters,
    skip=0,
    limit=100,
    current_user: User | None = None,
):
    query = _scope_batch_query(db, db.query(Batch), current_user)

    if filters.training_program_id:
        query = query.filter(
            Batch.training_program_id == filters.training_program_id
        )

    if filters.batch_status:
        query = query.filter(
            Batch.batch_status == filters.batch_status
        )

    if filters.start_date_from:
        query = query.filter(
            Batch.start_date >= filters.start_date_from
        )

    if filters.start_date_to:
        query = query.filter(
            Batch.start_date <= filters.start_date_to
        )

    if filters.location:
        query = query.filter(
            Batch.location.ilike(f"%{filters.location}%")
        )

    total = query.count()

    batches = (
        query.order_by(Batch.start_date.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    return total, batches


def get_batch(
    db: Session,
    batch_id: int,
    current_user: User | None = None,
):
    batch = _scope_batch_query(
        db,
        db.query(Batch),
        current_user,
    ).filter(Batch.id == batch_id).first()
    if batch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Batch not found.",
        )
    return batch


def update_batch(db: Session, batch_id: int, data):
    batch = get_batch(db, batch_id)

    if batch.batch_status in {"COMPLETED", "CANCELLED"}:
        raise HTTPException(
            400,
            "Completed or cancelled batches cannot be edited.",
        )

    updates = data.model_dump(exclude_unset=True)

    program_id = updates.get(
        "training_program_id", batch.training_program_id
    )

    program = validate_batch_program(db, program_id)

    start_date = updates.get("start_date", batch.start_date)
    end_date = updates.get("end_date", batch.end_date)

    validate_batch_dates(program, start_date, end_date)

    if "batch_code" in updates:
        duplicate = db.query(Batch).filter(
            Batch.batch_code == updates["batch_code"],
            Batch.id != batch_id,
        ).first()

        if duplicate:
            raise HTTPException(409, "Batch code already exists.")

    for key, value in updates.items():
        setattr(batch, key, value)

    return save_record(db, batch)


def update_batch_status(db: Session, batch_id: int, new_status: str):
    batch = get_batch(db, batch_id)

    program = get_program(db, batch.training_program_id)

    if new_status == "ACTIVE":
        if not program.is_active or program.program_status != "ACTIVE":
            raise HTTPException(
                400,
                "Only active training programs can have active batches.",
            )

    batch.batch_status = new_status
    return save_record(db, batch)


# ============================================================
# TRAINING SESSION SERVICES
# ============================================================

def validate_session_batch(db: Session, batch_id: int):
    batch = get_batch(db, batch_id)

    if batch.batch_status in {"COMPLETED", "CANCELLED"}:
        raise HTTPException(
            400,
            "Cannot add sessions to a completed or cancelled batch.",
        )

    return batch


def validate_session_dates(batch, session_date):
    if session_date < batch.start_date:
        raise HTTPException(
            400,
            "Session cannot be before the batch start date.",
        )

    if batch.end_date and session_date > batch.end_date:
        raise HTTPException(
            400,
            "Session cannot be after the batch end date.",
        )


def check_session_overlap(
    db: Session,
    batch_id: int,
    session_date: date,
    start_time: time,
    end_time: time,
    exclude_id=None,
):
    query = db.query(TrainingSession).filter(
        TrainingSession.batch_id == batch_id,
        TrainingSession.session_date == session_date,
        TrainingSession.session_status != "CANCELLED",
        TrainingSession.start_time < end_time,
        TrainingSession.end_time > start_time,
    )

    if exclude_id is not None:
        query = query.filter(TrainingSession.id != exclude_id)

    if query.first():
        raise HTTPException(
            409,
            "This session overlaps another session in the same batch.",
        )


def create_session(db: Session, data):
    batch = validate_session_batch(db, data.batch_id)

    validate_session_dates(batch, data.session_date)

    check_session_overlap(
        db,
        data.batch_id,
        data.session_date,
        data.start_time,
        data.end_time,
    )

    session = TrainingSession(**data.model_dump())

    return save_record(db, session)


def list_sessions(
    db: Session,
    filters,
    skip=0,
    limit=100,
    current_user: User | None = None,
):
    query = _scope_session_query(
        db,
        db.query(TrainingSession),
        current_user,
    )

    if filters.batch_id:
        query = query.filter(
            TrainingSession.batch_id == filters.batch_id
        )

    if filters.session_status:
        query = query.filter(
            TrainingSession.session_status == filters.session_status
        )

    if filters.session_date_from:
        query = query.filter(
            TrainingSession.session_date >= filters.session_date_from
        )

    if filters.session_date_to:
        query = query.filter(
            TrainingSession.session_date <= filters.session_date_to
        )

    if filters.location:
        query = query.filter(
            TrainingSession.location.ilike(f"%{filters.location}%")
        )

    total = query.count()

    sessions = (
        query.order_by(
            TrainingSession.session_date.desc(),
            TrainingSession.start_time,
        )
        .offset(skip)
        .limit(limit)
        .all()
    )

    return total, sessions


def get_session(
    db: Session,
    session_id: int,
    current_user: User | None = None,
):
    session = _scope_session_query(
        db,
        db.query(TrainingSession),
        current_user,
    ).filter(TrainingSession.id == session_id).first()
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Training session not found.",
        )
    return session


def update_session(db: Session, session_id: int, data):
    session = get_session(db, session_id)

    if session.session_status in {"COMPLETED", "CANCELLED"}:
        raise HTTPException(
            400,
            "Completed or cancelled sessions cannot be edited.",
        )

    updates = data.model_dump(exclude_unset=True)

    batch_id = updates.get("batch_id", session.batch_id)
    session_date = updates.get("session_date", session.session_date)
    start_time = updates.get("start_time", session.start_time)
    end_time = updates.get("end_time", session.end_time)

    batch = validate_session_batch(db, batch_id)

    validate_session_dates(batch, session_date)

    if end_time <= start_time:
        raise HTTPException(400, "Session end time must be later than start time.")

    duration = updates.get(
        "duration_minutes", session.duration_minutes
    )

    expected_duration = int(
        (
            datetime.combine(date.min, end_time)
            - datetime.combine(date.min, start_time)
        ).total_seconds() / 60
    )

    if duration != expected_duration:
        raise HTTPException(
            400,
            "Session duration must match its start and end times.",
        )

    check_session_overlap(
        db,
        batch_id,
        session_date,
        start_time,
        end_time,
        exclude_id=session_id,
    )

    for key, value in updates.items():
        setattr(session, key, value)

    return save_record(db, session)


def update_session_status(
    db: Session,
    session_id: int,
    new_status: str,
):
    session = get_session(db, session_id)

    if session.session_status in {"COMPLETED", "CANCELLED"}:
        if new_status != session.session_status:
            raise HTTPException(
                400,
                "A completed or cancelled session cannot be reopened.",
            )

    session.session_status = new_status
    return save_record(db, session)


# ============================================================
# TRAINER ASSIGNMENT SERVICES
# ============================================================

def validate_trainer_session_availability(
    db: Session,
    trainer_id: int,
    sessions: list[TrainingSession],
) -> None:
    sessions_to_check = [
        session
        for session in sessions
        if session.session_status in {"SCHEDULED", "ONGOING"}
    ]
    if not sessions_to_check:
        return

    availability = db.query(TrainerAvailability).filter(
        TrainerAvailability.trainer_id == trainer_id
    ).all()
    if not availability:
        return

    for session in sessions_to_check:
        day_slots = [
            slot
            for slot in availability
            if slot.day_of_week == session.session_date.strftime("%A").upper()
        ]
        if any(
            not slot.is_available
            and slot.start_time < session.end_time
            and slot.end_time > session.start_time
            for slot in day_slots
        ):
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Trainer is marked unavailable during "
                    f"'{session.session_title}'."
                ),
            )

        if not any(
            slot.is_available
            and slot.start_time <= session.start_time
            and slot.end_time >= session.end_time
            for slot in day_slots
        ):
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Trainer is not available during "
                    f"'{session.session_title}'."
                ),
            )


def validate_assignment_relationships(
    db: Session,
    trainer_id: int,
    program_id: int,
    batch_id,
    session_id,
    start_date: date,
    end_date,
):
    trainer = get_or_404(db, Trainer, trainer_id, "Trainer")

    if not trainer.is_active:
        raise HTTPException(400, "Trainer is inactive.")

    program = validate_batch_program(db, program_id)

    validate_date_range(start_date, end_date, "Assignment")

    if program.start_date and start_date < program.start_date:
        raise HTTPException(
            400,
            "Assignment cannot start before the program.",
        )

    if program.end_date and (
        end_date is None or end_date > program.end_date
    ):
        raise HTTPException(
            400,
            "Assignment must remain within the program dates.",
        )

    batch = None
    session = None

    if batch_id is not None:
        batch = get_batch(db, batch_id)

        if batch.training_program_id != program_id:
            raise HTTPException(
                400,
                "The selected batch does not belong to this program.",
            )

        if batch.batch_status in {"COMPLETED", "CANCELLED"}:
            raise HTTPException(
                400,
                "Cannot assign trainers to a completed or cancelled batch.",
            )

        if start_date < batch.start_date:
            raise HTTPException(
                400,
                "Assignment cannot start before the batch.",
            )

        if batch.end_date and (
            end_date is None or end_date > batch.end_date
        ):
            raise HTTPException(
                400,
                "Assignment must remain within the batch dates.",
            )

    if session_id is not None:
        if batch_id is None:
            raise HTTPException(
                400,
                "A batch is required when assigning a specific session.",
            )

        session = get_session(db, session_id)

        if session.batch_id != batch_id:
            raise HTTPException(
                400,
                "The selected session does not belong to this batch.",
            )

        if session.session_status == "CANCELLED":
            raise HTTPException(
                400,
                "Cannot assign a trainer to a cancelled session.",
            )

        if not start_date <= session.session_date:
            raise HTTPException(
                400,
                "Assignment starts after the selected session.",
            )

        if end_date and session.session_date > end_date:
            raise HTTPException(
                400,
                "Selected session falls outside assignment dates.",
            )

    sessions_to_check = [session] if session is not None else []
    if batch is not None and session is None:
        sessions_to_check = db.query(TrainingSession).filter(
            TrainingSession.batch_id == batch.id,
            TrainingSession.session_date >= start_date,
            TrainingSession.session_date <= (end_date or date.max),
            TrainingSession.session_status.in_(("SCHEDULED", "ONGOING")),
        ).all()

    validate_trainer_session_availability(
        db,
        trainer_id,
        sessions_to_check,
    )

    return trainer, program, batch, session


def check_assignment_conflict(
    db: Session,
    trainer_id: int,
    start_date: date,
    end_date,
    training_session_id=None,
    exclude_id=None,
):
    query = db.query(TrainerAssignment).filter(
        TrainerAssignment.trainer_id == trainer_id,
        TrainerAssignment.assignment_status.in_(
            ["ASSIGNED", "IN_PROGRESS"]
        ),
        TrainerAssignment.start_date <= (
            end_date or date.max
        ),
        or_(
            TrainerAssignment.end_date.is_(None),
            TrainerAssignment.end_date >= start_date,
        ),
    )

    if exclude_id is not None:
        query = query.filter(TrainerAssignment.id != exclude_id)

    existing_assignments = query.all()

    if training_session_id is not None:
        new_session = get_session(
            db, training_session_id
        )

        new_start = datetime.combine(
            new_session.session_date,
            new_session.start_time,
        )
        new_end = datetime.combine(
            new_session.session_date,
            new_session.end_time,
        )

        for assignment in existing_assignments:
            if assignment.training_session_id is None:
                raise HTTPException(
                    409,
                    "Trainer already has a date-range assignment "
                    "covering this session.",
                )

            existing_session = get_session(
                db, assignment.training_session_id
            )

            existing_start = datetime.combine(
                existing_session.session_date,
                existing_session.start_time,
            )
            existing_end = datetime.combine(
                existing_session.session_date,
                existing_session.end_time,
            )

            if new_start < existing_end and new_end > existing_start:
                raise HTTPException(
                    409,
                    "Trainer already has an overlapping session assignment.",
                )

    else:
        if existing_assignments:
            raise HTTPException(
                409,
                "Trainer already has an assignment during this date range.",
            )


def create_assignment(db: Session, data, current_user: User):
    validate_assignment_relationships(
        db,
        data.trainer_id,
        data.training_program_id,
        data.batch_id,
        data.training_session_id,
        data.start_date,
        data.end_date,
    )

    check_assignment_conflict(
        db,
        data.trainer_id,
        data.start_date,
        data.end_date,
        data.training_session_id,
    )

    assignment = TrainerAssignment(
        **data.model_dump(),
        created_by_id=current_user.id,
    )

    return save_record(db, assignment)


def get_trainer_assignment_scope(db: Session, query, current_user: User | None):
    """Restrict TRAINER accounts to assignments linked to their trainer profile."""
    if current_user is None:
        return query

    role_name = getattr(getattr(current_user, "role", None), "name", "")
    if str(role_name).upper() != "TRAINER":
        return query

    trainer = db.query(Trainer.id).filter(
        Trainer.user_id == current_user.id
    ).scalar_subquery()

    return query.filter(TrainerAssignment.trainer_id == trainer)


def list_assignments(
    db: Session,
    filters,
    skip=0,
    limit=100,
    current_user: User | None = None,
):
    query = db.query(TrainerAssignment)
    query = get_trainer_assignment_scope(db, query, current_user)

    if filters.trainer_id:
        query = query.filter(
            TrainerAssignment.trainer_id == filters.trainer_id
        )

    if filters.training_program_id:
        query = query.filter(
            TrainerAssignment.training_program_id == filters.training_program_id
        )

    if filters.batch_id:
        query = query.filter(TrainerAssignment.batch_id == filters.batch_id)

    if filters.training_session_id:
        query = query.filter(
            TrainerAssignment.training_session_id == filters.training_session_id
        )

    if filters.assignment_status:
        query = query.filter(
            TrainerAssignment.assignment_status == filters.assignment_status
        )

    if filters.start_date_from:
        query = query.filter(
            TrainerAssignment.start_date >= filters.start_date_from
        )

    if filters.start_date_to:
        query = query.filter(
            TrainerAssignment.start_date <= filters.start_date_to
        )

    total = query.count()
    assignments = (
        query.order_by(TrainerAssignment.start_date.desc(), TrainerAssignment.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return total, assignments


def get_assignment(
    db: Session,
    assignment_id: int,
    current_user: User | None = None,
):
    query = db.query(TrainerAssignment).filter(
        TrainerAssignment.id == assignment_id
    )
    query = get_trainer_assignment_scope(db, query, current_user)
    assignment = query.first()
    if assignment is None:
        # Return 404 for out-of-scope records to avoid exposing their existence.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trainer assignment not found.",
        )
    return assignment


def update_assignment(db: Session, assignment_id: int, data):
    assignment = get_assignment(db, assignment_id)

    if assignment.assignment_status in {"COMPLETED", "CANCELLED"}:
        raise HTTPException(
            400,
            "Completed or cancelled assignments cannot be edited.",
        )

    updates = data.model_dump(exclude_unset=True)

    trainer_id = updates.get("trainer_id", assignment.trainer_id)
    program_id = updates.get(
        "training_program_id", assignment.training_program_id
    )
    batch_id = updates.get("batch_id", assignment.batch_id)
    session_id = updates.get(
        "training_session_id", assignment.training_session_id
    )
    start_date = updates.get("start_date", assignment.start_date)
    end_date = updates.get("end_date", assignment.end_date)

    validate_assignment_relationships(
        db,
        trainer_id,
        program_id,
        batch_id,
        session_id,
        start_date,
        end_date,
    )

    check_assignment_conflict(
        db,
        trainer_id,
        start_date,
        end_date,
        session_id,
        exclude_id=assignment_id,
    )

    for key, value in updates.items():
        setattr(assignment, key, value)

    return save_record(db, assignment)


def update_assignment_status(
    db: Session,
    assignment_id: int,
    new_status: str,
):
    assignment = get_assignment(db, assignment_id)

    if new_status != assignment.assignment_status:
        allowed = ASSIGNMENT_STATUSES.get(
            assignment.assignment_status, set()
        )

        if new_status not in allowed:
            raise HTTPException(
                400,
                f"Cannot change assignment status from "
                f"{assignment.assignment_status} to {new_status}.",
            )

    assignment.assignment_status = new_status
    return save_record(db, assignment)