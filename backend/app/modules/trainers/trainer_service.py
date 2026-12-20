from sqlalchemy.orm import Session, joinedload, selectinload
from sqlalchemy import func, or_
from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException, status

from app.modules.trainers.trainer import Trainer
from app.modules.trainers.trainer_skill import TrainerSkill
from app.modules.trainers.trainer_availability import TrainerAvailability

from app.modules.trainers.schemas import (
    TrainerCreate,
    TrainerUpdate,
    TrainerSelfUpdate,
    TrainerFilter,
    TrainerStatusUpdate,
    TrainerResponse,
)

from app.modules.trainers.skill_schemas import (
    TrainerSkillCreate,
    TrainerSkillUpdate,
    TrainerSkillFilter,
)

from app.modules.trainers.availability_schemas import (
    TrainerAvailabilityCreate,
    TrainerAvailabilityUpdate,
    TrainerAvailabilityFilter,
)

from app.modules.users.user import User
from app.modules.users.role import Role
from app.core.security import hash_password
from app.modules.audit.service import audit_service
from app.modules.trainers.trainer_qualification import TrainerQualification
from app.modules.trainers.qualification_schemas import (
    TrainerQualificationCreate,
    TrainerQualificationUpdate,
)
from app.modules.training.trainer_assignment import TrainerAssignment
from app.modules.users.geographic_scope import UserGeographicScope


# ============================================================
# COMMON HELPERS
# ============================================================

def get_trainer_or_404(db: Session, trainer_id: int):
    trainer = (
        db.query(Trainer)
        .options(
            joinedload(Trainer.user).joinedload(User.role),
            selectinload(Trainer.skills),
            selectinload(Trainer.availability),
        )
        .filter(Trainer.id == trainer_id)
        .first()
    )

    if not trainer:
        raise HTTPException(
            status_code=404,
            detail="Trainer not found.",
        )

    return trainer


def _role_name(user: User | None) -> str:
    return (
        user.role.name.strip().upper()
        if user and user.role and user.role.name
        else ""
    )


def _can_view_internal_trainer_metadata(user: User | None) -> bool:
    return _role_name(user) in {"ADMIN", "MANAGEMENT", "TRAINER_COORDINATOR"}


def serialize_trainer(
    trainer: Trainer,
    *,
    include_restricted: bool,
) -> dict:
    data = TrainerResponse.model_validate(trainer).model_dump()
    if not include_restricted:
        data["internal_notes"] = None
        data["created_by_id"] = None
        data["created_by_name"] = None
    return data


def get_owned_trainer(db: Session, user: User) -> Trainer:
    trainer = get_trainer_for_user(db, user)
    if trainer.lifecycle_status == "ARCHIVED":
        raise HTTPException(
            status_code=409,
            detail="Archived trainer profiles cannot be edited.",
        )
    return trainer


def get_skill_or_404(db: Session, skill_id: int):
    skill = db.query(TrainerSkill).filter(
        TrainerSkill.id == skill_id
    ).first()

    if not skill:
        raise HTTPException(
            status_code=404,
            detail="Trainer skill not found.",
        )

    return skill


def _ensure_availability_geographic_access(db: Session, availability: TrainerAvailability, current_user: User | None):
    if not current_user or not current_user.role or current_user.role.name.upper() != "REGIONAL_MANAGER":
        return
    trainer = get_trainer_or_404(db, availability.trainer_id)
    scopes = db.query(UserGeographicScope).filter(UserGeographicScope.user_id == current_user.id).all()
    for scope in scopes:
        # Trainer profiles currently store country/state/city, but not district.
        # District-only scopes therefore fail closed until that field is modeled.
        if scope.district:
            continue
        matches = True
        for field in ("country", "state", "city"):
            expected = getattr(scope, field)
            actual = getattr(trainer, field, None)
            if expected and (not actual or expected.strip().casefold() != actual.strip().casefold()):
                matches = False
                break
        if matches and any((scope.country, scope.state, scope.city)):
            return
    raise HTTPException(status_code=404, detail="Trainer availability record not found.")


def _apply_availability_geographic_scope(query, db: Session, current_user: User | None):
    if not current_user or not current_user.role or current_user.role.name.upper() != "REGIONAL_MANAGER":
        return query
    scopes = db.query(UserGeographicScope).filter(UserGeographicScope.user_id == current_user.id).all()
    alternatives = []
    for scope in scopes:
        if scope.district:
            continue
        conditions = []
        for field in ("country", "state", "city"):
            expected = getattr(scope, field)
            if expected:
                column = getattr(Trainer, field)
                conditions.append(func.lower(column) == expected.strip().lower())
        if conditions:
            from sqlalchemy import and_
            alternatives.append(and_(*conditions))
    if not alternatives:
        return query.filter(TrainerAvailability.id == -1)
    return query.join(Trainer, Trainer.id == TrainerAvailability.trainer_id).filter(or_(*alternatives))


def get_availability_or_404(
    db: Session,
    availability_id: int,
):
    availability = db.query(TrainerAvailability).filter(
        TrainerAvailability.id == availability_id
    ).first()

    if not availability:
        raise HTTPException(
            status_code=404,
            detail="Trainer availability record not found.",
        )

    return availability


