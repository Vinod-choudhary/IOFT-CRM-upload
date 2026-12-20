from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.database.models import User
from app.modules.audit.service import audit_service
from app.modules.institutions.contact import InstitutionContact
from app.modules.institutions.institution import Institution
from app.modules.leads.follow_up import FollowUp
from app.modules.leads.follow_up_notifications import (
    create_completion_notification,
    create_reassignment_notification,
)
from app.modules.leads.lead import Lead
from app.core.geographic_access import apply_geographic_scope


def _snapshot(follow_up: FollowUp) -> dict:
    return {
        "lead_id": follow_up.lead_id,
        "institution_id": follow_up.institution_id,
        "contact_id": follow_up.contact_id,
        "assigned_user_id": follow_up.assigned_user_id,
        "interaction_type": follow_up.interaction_type,
        "interaction_date": (
            follow_up.interaction_date.isoformat()
            if follow_up.interaction_date else None
        ),
        "notes": follow_up.notes,
        "outcome": follow_up.outcome,
        "next_follow_up_date": (
            follow_up.next_follow_up_date.isoformat()
            if follow_up.next_follow_up_date else None
        ),
        "follow_up_status": follow_up.follow_up_status,
    }


def _record_audit(
    db: Session,
    *,
    current_user: User | None,
    action: str,
    follow_up: FollowUp,
    old_values: dict | None = None,
    new_values: dict | None = None,
):
    audit_service.create_log(
        db,
        actor_id=current_user.id if current_user else None,
        action=action,
        module_name="Follow-up Management",
        entity_type="FollowUp",
        entity_id=follow_up.id,
        description=f"{action.replace('_', ' ').title()} for follow-up #{follow_up.id}.",
        old_values=old_values,
        new_values=new_values,
        commit=False,
    )


def _role_name(user: User | None) -> str:
    return (
        user.role.name.upper()
        if user is not None and user.role is not None
        else ""
    )


def _scope_query(query, current_user: User | None, db: Session | None = None):
    """
    ADMIN and MANAGEMENT can view all follow-ups.
    EMPLOYEE sees follow-ups assigned to them or attached to their leads.
    TRAINER_COORDINATOR sees follow-ups assigned to them.
    REGIONAL_MANAGER sees and manages follow-ups linked to institutions
    inside their configured geographic scope.
    """
    if current_user is None:
        return query

    role = _role_name(current_user)

    if role in {"ADMIN", "MANAGEMENT"}:
        return query

    if role == "REGIONAL_MANAGER":
        if db is None:
            return query.filter(FollowUp.id == -1)
        scoped_ids = apply_geographic_scope(db.query(Institution), Institution, db, current_user).with_entities(Institution.id).subquery()
        return query.filter(or_(FollowUp.institution_id.in_(scoped_ids), FollowUp.lead_id.in_(db.query(Lead.id).filter(Lead.institution_id.in_(scoped_ids)))))

    if role == "EMPLOYEE":
        return query.outerjoin(
            Lead, FollowUp.lead_id == Lead.id
        ).filter(
            or_(
                FollowUp.assigned_user_id == current_user.id,
                Lead.assigned_employee_id == current_user.id,
            )
        )

    if role == "TRAINER_COORDINATOR":
        return query.filter(FollowUp.assigned_user_id == current_user.id)

    raise HTTPException(status_code=403, detail="You cannot access follow-up records.")


def _ensure_can_access(follow_up: FollowUp, current_user: User | None, db: Session | None = None):
    if current_user is None:
        return

    role = _role_name(current_user)
    if role in {"ADMIN", "MANAGEMENT"}:
        return

    if role == "REGIONAL_MANAGER":
        institution_id = follow_up.institution_id or (follow_up.lead.institution_id if follow_up.lead else None)
        if db is None or institution_id is None:
            raise HTTPException(status_code=404, detail="Follow-up record not found.")
        institution = db.query(Institution).filter(Institution.id == institution_id).first()
        if institution is None:
            raise HTTPException(status_code=404, detail="Follow-up record not found.")
        from app.core.geographic_access import ensure_geographic_access
        ensure_geographic_access(db, Institution, institution, current_user)
        return

    if role == "EMPLOYEE":
        lead_assigned_id = (
            follow_up.lead.assigned_employee_id
            if follow_up.lead is not None else None
        )
        if (
            follow_up.assigned_user_id != current_user.id
            and lead_assigned_id != current_user.id
        ):
            raise HTTPException(status_code=404, detail="Follow-up record not found.")

    elif role == "TRAINER_COORDINATOR":
        if follow_up.assigned_user_id != current_user.id:
            raise HTTPException(status_code=404, detail="Follow-up record not found.")
    else:
        raise HTTPException(status_code=403, detail="You cannot access follow-up records.")


