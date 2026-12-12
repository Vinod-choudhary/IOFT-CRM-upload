from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException, status

from app.modules.trainers.trainer import Trainer
from app.modules.trainers.trainer_skill import TrainerSkill
from app.modules.trainers.trainer_availability import TrainerAvailability

from app.modules.trainers.schemas import (
    TrainerCreate,
    TrainerUpdate,
    TrainerFilter,
    TrainerStatusUpdate,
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


# ============================================================
# COMMON HELPERS
# ============================================================

def get_trainer_or_404(db: Session, trainer_id: int):
    trainer = db.query(Trainer).filter(
        Trainer.id == trainer_id
    ).first()

    if not trainer:
        raise HTTPException(
            status_code=404,
            detail="Trainer not found.",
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


def validate_user_link(
    db: Session,
    user_id: int | None,
    current_trainer_id: int | None = None,
):
    if user_id is None:
        return

    user = db.query(User).filter(
        User.id == user_id
    ).first()

    if not user:
        raise HTTPException(
            status_code=404,
            detail="Linked user account not found.",
        )

    query = db.query(Trainer).filter(
        Trainer.user_id == user_id
    )

    if current_trainer_id is not None:
        query = query.filter(
            Trainer.id != current_trainer_id
        )

    if query.first():
        raise HTTPException(
            status_code=409,
            detail="This user account is already linked to another trainer.",
        )


def list_available_trainer_users(
    db: Session,
    current_trainer_id: int | None = None,
):
    linked_query = db.query(Trainer.user_id).filter(Trainer.user_id.isnot(None))
    if current_trainer_id is not None:
        linked_query = linked_query.filter(Trainer.id != current_trainer_id)
    linked_user_ids = {row[0] for row in linked_query.all()}

    users = db.query(User).filter(User.is_active.is_(True)).all()
    eligible = []
    for user in users:
        role_name = getattr(getattr(user, "role", None), "name", "").upper()
        if role_name == "TRAINER" and user.id not in linked_user_ids:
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
    trainer_type: str,
    current_trainer_id: int | None = None,
):
    if trainer_type == "INTERNAL" and user_id is None:
        raise HTTPException(
            status_code=422,
            detail="Internal trainers must be linked to an existing CRM TRAINER user account.",
        )

    if trainer_type in ("EXTERNAL", "FREELANCE") and user_id is not None:
        raise HTTPException(
            status_code=422,
            detail="External and freelance trainers cannot have a linked CRM user account.",
        )

    if user_id is None:
        return

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Linked user account not found.")

    role_name = getattr(getattr(user, "role", None), "name", "").upper()
    if role_name != "TRAINER":
        raise HTTPException(
            status_code=422,
            detail="Only users with the TRAINER role can be linked to an internal trainer.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=422,
            detail="Only active CRM TRAINER user accounts can be linked.",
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

def create_trainer(
    db: Session,
    data: TrainerCreate,
):
    check_duplicate_email(db, data.email)

    validate_user_link(db, data.user_id, data.trainer_type)

    trainer_data = data.model_dump()

    if trainer_data.get("email"):
        trainer_data["email"] = trainer_data["email"].strip().lower()

    trainer = Trainer(**trainer_data)

    db.add(trainer)
    save_changes(db)
    db.refresh(trainer)

    return trainer


def list_trainers(
    db: Session,
    filters: TrainerFilter,
    skip: int = 0,
    limit: int = 100,
):
    query = db.query(Trainer)

    if filters.trainer_type:
        query = query.filter(
            Trainer.trainer_type == filters.trainer_type
        )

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

    if (
        filters.experience_min is not None
        and filters.experience_max is not None
        and filters.experience_min > filters.experience_max
    ):
        raise HTTPException(
            status_code=422,
            detail="Minimum experience cannot exceed maximum experience.",
        )

    if filters.qualification:
        query = query.filter(
            Trainer.qualification.ilike(
                f"%{filters.qualification.strip()}%"
            )
        )

    total = query.count()

    trainers = (
        query
        .order_by(Trainer.created_at.desc())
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
):
    return get_trainer_or_404(db, trainer_id)


def update_trainer(
    db: Session,
    trainer_id: int,
    data: TrainerUpdate,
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

    resulting_type = update_data.get("trainer_type", trainer.trainer_type)
    resulting_user_id = update_data.get("user_id", trainer.user_id)

    # Non-internal trainer types must never retain a CRM account link.
    if resulting_type in ("EXTERNAL", "FREELANCE"):
        resulting_user_id = None
        update_data["user_id"] = None

    validate_user_link(
        db,
        resulting_user_id,
        resulting_type,
        current_trainer_id=trainer_id,
    )

    for field, value in update_data.items():
        setattr(trainer, field, value)

    save_changes(db)
    db.refresh(trainer)

    return trainer


def update_trainer_status(
    db: Session,
    trainer_id: int,
    data: TrainerStatusUpdate,
):
    trainer = get_trainer_or_404(db, trainer_id)

    trainer.is_active = data.is_active

    save_changes(db)
    db.refresh(trainer)

    return trainer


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
):
    validate_skill_trainer(db, data.trainer_id)

    check_duplicate_skill(
        db,
        data.trainer_id,
        data.skill_name,
    )

    skill = TrainerSkill(
        trainer_id=data.trainer_id,
        skill_name=data.skill_name.strip(),
        proficiency_level=data.proficiency_level,
    )

    db.add(skill)
    save_changes(db)
    db.refresh(skill)

    return skill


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
):
    skill = get_skill_or_404(db, skill_id)

    validate_skill_trainer(db, skill.trainer_id)

    update_data = data.model_dump(exclude_unset=True)

    if "skill_name" in update_data and update_data["skill_name"]:
        update_data["skill_name"] = update_data["skill_name"].strip()

        check_duplicate_skill(
            db,
            skill.trainer_id,
            update_data["skill_name"],
            current_skill_id=skill_id,
        )

    for field, value in update_data.items():
        setattr(skill, field, value)

    save_changes(db)
    db.refresh(skill)

    return skill


def delete_trainer_skill(
    db: Session,
    skill_id: int,
):
    skill = get_skill_or_404(db, skill_id)

    db.delete(skill)
    save_changes(db)

    return {
        "message": "Trainer skill deleted successfully."
    }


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
):
    validate_availability_trainer(db, data.trainer_id)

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
    )

    db.add(availability)
    save_changes(db)
    db.refresh(availability)

    return availability


def list_trainer_availability(
    db: Session,
    filters: TrainerAvailabilityFilter,
):
    query = db.query(TrainerAvailability)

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
):
    return get_availability_or_404(db, availability_id)


def update_trainer_availability(
    db: Session,
    availability_id: int,
    data: TrainerAvailabilityUpdate,
):
    availability = get_availability_or_404(
        db,
        availability_id,
    )

    validate_availability_trainer(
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

    for field, value in update_data.items():
        setattr(availability, field, value)

    save_changes(db)
    db.refresh(availability)

    return availability


def delete_trainer_availability(
    db: Session,
    availability_id: int,
):
    availability = get_availability_or_404(
        db,
        availability_id,
    )

    db.delete(availability)
    save_changes(db)

    return {
        "message": "Trainer availability deleted successfully."
    }