def list_available_trainer_users(
    db: Session,
    current_trainer_id: int | None = None,
):
    linked_query = db.query(Trainer.user_id).filter(Trainer.user_id.isnot(None))
    if current_trainer_id is not None:
        linked_query = linked_query.filter(Trainer.id != current_trainer_id)
    linked_user_ids = {row[0] for row in linked_query.all()}

    current_linked_user_id = None
    if current_trainer_id is not None:
        current_linked_user_id = (
            db.query(Trainer.user_id)
            .filter(Trainer.id == current_trainer_id)
            .scalar()
        )

    users = (
        db.query(User)
        .join(Role)
        .filter(Role.name == "TRAINER")
        .filter(User.is_active.is_(True))
        .all()
    )
    if current_linked_user_id is not None and all(
        user.id != current_linked_user_id for user in users
    ):
        existing_linked_user = (
            db.query(User)
            .filter(User.id == current_linked_user_id)
            .first()
        )
        if existing_linked_user is not None:
            users.append(existing_linked_user)

    eligible = []
    for user in users:
        if user.id not in linked_user_ids:
            eligible.append({
                "id": user.id,
                "full_name": user.full_name,
                "email": user.email,
            })

    eligible.sort(key=lambda item: item["full_name"].lower())
    return {"users": eligible}


def validate_user_link(
    db: Session,
    user_id: int | None,
    current_trainer_id: int | None = None,
    existing_user_id: int | None = None,
):
    if user_id is None:
        return

    if user_id == existing_user_id:
        return

    user = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(User.id == user_id)
        .first()
    )
    if not user:
        raise HTTPException(status_code=404, detail="Linked user account not found.")

    if not user.is_active:
        raise HTTPException(
            status_code=422,
            detail="Only active CRM TRAINER user accounts can be newly linked.",
        )

    if user.role is None or user.role.name.strip().upper() != "TRAINER":
        raise HTTPException(
            status_code=422,
            detail="A trainer profile can only be linked to a CRM TRAINER account.",
        )

    query = db.query(Trainer).filter(Trainer.user_id == user_id)
    if current_trainer_id is not None:
        query = query.filter(Trainer.id != current_trainer_id)
    if query.first():
        raise HTTPException(
            status_code=409,
            detail="This user account is already linked to another trainer.",
        )


def check_duplicate_email(
    db: Session,
    email: str | None,
    current_trainer_id: int | None = None,
):
    if not email:
        return

    query = db.query(Trainer).filter(
        func.lower(Trainer.email) == email.strip().lower()
    )

    if current_trainer_id is not None:
        query = query.filter(
            Trainer.id != current_trainer_id
        )

    if query.first():
        raise HTTPException(
            status_code=409,
            detail="A trainer with this email already exists.",
        )


def save_changes(db: Session):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="The operation conflicts with an existing record or database constraint.",
        )


# ============================================================
# TRAINER PROFILE MANAGEMENT
# ============================================================

def _audit(
    db: Session,
    actor: User | None,
    action: str,
    trainer: Trainer,
    old_values=None,
    new_values=None,
):
    if actor:
        audit_values = {
            "trainer_code": trainer.trainer_code,
            "lifecycle_status": trainer.lifecycle_status,
        }
        if new_values:
            audit_values.update(new_values)
        audit_service.create_log(
            db,
            actor_id=actor.id,
            action=action,
            module_name="Trainer Management",
            entity_type="Trainer",
            entity_id=trainer.id,
            old_values=old_values,
            new_values=audit_values,
            commit=False,
        )


def create_trainer(
    db: Session,
    data: TrainerCreate,
    current_user: User | None = None,
):
    check_duplicate_email(db, data.email)

    validate_user_link(db, data.user_id)

    trainer_data = data.model_dump(
        exclude={"create_linked_user", "linked_user_password"}
    )

    if trainer_data.get("email"):
        trainer_data["email"] = trainer_data["email"].strip().lower()

    if data.create_linked_user:
        actor_role = (
            current_user.role.name.strip().upper()
            if current_user and current_user.role
            else ""
        )
        if actor_role != "ADMIN":
            raise HTTPException(
                status_code=403,
                detail="Only administrators can create linked CRM user accounts.",
            )
        if db.query(User).filter(User.email == trainer_data["email"]).first():
            raise HTTPException(
                status_code=409,
                detail="A CRM user with this email already exists.",
            )
        trainer_role = db.query(Role).filter(Role.name == "TRAINER").first()
        if trainer_role is None:
            raise HTTPException(
                status_code=500,
                detail="The TRAINER role is not configured.",
            )
        linked_user = User(
            full_name=trainer_data["full_name"].strip(),
            email=trainer_data["email"],
            hashed_password=hash_password(data.linked_user_password),
            role_id=trainer_role.id,
            is_active=True,
        )
        db.add(linked_user)
        db.flush()
        trainer_data["user_id"] = linked_user.id
        audit_service.create_log(
            db,
            actor_id=current_user.id,
            action="USER_CREATED",
            module_name="User Management",
            entity_type="User",
            entity_id=linked_user.id,
            description=f"Trainer CRM account created for {linked_user.email}.",
            new_values={
                "full_name": linked_user.full_name,
                "email": linked_user.email,
                "role_id": linked_user.role_id,
                "role": trainer_role.name,
                "is_active": linked_user.is_active,
            },
            commit=False,
        )

    trainer = Trainer(
        **trainer_data,
        trainer_code=f"TRN-{uuid4().hex[:24].upper()}",
        created_by_id=current_user.id if current_user else None,
    )

    db.add(trainer)
    db.flush()
    _audit(db, current_user, "TRAINER_CREATED", trainer)
    save_changes(db)
    db.refresh(trainer)

    return trainer