def get_follow_up_or_404(
    db: Session,
    follow_up_id: int,
    current_user: User | None = None,
):
    query = db.query(FollowUp).filter(FollowUp.id == follow_up_id)
    follow_up = _scope_query(query, current_user, db).first()

    if not follow_up:
        raise HTTPException(status_code=404, detail="Follow-up record not found.")

    return follow_up


def validate_associations(
    db: Session,
    lead_id: int | None,
    institution_id: int | None,
    contact_id: int | None,
    assigned_user_id: int | None,
):
    lead = None

    if lead_id is None and institution_id is None:
        raise HTTPException(
            status_code=422,
            detail="A follow-up must be associated with a lead or institution.",
        )

    if lead_id is not None:
        lead = db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            raise HTTPException(status_code=404, detail="Associated lead not found.")

    if institution_id is not None:
        institution = db.query(Institution).filter(
            Institution.id == institution_id
        ).first()
        if not institution:
            raise HTTPException(
                status_code=404,
                detail="Associated institution not found.",
            )

    if lead and institution_id is not None and lead.institution_id != institution_id:
        raise HTTPException(
            status_code=400,
            detail="Lead and institution associations do not match.",
        )

    if contact_id is not None:
        contact = db.query(InstitutionContact).filter(
            InstitutionContact.id == contact_id
        ).first()
        if not contact:
            raise HTTPException(status_code=404, detail="Associated contact not found.")

        expected_institution_id = (
            institution_id if institution_id is not None
            else lead.institution_id if lead else None
        )
        if (
            expected_institution_id is None
            or contact.institution_id != expected_institution_id
        ):
            raise HTTPException(
                status_code=400,
                detail="Contact does not belong to the associated institution.",
            )

    if assigned_user_id is not None:
        user = db.query(User).filter(
            User.id == assigned_user_id,
            User.is_active.is_(True),
        ).first()
        if not user:
            raise HTTPException(
                status_code=404,
                detail="Assigned user does not exist or is inactive.",
            )
        if not user.role or user.role.name.upper() not in {
            "ADMIN", "MANAGEMENT", "EMPLOYEE"
        }:
            raise HTTPException(
                status_code=400,
                detail="Selected user cannot be assigned follow-ups.",
            )


def validate_dates(interaction_date, next_follow_up_date):
    if (
        next_follow_up_date is not None
        and next_follow_up_date < interaction_date
    ):
        raise HTTPException(
            status_code=422,
            detail="Next follow-up date cannot be earlier than interaction date.",
        )


def _ensure_can_create_for_lead(lead_id: int | None, current_user: User | None, db: Session):
    if lead_id is None or current_user is None:
        return
    if _role_name(current_user) == "EMPLOYEE":
        lead = db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead or lead.assigned_employee_id != current_user.id:
            raise HTTPException(
                status_code=404,
                detail="Lead not found.",
            )


