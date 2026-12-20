from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.core.dependencies import get_current_user, require_roles

from app.modules.users.user import User

from app.modules.training import service

from app.modules.training.program_schemas import (
    TrainingProgramCreate,
    TrainingProgramUpdate,
    TrainingProgramStatusUpdate,
    TrainingProgramActiveStatusUpdate,
    TrainingProgramResponse,
    TrainingProgramListResponse,
    TrainingProgramFilter,
)

from app.modules.training.batch_schemas import (
    BatchCreate,
    BatchUpdate,
    BatchStatusUpdate,
    BatchResponse,
    BatchListResponse,
    BatchFilter,
)

from app.modules.training.session_schemas import (
    TrainingSessionCreate,
    TrainingSessionUpdate,
    TrainingSessionStatusUpdate,
    TrainingSessionResponse,
    TrainingSessionListResponse,
    TrainingSessionFilter,
)

from app.modules.training.attendance_schemas import (
    TrainingAttendanceUpsert,
    TrainingAttendanceResponse,
    BatchAttendanceSummary,
)

from app.modules.training.assignment_schemas import (
    TrainerAssignmentCreate,
    TrainerAssignmentUpdate,
    TrainerAssignmentStatusUpdate,
    TrainerAssignmentResponse,
    TrainerAssignmentListResponse,
    TrainerAssignmentFilter,
    TrainerAssignmentConfirmationUpdate,
)


router = APIRouter(
    prefix="/training",
    tags=["Training Management"],
)


# ============================================================
# ROLE PERMISSIONS
# ============================================================

READ_ROLES = (
    "ADMIN",
    "REGIONAL_MANAGER",
    "MANAGEMENT",
    "EMPLOYEE",
    "INSTITUTIONAL_COORDINATOR",
    "TRAINER_COORDINATOR",
    "TRAINER",
)

WRITE_ROLES = (
    "ADMIN",
    "MANAGEMENT",
    "TRAINER_COORDINATOR",
)


# ============================================================
# TRAINING PROGRAM ROUTES
# ============================================================

@router.post(
    "/programs",
    response_model=TrainingProgramResponse,
    status_code=201,
)
def create_training_program(
    data: TrainingProgramCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.create_program(db, data, current_user)


@router.get(
    "/programs",
    response_model=TrainingProgramListResponse,
)
def get_training_programs(
    program_status: str | None = None,
    institution_id: int | None = Query(default=None, gt=0),
    program_category: str | None = None,
    is_active: bool | None = None,
    start_date_from=None,
    start_date_to=None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*READ_ROLES)),
):
    filters = TrainingProgramFilter(
        program_status=program_status,
        institution_id=institution_id,
        program_category=program_category,
        is_active=is_active,
        start_date_from=start_date_from,
        start_date_to=start_date_to,
    )

    total, programs = service.list_programs(
        db, filters, skip, limit, current_user
    )

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "programs": programs,
    }


@router.get(
    "/programs/{program_id}",
    response_model=TrainingProgramResponse,
)
def get_training_program(
    program_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*READ_ROLES)),
):
    return service.get_program(db, program_id, current_user)


@router.get("/programs/{program_id}/progress")
def get_training_program_progress(
    program_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*READ_ROLES)),
):
    return service.get_program_progress(db, program_id, current_user)


@router.put(
    "/programs/{program_id}",
    response_model=TrainingProgramResponse,
)
def update_training_program(
    program_id: int,
    data: TrainingProgramUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.update_program(db, program_id, data)


@router.patch(
    "/programs/{program_id}/status",
    response_model=TrainingProgramResponse,
)
def update_training_program_status(
    program_id: int,
    data: TrainingProgramStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.update_program_status(
        db, program_id, data.program_status
    )


@router.patch(
    "/programs/{program_id}/active-status",
    response_model=TrainingProgramResponse,
)
def update_training_program_active_status(
    program_id: int,
    data: TrainingProgramActiveStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.update_program_active_status(
        db, program_id, data.is_active
    )


# ============================================================
# BATCH ROUTES
# ============================================================

@router.post(
    "/batches",
    response_model=BatchResponse,
    status_code=201,
)
def create_training_batch(
    data: BatchCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.create_batch(db, data)


@router.get(
    "/batches",
    response_model=BatchListResponse,
)
def get_training_batches(
    program_id: int | None = Query(default=None, gt=0),
    batch_status: str | None = None,
    start_date_from=None,
    start_date_to=None,
    location: str | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*READ_ROLES)),
):
    filters = BatchFilter(
        training_program_id=program_id,
        batch_status=batch_status,
        start_date_from=start_date_from,
        start_date_to=start_date_to,
        location=location,
    )

    total, batches = service.list_batches(
        db, filters, skip, limit, current_user
    )

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "batches": batches,
    }


@router.get(
    "/batches/{batch_id}",
    response_model=BatchResponse,
)
def get_training_batch(
    batch_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*READ_ROLES)),
):
    return service.get_batch(db, batch_id, current_user)