def list_trainers(
    db: Session,
    filters: TrainerFilter,
    skip: int = 0,
    limit: int = 100,
):
    query = db.query(Trainer).options(
        joinedload(Trainer.user).joinedload(User.role),
        selectinload(Trainer.skills),
        selectinload(Trainer.availability),
    )

    if (
        filters.experience_min is not None
        and filters.experience_max is not None
        and filters.experience_min > filters.experience_max
    ):
        raise HTTPException(
            status_code=422,
            detail="Minimum experience cannot exceed maximum experience.",
        )

    if filters.trainer_type:
        query = query.filter(
            Trainer.trainer_type == filters.trainer_type
        )
    if filters.lifecycle_status:
        query = query.filter(Trainer.lifecycle_status == filters.lifecycle_status)
    if filters.city:
        query = query.filter(Trainer.city.ilike(f"%{filters.city.strip()}%"))
    if filters.state:
        query = query.filter(Trainer.state.ilike(f"%{filters.state.strip()}%"))
    if filters.country:
        query = query.filter(Trainer.country.ilike(f"%{filters.country.strip()}%"))
    if filters.location:
        location_term = f"%{filters.location.strip()}%"
        query = query.filter(
            or_(
                Trainer.city.ilike(location_term),
                Trainer.state.ilike(location_term),
                Trainer.country.ilike(location_term),
            )
        )
    if filters.search:
        term = f"%{filters.search.strip()}%"
        query = query.filter(
            or_(
                Trainer.trainer_code.ilike(term),
                Trainer.full_name.ilike(term),
                Trainer.email.ilike(term),
                Trainer.phone.ilike(term),
                Trainer.trainer_type.ilike(term),
                Trainer.qualification.ilike(term),
                Trainer.specialisation.ilike(term),
                Trainer.organisation.ilike(term),
                Trainer.designation.ilike(term),
            )
        )

    if filters.skill_name or filters.technical_domain:
        skill_query = db.query(TrainerSkill.id).filter(
            TrainerSkill.trainer_id == Trainer.id
        )
        if filters.skill_name:
            skill_query = skill_query.filter(
                TrainerSkill.skill_name.ilike(
                    f"%{filters.skill_name.strip()}%"
                )
            )
        if filters.technical_domain:
            skill_query = skill_query.filter(
                TrainerSkill.technical_domain.ilike(
                    f"%{filters.technical_domain.strip()}%"
                )
            )
        query = query.filter(skill_query.exists())

    if (
        filters.availability_day is not None
        or filters.availability_is_available is not None
    ):
        availability_query = db.query(TrainerAvailability.id).filter(
            TrainerAvailability.trainer_id == Trainer.id
        )
        if filters.availability_day is not None:
            availability_query = availability_query.filter(
                TrainerAvailability.day_of_week == filters.availability_day
            )
        if filters.availability_is_available is not None:
            availability_query = availability_query.filter(
                TrainerAvailability.is_available
                == filters.availability_is_available
            )
        query = query.filter(availability_query.exists())

    if filters.is_active is not None:
        query = query.filter(
            Trainer.is_active == filters.is_active
        )

    if filters.experience_min is not None:
        query = query.filter(
            Trainer.experience_years >= filters.experience_min
        )

    if filters.experience_max is not None:
        query = query.filter(
            Trainer.experience_years <= filters.experience_max
        )

    if filters.qualification:
        query = query.filter(
            Trainer.qualification.ilike(
                f"%{filters.qualification.strip()}%"
            )
        )

    total = query.count()

    sort_column = getattr(Trainer, filters.sort_by)
    sort_expression = (
        sort_column.asc()
        if filters.sort_order == "asc"
        else sort_column.desc()
    )
    trainers = (
        query.order_by(sort_expression, Trainer.id.asc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "trainers": trainers,
    }


def get_trainer(
    db: Session,
    trainer_id: int,
    current_user: User | None = None,
):
    trainer = get_trainer_or_404(db, trainer_id)
    return serialize_trainer(
        trainer,
        include_restricted=_can_view_internal_trainer_metadata(current_user),
    )


def update_trainer(
    db: Session,
    trainer_id: int,
    data: TrainerUpdate,
    current_user: User | None = None,
):
    trainer = get_trainer_or_404(db, trainer_id)

    update_data = data.model_dump(exclude_unset=True)

    if "email" in update_data:
        email = update_data["email"]

        if email:
            email = email.strip().lower()
            update_data["email"] = email

        check_duplicate_email(
            db,
            email,
            current_trainer_id=trainer_id,
        )

    resulting_user_id = update_data.get("user_id", trainer.user_id)

    validate_user_link(
        db,
        resulting_user_id,
        current_trainer_id=trainer_id,
        existing_user_id=trainer.user_id,
    )

    removed_photo_key = None
    if resulting_user_id is not None and trainer.photo_storage_key:
        removed_photo_key = trainer.photo_storage_key

    old_values = {field: getattr(trainer, field) for field in update_data}
    for field, value in update_data.items():
        setattr(trainer, field, value)
    if removed_photo_key:
        trainer.photo_storage_key = None
        trainer.photo_mime_type = None
        trainer.photo_updated_at = None
        old_values["photo_available"] = True
        update_data["photo_available"] = False
    if update_data:
        _audit(
            db,
            current_user,
            "TRAINER_UPDATED",
            trainer,
            old_values,
            update_data,
        )
    save_changes(db)
    db.refresh(trainer)

    if removed_photo_key:
        from app.modules.profile_photos.storage import delete_stored_photo

        delete_stored_photo(removed_photo_key)

    return trainer


def update_trainer_for_user(
    db: Session,
    data: TrainerSelfUpdate,
    current_user: User,
):
    trainer = get_owned_trainer(db, current_user)

    update_data = data.model_dump(exclude_unset=True)

    # Identity fields must use the verification and approval workflow.
    restricted_fields = {"full_name", "email", "phone"}

    attempted_identity_changes = (
        restricted_fields.intersection(update_data.keys())
    )

    if attempted_identity_changes:
        raise HTTPException(
            status_code=400,
            detail=(
                "Full name, primary email and mobile number "
                "cannot be changed directly. Submit an identity "
                "change request for verification and administrator approval."
            ),
        )

    old_values = {
        field: getattr(trainer, field)
        for field in update_data
    }

    for field, value in update_data.items():
        setattr(trainer, field, value)

    if update_data:
        _audit(
            db,
            current_user,
            "TRAINER_SELF_UPDATED",
            trainer,
            old_values,
            update_data,
        )

    save_changes(db)
    db.refresh(trainer)

    return trainer


def update_trainer_status(
    db: Session,
    trainer_id: int,
    data: TrainerStatusUpdate,
    current_user: User | None = None,
):
    trainer = get_trainer_or_404(db, trainer_id)
    if trainer.lifecycle_status == "ARCHIVED":
        raise HTTPException(
            status_code=409,
            detail="Restore an archived trainer through the lifecycle endpoint.",
        )

    old_values = {
        "is_active": trainer.is_active,
        "lifecycle_status": trainer.lifecycle_status,
    }
    trainer.is_active = data.is_active
    trainer.lifecycle_status = "ACTIVE" if data.is_active else "INACTIVE"
    if old_values["is_active"] != trainer.is_active:
        _audit(
            db,
            current_user,
            "TRAINER_STATUS_UPDATED",
            trainer,
            old_values,
            {"is_active": trainer.is_active},
        )

    save_changes(db)
    db.refresh(trainer)

    return trainer


def update_trainer_lifecycle(
    db: Session,
    trainer_id: int,
    lifecycle_status: str,
    archive_reason: str | None,
    current_user: User,
):
    trainer = get_trainer_or_404(db, trainer_id)
    actor_id = current_user.id
    old_values = {
        "lifecycle_status": trainer.lifecycle_status,
        "is_active": trainer.is_active,
        "archived_at": trainer.archived_at,
        "archived_by_id": trainer.archived_by_id,
        "archive_reason": trainer.archive_reason,
    }

    if lifecycle_status == "ARCHIVED":
        trainer.lifecycle_status = "ARCHIVED"
        trainer.is_active = False
        trainer.archived_at = datetime.now(timezone.utc)
        trainer.archived_by_id = actor_id
        trainer.archive_reason = archive_reason.strip() if archive_reason else None
    else:
        trainer.lifecycle_status = lifecycle_status
        trainer.is_active = lifecycle_status == "ACTIVE"
        trainer.archived_at = None
        trainer.archived_by_id = None
        trainer.archive_reason = None

    new_values = {
        "lifecycle_status": trainer.lifecycle_status,
        "is_active": trainer.is_active,
        "archived_at": trainer.archived_at,
        "archived_by_id": trainer.archived_by_id,
        "archive_reason": trainer.archive_reason,
    }
    if old_values != new_values:
        if lifecycle_status == "ARCHIVED":
            action = "TRAINER_ARCHIVED"
        elif old_values["lifecycle_status"] == "ARCHIVED":
            action = "TRAINER_RESTORED"
        else:
            action = "TRAINER_LIFECYCLE_UPDATED"
        _audit(db, current_user, action, trainer, old_values, new_values)

    save_changes(db)
    db.refresh(trainer)
    return trainer


def get_trainer_for_user(db: Session, user: User) -> Trainer:
    trainer = (
        db.query(Trainer)
        .options(
            joinedload(Trainer.user).joinedload(User.role),
            selectinload(Trainer.skills),
            selectinload(Trainer.availability),
        )
        .filter(Trainer.user_id == user.id)
        .first()
    )
    if trainer is None:
        raise HTTPException(
            status_code=404,
            detail="No trainer profile is linked to this account.",
        )
    return trainer


def list_trainer_activity(
    db: Session,
    trainer_id: int,
    skip: int = 0,
    limit: int = 100,
):
    get_trainer_or_404(db, trainer_id)
    records, total = audit_service.get_entity_history(
        db,
        "Trainer",
        trainer_id,
        skip=skip,
        limit=limit,
    )
    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "records": records,
    }