def create_follow_up(db: Session, data, current_user: User):
    payload = data.model_dump()
    _ensure_can_create_for_lead(payload.get("lead_id"), current_user, db)

    if _role_name(current_user) == "REGIONAL_MANAGER":
        institution_id = payload.get("institution_id")
        if institution_id is None and payload.get("lead_id") is not None:
            linked_lead = db.query(Lead).filter(Lead.id == payload["lead_id"]).first()
            institution_id = linked_lead.institution_id if linked_lead else None
        institution = db.query(Institution).filter(Institution.id == institution_id).first() if institution_id else None
        if institution is None:
            raise HTTPException(status_code=404, detail="Associated institution not found.")
        from app.core.geographic_access import ensure_geographic_access
        ensure_geographic_access(db, Institution, institution, current_user)

    validate_associations(
        db,
        payload.get("lead_id"),
        payload.get("institution_id"),
        payload.get("contact_id"),
        payload.get("assigned_user_id"),
    )
    validate_dates(
        payload["interaction_date"],
        payload.get("next_follow_up_date"),
    )

    if (
        payload["follow_up_status"] == "COMPLETED"
        and not payload.get("outcome")
    ):
        raise HTTPException(
            status_code=422,
            detail="An outcome is required for a completed follow-up.",
        )

    if (
        payload.get("assigned_user_id") is None
        and "assigned_user_id" not in data.model_fields_set
    ):
        payload["assigned_user_id"] = current_user.id

    follow_up = FollowUp(**payload)

    try:
        db.add(follow_up)
        db.flush()
        _record_audit(
            db,
            current_user=current_user,
            action="FOLLOW_UP_CREATED",
            follow_up=follow_up,
            new_values=_snapshot(follow_up),
        )
        db.commit()
        db.refresh(follow_up)
        return follow_up

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Follow-up conflicts with an existing database record.",
        )
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to create follow-up.")


def list_follow_ups(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    lead_id: int | None = None,
    institution_id: int | None = None,
    contact_id: int | None = None,
    assigned_user_id: int | None = None,
    interaction_type: str | None = None,
    follow_up_status: str | None = None,
    interaction_from=None,
    interaction_to=None,
    next_follow_up_from=None,
    next_follow_up_to=None,
    current_user: User | None = None,
):
    if skip < 0 or limit < 1 or limit > 500:
        raise HTTPException(
            status_code=422,
            detail="Pagination must use skip >= 0 and limit between 1 and 500.",
        )

    query = _scope_query(db.query(FollowUp), current_user, db)

    for column, value in (
        (FollowUp.lead_id, lead_id),
        (FollowUp.institution_id, institution_id),
        (FollowUp.contact_id, contact_id),
        (FollowUp.assigned_user_id, assigned_user_id),
        (FollowUp.interaction_type, interaction_type),
        (FollowUp.follow_up_status, follow_up_status),
    ):
        if value is not None:
            query = query.filter(column == value)

    if interaction_from:
        query = query.filter(FollowUp.interaction_date >= interaction_from)
    if interaction_to:
        query = query.filter(FollowUp.interaction_date <= interaction_to)
    if next_follow_up_from:
        query = query.filter(FollowUp.next_follow_up_date >= next_follow_up_from)
    if next_follow_up_to:
        query = query.filter(FollowUp.next_follow_up_date <= next_follow_up_to)

    total = query.count()
    records = (
        query.order_by(FollowUp.interaction_date.desc(), FollowUp.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "follow_ups": records,
    }


def get_follow_up(
    db: Session,
    follow_up_id: int,
    current_user: User | None = None,
):
    return get_follow_up_or_404(db, follow_up_id, current_user)


def update_follow_up(
    db: Session,
    follow_up_id: int,
    data,
    current_user: User | None = None,
):
    follow_up = get_follow_up_or_404(db, follow_up_id, current_user)

    if follow_up.follow_up_status in {"COMPLETED", "CANCELLED"}:
        raise HTTPException(
            status_code=400,
            detail="Completed or cancelled follow-ups cannot be edited.",
        )

    updates = data.model_dump(exclude_unset=True)
    old_snapshot = _snapshot(follow_up)

    merged = {
        "lead_id": follow_up.lead_id,
        "institution_id": follow_up.institution_id,
        "contact_id": follow_up.contact_id,
        "assigned_user_id": follow_up.assigned_user_id,
        "interaction_date": follow_up.interaction_date,
        "next_follow_up_date": follow_up.next_follow_up_date,
        "follow_up_status": follow_up.follow_up_status,
        "outcome": follow_up.outcome,
    }
    merged.update(updates)

    if _role_name(current_user) == "REGIONAL_MANAGER":
        target_institution_id = merged.get("institution_id")
        if target_institution_id is None and merged.get("lead_id") is not None:
            target_lead = db.query(Lead).filter(Lead.id == merged["lead_id"]).first()
            target_institution_id = target_lead.institution_id if target_lead else None
        target_institution = db.query(Institution).filter(Institution.id == target_institution_id).first() if target_institution_id else None
        if target_institution is None:
            raise HTTPException(status_code=404, detail="Associated institution not found.")
        from app.core.geographic_access import ensure_geographic_access
        ensure_geographic_access(db, Institution, target_institution, current_user)

    if "lead_id" in updates and merged["lead_id"] != follow_up.lead_id:
        _ensure_can_create_for_lead(merged["lead_id"], current_user, db)
    validate_associations(
        db,
        merged["lead_id"],
        merged["institution_id"],
        merged["contact_id"],
        merged["assigned_user_id"],
    )
    validate_dates(merged["interaction_date"], merged["next_follow_up_date"])

    if (
        merged["follow_up_status"] == "COMPLETED"
        and not merged.get("outcome")
    ):
        raise HTTPException(
            status_code=422,
            detail="An outcome is required when completing a follow-up.",
        )

    for field, value in updates.items():
        setattr(follow_up, field, value)

    try:
        db.flush()
        new_snapshot = _snapshot(follow_up)
        changed = {
            key: value for key, value in old_snapshot.items()
            if new_snapshot.get(key) != value
        }
        if changed:
            _record_audit(
                db,
                current_user=current_user,
                action="FOLLOW_UP_UPDATED",
                follow_up=follow_up,
                old_values=changed,
                new_values={key: new_snapshot[key] for key in changed},
            )
        if (
            "assigned_user_id" in changed
            and current_user is not None
            and follow_up.assigned_user_id != current_user.id
        ):
            recipient = (
                db.query(User)
                .filter(
                    User.id == follow_up.assigned_user_id,
                    User.is_active.is_(True),
                )
                .first()
            )
            create_reassignment_notification(
                db,
                follow_up=follow_up,
                recipient=recipient,
            )
        if (
            old_snapshot["follow_up_status"] != "COMPLETED"
            and new_snapshot["follow_up_status"] == "COMPLETED"
        ):
            recipient = (
                db.query(User)
                .filter(
                    User.id == follow_up.assigned_user_id,
                    User.is_active.is_(True),
                )
                .first()
            )
            create_completion_notification(
                db,
                follow_up=follow_up,
                recipient=recipient,
            )
        db.commit()
        db.refresh(follow_up)
        return follow_up
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Follow-up update conflicts with existing data.",
        )
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to update follow-up.")