@router.put(
    "/batches/{batch_id}",
    response_model=BatchResponse,
)
def update_training_batch(
    batch_id: int,
    data: BatchUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.update_batch(db, batch_id, data)


@router.patch(
    "/batches/{batch_id}/status",
    response_model=BatchResponse,
)
def update_training_batch_status(
    batch_id: int,
    data: BatchStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.update_batch_status(
        db, batch_id, data.batch_status
    )


# ============================================================
# TRAINING SESSION ROUTES
# ============================================================

@router.post(
    "/sessions",
    response_model=TrainingSessionResponse,
    status_code=201,
)
def create_training_session(
    data: TrainingSessionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.create_session(db, data)


@router.get(
    "/sessions",
    response_model=TrainingSessionListResponse,
)
def get_training_sessions(
    batch_id: int | None = Query(default=None, gt=0),
    session_status: str | None = None,
    session_date_from=None,
    session_date_to=None,
    location: str | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*READ_ROLES)),
):
    filters = TrainingSessionFilter(
        batch_id=batch_id,
        session_status=session_status,
        session_date_from=session_date_from,
        session_date_to=session_date_to,
        location=location,
    )

    total, sessions = service.list_sessions(
        db, filters, skip, limit, current_user
    )

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "sessions": sessions,
    }


@router.get(
    "/sessions/{session_id}",
    response_model=TrainingSessionResponse,
)
def get_training_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*READ_ROLES)),
):
    return service.get_session(db, session_id, current_user)


@router.put(
    "/sessions/{session_id}",
    response_model=TrainingSessionResponse,
)
def update_training_session(
    session_id: int,
    data: TrainingSessionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.update_session(db, session_id, data)


@router.patch(
    "/sessions/{session_id}/status",
    response_model=TrainingSessionResponse,
)
def update_training_session_status(
    session_id: int,
    data: TrainingSessionStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.update_session_status(
        db, session_id, data.session_status
    )


# ============================================================
# TRAINER ASSIGNMENT ROUTES
# ============================================================

@router.post(
    "/assignments",
    response_model=TrainerAssignmentResponse,
    status_code=201,
)
def create_trainer_assignment(
    data: TrainerAssignmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.create_assignment(db, data, current_user)


@router.get(
    "/assignments",
    response_model=TrainerAssignmentListResponse,
)
def get_trainer_assignments(
    trainer_id: int | None = Query(default=None, gt=0),
    training_program_id: int | None = Query(default=None, gt=0),
    batch_id: int | None = Query(default=None, gt=0),
    training_session_id: int | None = Query(default=None, gt=0),
    assignment_status: str | None = None,
    start_date_from=None,
    start_date_to=None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*READ_ROLES)),
):
    filters = TrainerAssignmentFilter(
        trainer_id=trainer_id,
        training_program_id=training_program_id,
        batch_id=batch_id,
        training_session_id=training_session_id,
        assignment_status=assignment_status,
        start_date_from=start_date_from,
        start_date_to=start_date_to,
    )

    total, assignments = service.list_assignments(
        db, filters, skip, limit, current_user=current_user
    )

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "assignments": assignments,
    }


@router.get(
    "/assignments/{assignment_id}",
    response_model=TrainerAssignmentResponse,
)
def get_trainer_assignment(
    assignment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*READ_ROLES)),
):
    return service.get_assignment(db, assignment_id, current_user=current_user)


@router.put(
    "/assignments/{assignment_id}",
    response_model=TrainerAssignmentResponse,
)
def update_trainer_assignment(
    assignment_id: int,
    data: TrainerAssignmentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.update_assignment(db, assignment_id, data)


@router.patch(
    "/assignments/{assignment_id}/status",
    response_model=TrainerAssignmentResponse,
)
def update_trainer_assignment_status(
    assignment_id: int,
    data: TrainerAssignmentStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    return service.update_assignment_status(
        db, assignment_id, data.assignment_status
    )

@router.patch(
    "/assignments/{assignment_id}/confirmation",
    response_model=TrainerAssignmentResponse,
)
def respond_to_trainer_assignment(
    assignment_id: int,
    data: TrainerAssignmentConfirmationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("TRAINER")),
):
    return service.respond_to_assignment(
        db, assignment_id, data, current_user
    )


@router.get(
    "/sessions/{session_id}/attendance",
    response_model=TrainingAttendanceResponse | None,
)
def get_session_attendance(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*READ_ROLES)),
):
    return service.get_session_attendance(db, session_id, current_user)


@router.put(
    "/sessions/{session_id}/attendance",
    response_model=TrainingAttendanceResponse,
)
def upsert_session_attendance(
    session_id: int,
    data: TrainingAttendanceUpsert,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "TRAINER_COORDINATOR", "TRAINER")),
):
    return service.upsert_session_attendance(db, session_id, data, current_user)


@router.get(
    "/batches/{batch_id}/attendance-summary",
    response_model=BatchAttendanceSummary,
)
def get_batch_attendance_summary(
    batch_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*READ_ROLES)),
):
    return service.get_batch_attendance_summary(db, batch_id, current_user)