def list_trainer_activity_for_user(
    db: Session,
    user: User,
    skip: int = 0,
    limit: int = 100,
):
    trainer = get_trainer_for_user(db, user)
    return list_trainer_activity(db, trainer.id, skip=skip, limit=limit)


def list_trainer_assignment_history(
    db: Session,
    user: User,
    skip: int = 0,
    limit: int = 100,
):
    trainer = get_trainer_for_user(db, user)
    query = db.query(TrainerAssignment).filter(
        TrainerAssignment.trainer_id == trainer.id
    )
    total = query.count()
    assignments = (
        query.order_by(
            TrainerAssignment.start_date.desc(),
            TrainerAssignment.id.desc(),
        )
        .offset(skip)
        .limit(limit)
        .all()
    )

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "assignments": assignments,
    }


def create_trainer_qualification(
    db: Session,
    data: TrainerQualificationCreate,
    current_user: User | None = None,
):
    validate_skill_trainer(db, data.trainer_id)
    duplicate = (
        db.query(TrainerQualification)
        .filter(
            TrainerQualification.trainer_id == data.trainer_id,
            TrainerQualification.record_type == data.record_type,
            func.lower(TrainerQualification.title)
            == data.title.strip().lower(),
        )
        .first()
    )
    if duplicate:
        raise HTTPException(
            status_code=409,
            detail="This qualification or certification already exists for the trainer.",
        )

    if data.supporting_document_id is not None:
        _validate_supporting_document(
            db,
            data.trainer_id,
            data.supporting_document_id,
        )

    record_data = data.model_dump()
    record_data["title"] = record_data["title"].strip()
    record = TrainerQualification(**record_data)
    db.add(record)
    db.flush()
    _audit(
        db,
        current_user,
        "TRAINER_QUALIFICATION_CREATED",
        get_trainer_or_404(db, data.trainer_id),
        new_values={
            "qualification_type": record.record_type,
            "qualification_title": record.title,
        },
    )
    save_changes(db)
    db.refresh(record)
    return record