def update_follow_up_status(
    db: Session,
    follow_up_id: int,
    data,
    current_user: User | None = None,
):
    follow_up = get_follow_up_or_404(db, follow_up_id, current_user)

    if follow_up.follow_up_status != "SCHEDULED":
        raise HTTPException(
            status_code=400,
            detail="Only scheduled follow-ups can change status.",
        )
    if data.follow_up_status == "SCHEDULED":
        raise HTTPException(
            status_code=400,
            detail="Follow-up is already scheduled.",
        )
    if data.follow_up_status == "COMPLETED" and not data.outcome:
        raise HTTPException(
            status_code=422,
            detail="An outcome is required to complete a follow-up.",
        )

    old_snapshot = _snapshot(follow_up)
    follow_up.follow_up_status = data.follow_up_status
    if data.outcome is not None:
        follow_up.outcome = data.outcome

    try:
        db.flush()
        new_snapshot = _snapshot(follow_up)
        _record_audit(
            db,
            current_user=current_user,
            action="FOLLOW_UP_STATUS_CHANGED",
            follow_up=follow_up,
            old_values={
                "follow_up_status": old_snapshot["follow_up_status"],
                "outcome": old_snapshot["outcome"],
            },
            new_values={
                "follow_up_status": new_snapshot["follow_up_status"],
                "outcome": new_snapshot["outcome"],
            },
        )
        if data.follow_up_status == "COMPLETED":
            recipient = (
                db.query(User)
                .filter(
                    User.id == follow_up.assigned_user_id,
                    User.is_active.is_(True),
                )
                .first()
            )
            create_completion_notification(
                db,
                follow_up=follow_up,
                recipient=recipient,
            )
        db.commit()
        db.refresh(follow_up)
        return follow_up
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to update follow-up status.",
        )