def create_trainer_qualification_for_user(
    db: Session,
    data: TrainerQualificationCreate,
    current_user: User,
):
    trainer = get_owned_trainer(db, current_user)
    return create_trainer_qualification(
        db,
        data.model_copy(update={"trainer_id": trainer.id}),
        current_user,
    )


def list_trainer_qualifications(db: Session, trainer_id: int):
    get_trainer_or_404(db, trainer_id)
    return (
        db.query(TrainerQualification)
        .filter(TrainerQualification.trainer_id == trainer_id)
        .order_by(
            TrainerQualification.record_type,
            TrainerQualification.title,
        )
        .all()
    )


def update_trainer_qualification(
    db: Session,
    qualification_id: int,
    data: TrainerQualificationUpdate,
    current_user: User | None = None,
):
    record = (
        db.query(TrainerQualification)
        .filter(TrainerQualification.id == qualification_id)
        .first()
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Trainer qualification not found.")

    trainer = validate_skill_trainer(db, record.trainer_id)
    updates = data.model_dump(exclude_unset=True)
    if (
        ("record_type" in updates and updates["record_type"] is None)
        or ("title" in updates and updates["title"] is None)
    ):
        raise HTTPException(
            status_code=422,
            detail="Qualification type and title cannot be cleared.",
        )
    if "title" in updates and updates["title"] is not None:
        updates["title"] = updates["title"].strip()

    resulting_type = updates.get("record_type", record.record_type)
    resulting_title = updates.get("title", record.title)
    duplicate = (
        db.query(TrainerQualification)
        .filter(
            TrainerQualification.trainer_id == record.trainer_id,
            TrainerQualification.record_type == resulting_type,
            func.lower(TrainerQualification.title)
            == resulting_title.strip().lower(),
            TrainerQualification.id != record.id,
        )
        .first()
    )
    if duplicate:
        raise HTTPException(
            status_code=409,
            detail="This qualification or certification already exists for the trainer.",
        )

    if (
        "supporting_document_id" in updates
        and updates["supporting_document_id"] is not None
    ):
        _validate_supporting_document(
            db,
            record.trainer_id,
            updates["supporting_document_id"],
            current_qualification_id=record.id,
        )

    issued_on = updates.get("issued_on", record.issued_on)
    expires_on = updates.get("expires_on", record.expires_on)
    if issued_on and expires_on and expires_on < issued_on:
        raise HTTPException(
            status_code=422,
            detail="Expiry date cannot be earlier than issue date.",
        )

    old_values = {field: getattr(record, field) for field in updates}
    for field, value in updates.items():
        setattr(record, field, value)
    _audit(
        db,
        current_user,
        "TRAINER_QUALIFICATION_UPDATED",
        trainer,
        old_values,
        updates,
    )
    save_changes(db)
    db.refresh(record)
    return record


def _validate_supporting_document(
    db: Session,
    trainer_id: int,
    document_id: int,
    current_qualification_id: int | None = None,
) -> None:
    from app.modules.trainers.trainer_document import TrainerDocument

    document = db.query(TrainerDocument).filter(
        TrainerDocument.id == document_id,
        TrainerDocument.trainer_id == trainer_id,
    ).first()
    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Supporting trainer document not found.",
        )
    linked = db.query(TrainerQualification).filter(
        TrainerQualification.supporting_document_id == document_id,
    )
    if current_qualification_id is not None:
        linked = linked.filter(
            TrainerQualification.id != current_qualification_id
        )
    if linked.first():
        raise HTTPException(
            status_code=409,
            detail="This document is already linked to another qualification or certification.",
        )


def update_trainer_qualification_for_user(
    db: Session,
    qualification_id: int,
    data: TrainerQualificationUpdate,
    current_user: User,
):
    trainer = get_owned_trainer(db, current_user)
    record = db.query(TrainerQualification).filter(
        TrainerQualification.id == qualification_id,
        TrainerQualification.trainer_id == trainer.id,
    ).first()
    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Trainer qualification not found.",
        )
    return update_trainer_qualification(
        db,
        qualification_id,
        data,
        current_user,
    )


def delete_trainer_qualification(
    db: Session,
    qualification_id: int,
    current_user: User | None = None,
):
    record = (
        db.query(TrainerQualification)
        .filter(TrainerQualification.id == qualification_id)
        .first()
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Trainer qualification not found.")

    trainer = validate_skill_trainer(db, record.trainer_id)
    _audit(
        db,
        current_user,
        "TRAINER_QUALIFICATION_DELETED",
        trainer,
        old_values={
            "qualification_type": record.record_type,
            "qualification_title": record.title,
        },
    )
    db.delete(record)
    save_changes(db)
    return {"message": "Trainer qualification deleted successfully."}


def delete_trainer_qualification_for_user(
    db: Session,
    qualification_id: int,
    current_user: User,
):
    trainer = get_owned_trainer(db, current_user)
    record = db.query(TrainerQualification).filter(
        TrainerQualification.id == qualification_id,
        TrainerQualification.trainer_id == trainer.id,
    ).first()
    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Trainer qualification not found.",
        )
    return delete_trainer_qualification(
        db,
        qualification_id,
        current_user,
    )


# ============================================================
# TRAINER SKILL MANAGEMENT
# ============================================================

def validate_skill_trainer(
    db: Session,
    trainer_id: int,
):
    trainer = get_trainer_or_404(db, trainer_id)

    if not trainer.is_active:
        raise HTTPException(
            status_code=409,
            detail="Skills cannot be modified for an inactive trainer.",
        )

    return trainer


def check_duplicate_skill(
    db: Session,
    trainer_id: int,
    skill_name: str,
    current_skill_id: int | None = None,
):
    query = db.query(TrainerSkill).filter(
        TrainerSkill.trainer_id == trainer_id,
        func.lower(TrainerSkill.skill_name) == skill_name.strip().lower(),
    )

    if current_skill_id is not None:
        query = query.filter(
            TrainerSkill.id != current_skill_id
        )

    if query.first():
        raise HTTPException(
            status_code=409,
            detail="This skill already exists for the trainer.",
        )


def create_trainer_skill(
    db: Session,
    data: TrainerSkillCreate,
    current_user: User | None = None,
):
    trainer = validate_skill_trainer(db, data.trainer_id)

    check_duplicate_skill(
        db,
        data.trainer_id,
        data.skill_name,
    )

    skill = TrainerSkill(
        trainer_id=data.trainer_id,
        skill_name=data.skill_name.strip(),
        technical_domain=data.technical_domain.strip() if data.technical_domain else None,
        proficiency_level=data.proficiency_level,
    )

    db.add(skill)
    db.flush()
    _audit(
        db,
        current_user,
        "TRAINER_SKILL_CREATED",
        trainer,
        new_values={
            "skill_name": skill.skill_name,
            "technical_domain": skill.technical_domain,
            "proficiency_level": skill.proficiency_level,
        },
    )
    save_changes(db)
    db.refresh(skill)

    return skill


def create_trainer_skill_for_user(
    db: Session,
    data: TrainerSkillCreate,
    current_user: User,
):
    trainer = get_owned_trainer(db, current_user)
    return create_trainer_skill(
        db,
        data.model_copy(update={"trainer_id": trainer.id}),
        current_user,
    )


def list_trainer_skills(
    db: Session,
    filters: TrainerSkillFilter,
):
    query = db.query(TrainerSkill)

    if filters.trainer_id:
        query = query.filter(
            TrainerSkill.trainer_id == filters.trainer_id
        )

    if filters.skill_name:
        query = query.filter(
            TrainerSkill.skill_name.ilike(
                f"%{filters.skill_name.strip()}%"
            )
        )

    if filters.proficiency_level:
        query = query.filter(
            TrainerSkill.proficiency_level == filters.proficiency_level
        )

    skills = query.order_by(
        TrainerSkill.skill_name.asc()
    ).all()

    return {
        "total": len(skills),
        "skills": skills,
    }


def get_trainer_skill(
    db: Session,
    skill_id: int,
):
    return get_skill_or_404(db, skill_id)


def update_trainer_skill(
    db: Session,
    skill_id: int,
    data: TrainerSkillUpdate,
    current_user: User | None = None,
):
    skill = get_skill_or_404(db, skill_id)

    trainer = validate_skill_trainer(db, skill.trainer_id)

    update_data = data.model_dump(exclude_unset=True)

    if "skill_name" in update_data and update_data["skill_name"]:
        update_data["skill_name"] = update_data["skill_name"].strip()

        check_duplicate_skill(
            db,
            skill.trainer_id,
            update_data["skill_name"],
            current_skill_id=skill_id,
        )

    old_values = {field: getattr(skill, field) for field in update_data}
    for field, value in update_data.items():
        setattr(skill, field, value)

    if update_data:
        _audit(
            db,
            current_user,
            "TRAINER_SKILL_UPDATED",
            trainer,
            old_values,
            update_data,
        )
    save_changes(db)
    db.refresh(skill)

    return skill


def update_trainer_skill_for_user(
    db: Session,
    skill_id: int,
    data: TrainerSkillUpdate,
    current_user: User,
):
    trainer = get_owned_trainer(db, current_user)
    skill = get_skill_or_404(db, skill_id)
    if skill.trainer_id != trainer.id:
        raise HTTPException(status_code=404, detail="Trainer skill not found.")
    return update_trainer_skill(
        db,
        skill_id,
        data,
        current_user,
    )


def delete_trainer_skill(
    db: Session,
    skill_id: int,
    current_user: User | None = None,
):
    skill = get_skill_or_404(db, skill_id)

    trainer = get_trainer_or_404(db, skill.trainer_id)
    _audit(
        db,
        current_user,
        "TRAINER_SKILL_DELETED",
        trainer,
        old_values={
            "skill_name": skill.skill_name,
            "technical_domain": skill.technical_domain,
            "proficiency_level": skill.proficiency_level,
        },
    )
    db.delete(skill)
    save_changes(db)

    return {
        "message": "Trainer skill deleted successfully."
    }


def delete_trainer_skill_for_user(
    db: Session,
    skill_id: int,
    current_user: User,
):
    trainer = get_owned_trainer(db, current_user)
    skill = get_skill_or_404(db, skill_id)
    if skill.trainer_id != trainer.id:
        raise HTTPException(status_code=404, detail="Trainer skill not found.")
    return delete_trainer_skill(db, skill_id, current_user)


# ============================================================
# TRAINER AVAILABILITY MANAGEMENT
# ============================================================

def validate_availability_trainer(
    db: Session,
    trainer_id: int,
):
    trainer = get_trainer_or_404(db, trainer_id)

    if not trainer.is_active:
        raise HTTPException(
            status_code=409,
            detail="Availability cannot be modified for an inactive trainer.",
        )

    return trainer


def check_availability_overlap(
    db: Session,
    trainer_id: int,
    day_of_week: str,
    start_time,
    end_time,
    current_availability_id: int | None = None,
):
    query = db.query(TrainerAvailability).filter(
        TrainerAvailability.trainer_id == trainer_id,
        TrainerAvailability.day_of_week == day_of_week,
        TrainerAvailability.is_available.is_(True),
        TrainerAvailability.start_time < end_time,
        TrainerAvailability.end_time > start_time,
    )

    if current_availability_id is not None:
        query = query.filter(
            TrainerAvailability.id != current_availability_id
        )

    if query.first():
        raise HTTPException(
            status_code=409,
            detail="This availability slot overlaps with another available slot.",
        )


def create_trainer_availability(
    db: Session,
    data: TrainerAvailabilityCreate,
    current_user: User | None = None,
):
    trainer = validate_availability_trainer(db, data.trainer_id)
    if current_user and current_user.role and current_user.role.name.upper() == "REGIONAL_MANAGER":
        probe = TrainerAvailability(trainer_id=trainer.id)
        _ensure_availability_geographic_access(db, probe, current_user)

    if data.is_available:
        check_availability_overlap(
            db,
            data.trainer_id,
            data.day_of_week,
            data.start_time,
            data.end_time,
        )

    availability = TrainerAvailability(
        trainer_id=data.trainer_id,
        day_of_week=data.day_of_week,
        start_time=data.start_time,
        end_time=data.end_time,
        is_available=data.is_available,
        availability_status=data.availability_status,
        preferred_location=data.preferred_location,
        willing_to_travel=data.willing_to_travel,
        available_regions=data.available_regions,
    )

    db.add(availability)
    db.flush()
    _audit(
        db,
        current_user,
        "TRAINER_AVAILABILITY_CREATED",
        trainer,
        new_values={
            "day_of_week": availability.day_of_week,
            "start_time": availability.start_time,
            "end_time": availability.end_time,
            "is_available": availability.is_available,
        },
    )
    save_changes(db)
    db.refresh(availability)

    return availability


def create_trainer_availability_for_user(
    db: Session,
    data: TrainerAvailabilityCreate,
    current_user: User,
):
    trainer = get_owned_trainer(db, current_user)
    return create_trainer_availability(
        db,
        data.model_copy(update={"trainer_id": trainer.id}),
        current_user,
    )


def list_trainer_availability(
    db: Session,
    filters: TrainerAvailabilityFilter,
    current_user: User | None = None,
):
    query = db.query(TrainerAvailability)
    query = _apply_availability_geographic_scope(query, db, current_user)

    if filters.trainer_id:
        query = query.filter(
            TrainerAvailability.trainer_id == filters.trainer_id
        )

    if filters.day_of_week:
        query = query.filter(
            TrainerAvailability.day_of_week == filters.day_of_week
        )

    if filters.is_available is not None:
        query = query.filter(
            TrainerAvailability.is_available == filters.is_available
        )
    if filters.availability_status:
        query = query.filter(
            TrainerAvailability.availability_status
            == filters.availability_status
        )

    records = (
        query
        .order_by(
            TrainerAvailability.trainer_id,
            TrainerAvailability.day_of_week,
            TrainerAvailability.start_time,
        )
        .all()
    )

    return {
        "total": len(records),
        "availability": records,
    }


def get_trainer_availability(
    db: Session,
    availability_id: int,
    current_user: User | None = None,
):
    availability = get_availability_or_404(db, availability_id)
    _ensure_availability_geographic_access(db, availability, current_user)
    return availability


def update_trainer_availability(
    db: Session,
    availability_id: int,
    data: TrainerAvailabilityUpdate,
    current_user: User | None = None,
):
    availability = get_availability_or_404(
        db,
        availability_id,
    )
    _ensure_availability_geographic_access(db, availability, current_user)

    trainer = validate_availability_trainer(
        db,
        availability.trainer_id,
    )

    update_data = data.model_dump(exclude_unset=True)

    day = update_data.get(
        "day_of_week",
        availability.day_of_week,
    )

    start = update_data.get(
        "start_time",
        availability.start_time,
    )

    end = update_data.get(
        "end_time",
        availability.end_time,
    )

    is_available = update_data.get(
        "is_available",
        availability.is_available,
    )
    availability_status = update_data.get(
        "availability_status",
        availability.availability_status,
    )
    if "availability_status" in update_data:
        is_available = availability_status != "UNAVAILABLE"
    elif "is_available" in update_data:
        availability_status = (
            "AVAILABLE" if is_available else "UNAVAILABLE"
        )

    if start >= end:
        raise HTTPException(
            status_code=422,
            detail="Start time must be earlier than end time.",
        )

    if is_available:
        check_availability_overlap(
            db,
            availability.trainer_id,
            day,
            start,
            end,
            current_availability_id=availability_id,
        )
    update_data["is_available"] = is_available
    update_data["availability_status"] = availability_status

    old_values = {field: getattr(availability, field) for field in update_data}
    for field, value in update_data.items():
        setattr(availability, field, value)

    if update_data:
        _audit(
            db,
            current_user,
            "TRAINER_AVAILABILITY_UPDATED",
            trainer,
            old_values,
            update_data,
        )
    save_changes(db)
    db.refresh(availability)

    return availability


def update_trainer_availability_for_user(
    db: Session,
    availability_id: int,
    data: TrainerAvailabilityUpdate,
    current_user: User,
):
    trainer = get_owned_trainer(db, current_user)
    availability = get_availability_or_404(db, availability_id)
    if availability.trainer_id != trainer.id:
        raise HTTPException(
            status_code=404,
            detail="Trainer availability record not found.",
        )
    return update_trainer_availability(
        db,
        availability_id,
        data,
        current_user,
    )


def delete_trainer_availability(
    db: Session,
    availability_id: int,
    current_user: User | None = None,
):
    availability = get_availability_or_404(
        db,
        availability_id,
    )
    _ensure_availability_geographic_access(db, availability, current_user)

    trainer = get_trainer_or_404(db, availability.trainer_id)
    _audit(
        db,
        current_user,
        "TRAINER_AVAILABILITY_DELETED",
        trainer,
        old_values={
            "day_of_week": availability.day_of_week,
            "start_time": availability.start_time,
            "end_time": availability.end_time,
            "is_available": availability.is_available,
        },
    )
    db.delete(availability)
    save_changes(db)

    return {
        "message": "Trainer availability deleted successfully."
    }


def delete_trainer_availability_for_user(
    db: Session,
    availability_id: int,
    current_user: User,
):
    trainer = get_owned_trainer(db, current_user)
    availability = get_availability_or_404(db, availability_id)
    if availability.trainer_id != trainer.id:
        raise HTTPException(
            status_code=404,
            detail="Trainer availability record not found.",
        )
    return delete_trainer_availability(
        db,
        availability_id,
        current_user,
    )
