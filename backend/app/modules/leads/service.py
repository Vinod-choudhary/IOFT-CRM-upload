from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session
from sqlalchemy import or_, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from fastapi import HTTPException, status

from app.modules.leads.lead import Lead
from app.database.models import User
from app.modules.institutions.institution import Institution
from app.modules.audit.service import AuditService as audit_service
from app.core.geographic_access import apply_geographic_scope, ensure_geographic_access


def _lead_snapshot(lead: Lead) -> dict:
    """Return JSON-safe persisted lead fields for audit history."""
    snapshot = {}
    for column in Lead.__table__.columns:
        value = getattr(lead, column.name)
        snapshot[column.name] = value.isoformat() if hasattr(value, "isoformat") else value
    return snapshot


def _record_lead_audit(db: Session, *, actor: User, action: str, lead: Lead, description: str, old_values=None, new_values=None):
    audit_service.create_log(
        db, actor_id=actor.id, action=action, module_name="Lead Management",
        entity_type="Lead", entity_id=lead.id, description=description,
        old_values=old_values, new_values=new_values, commit=False,
    )


VALID_TRANSITIONS = {
    "NEW": {"CONTACTED", "LOST"},
    "CONTACTED": {"QUALIFIED", "LOST"},
    "QUALIFIED": {"PROPOSAL", "LOST"},
    "PROPOSAL": {"CONVERTED", "LOST"},
    "CONVERTED": set(),
    "LOST": {"NEW"},
}


def validate_employee(db: Session, employee_id: int | None):
    if employee_id is None:
        return None

    employee = db.query(User).filter(
        User.id == employee_id,
        User.is_active.is_(True)
    ).first()

    if not employee:
        raise HTTPException(
            status_code=404,
            detail="Assigned employee does not exist or is inactive."
        )

    if not employee.role or employee.role.name.upper() not in {
        "ADMIN", "MANAGEMENT", "EMPLOYEE"
    }:
        raise HTTPException(
            status_code=400,
            detail="Selected user cannot be assigned as a lead employee."
        )

    return employee


def validate_institution(
    db: Session,
    institution_id: int | None,
    category: str
):
    if institution_id is None:
        return None

    institution = db.query(Institution).filter(
        Institution.id == institution_id
    ).first()

    if not institution:
        raise HTTPException(
            status_code=404,
            detail="Institution not found."
        )

    if institution.institution_type != category:
        raise HTTPException(
            status_code=400,
            detail="Institution category does not match the lead category."
        )

    return institution


def _role_name(current_user: User | None) -> str:
    return (
        current_user.role.name.upper()
        if current_user is not None and current_user.role is not None
        else ""
    )


def _ensure_lead_access(lead: Lead, current_user: User | None, *, write: bool = False):
    if current_user is None:
        return

    role = _role_name(current_user)

    if role in {"ADMIN", "MANAGEMENT"}:
        return
    if role == "REGIONAL_MANAGER":
        if lead.institution_id is None:
            raise HTTPException(status_code=404, detail="Lead not found.")
        return

    if role == "EMPLOYEE":
        if lead.assigned_employee_id != current_user.id:
            raise HTTPException(status_code=404, detail="Lead not found.")
        return

    if role == "TRAINER_COORDINATOR" and not write:
        return

    raise HTTPException(status_code=403, detail="You cannot access this lead.")


def get_lead_or_404(
    db: Session,
    lead_id: int,
    current_user: User | None = None,
    *,
    write: bool = False,
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()

    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")

    _ensure_lead_access(lead, current_user, write=write)
    if _role_name(current_user) == "REGIONAL_MANAGER":
        if lead.institution_id is None:
            raise HTTPException(status_code=404, detail="Lead not found.")
        institution = db.query(Institution).filter(Institution.id == lead.institution_id).first()
        if institution is None:
            raise HTTPException(status_code=404, detail="Lead not found.")
        ensure_geographic_access(db, Institution, institution, current_user)
    return lead


def check_duplicate_lead(
    db: Session,
    institution_id: int | None,
    institution_name: str | None,
    category: str,
    email: str | None,
    exclude_id: int | None = None
):
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        lock_keys = []
        if email:
            lock_keys.append(
                f"lead-email:{category}:{email.strip().casefold()}"
            )
        if institution_id is not None:
            lock_keys.append(
                f"lead-institution:{category}:{institution_id}"
            )
        elif institution_name:
            lock_keys.append(
                f"lead-name:{category}:{institution_name.strip().casefold()}"
            )

        for lock_key in sorted(set(lock_keys)):
            db.execute(
                text("SELECT pg_advisory_xact_lock(hashtext(:lock_key))"),
                {"lock_key": lock_key},
            )

    query = db.query(Lead).filter(
        Lead.institution_category == category,
        Lead.lead_status != "LOST"
    )

    if exclude_id:
        query = query.filter(Lead.id != exclude_id)

    if email:
        query = query.filter(Lead.email.ilike(email.strip()))

    elif institution_id:
        query = query.filter(Lead.institution_id == institution_id)

    elif institution_name:
        query = query.filter(
            Lead.institution_id.is_(None),
            Lead.institution_name.ilike(institution_name.strip())
        )

    else:
        return

    if query.first():
        raise HTTPException(
            status_code=409,
            detail="A similar active lead already exists."
        )


def create_lead(db: Session, data, current_user: User):
    payload = data.model_dump()
    validate_institution(db, payload.get("institution_id"), payload["institution_category"])
    if _role_name(current_user) == "EMPLOYEE":
        if payload.get("institution_id") is None:
            raise HTTPException(status_code=422, detail="Employees must link leads to an institution assigned to them.")
        employee_institution = db.query(Institution).filter(
            Institution.id == payload["institution_id"],
            Institution.assigned_employee_id == current_user.id,
        ).first()
        if employee_institution is None:
            raise HTTPException(status_code=404, detail="Institution not found.")
        if payload.get("assigned_employee_id") not in (None, current_user.id):
            raise HTTPException(status_code=403, detail="Employees cannot assign leads to another employee.")
        payload["assigned_employee_id"] = current_user.id
    if _role_name(current_user) == "REGIONAL_MANAGER":
        if payload.get("institution_id") is None:
            raise HTTPException(status_code=422, detail="Regional Managers must link a lead to an institution within their assigned region.")
        linked_institution = db.query(Institution).filter(Institution.id == payload["institution_id"]).first()
        if linked_institution is None:
            raise HTTPException(status_code=404, detail="Institution not found.")
        ensure_geographic_access(db, Institution, linked_institution, current_user)
    validate_employee(db, payload.get("assigned_employee_id"))
    check_duplicate_lead(db, payload.get("institution_id"), payload.get("institution_name"), payload["institution_category"], str(payload["email"]) if payload.get("email") else None)
    payload["created_by_id"] = current_user.id
    payload["lead_status"] = "NEW"
    lead = Lead(**payload)
    try:
        db.add(lead)
        db.flush()
        _record_lead_audit(db, actor=current_user, action="LEAD_CREATED", lead=lead,
            description=f"Lead created: {lead.lead_name}.", new_values=_lead_snapshot(lead))
        db.commit()
        db.refresh(lead)
        return lead
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Lead conflicts with an existing database record.")
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to create lead.")


def list_leads(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    lead_status: str | None = None,
    institution_category: str | None = None,
    priority: str | None = None,
    assigned_employee_id: int | None = None,
    institution_id: int | None = None,
    lead_source: str | None = None,
    search: str | None = None,
    created_from: date | None = None,
    created_to: date | None = None,
    next_follow_up_from: date | None = None,
    next_follow_up_to: date | None = None,
    current_user: User | None = None,
):
    if created_from is not None and created_to is not None and created_from > created_to:
        raise HTTPException(
            status_code=422,
            detail="created_from cannot be later than created_to.",
        )
    if (
        next_follow_up_from is not None
        and next_follow_up_to is not None
        and next_follow_up_from > next_follow_up_to
    ):
        raise HTTPException(
            status_code=422,
            detail="next_follow_up_from cannot be later than next_follow_up_to.",
        )

    query = db.query(Lead)

    if current_user is not None and _role_name(current_user) == "REGIONAL_MANAGER":
        query = query.join(Institution, Lead.institution_id == Institution.id)
        query = apply_geographic_scope(query, Institution, db, current_user)
    if current_user is not None and _role_name(current_user) == "EMPLOYEE":
        query = query.filter(Lead.assigned_employee_id == current_user.id)

    if lead_status:
        query = query.filter(Lead.lead_status == lead_status)

    if institution_category:
        query = query.filter(
            Lead.institution_category == institution_category
        )

    if priority:
        query = query.filter(Lead.priority == priority)

    if assigned_employee_id is not None:
        query = query.filter(
            Lead.assigned_employee_id == assigned_employee_id
        )

    if institution_id is not None:
        query = query.filter(Lead.institution_id == institution_id)

    if lead_source:
        query = query.filter(
            Lead.lead_source.ilike(f"%{lead_source.strip()}%")
        )

    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Lead.lead_name.ilike(term),
                Lead.institution_name.ilike(term),
                Lead.contact_person.ilike(term),
                Lead.email.ilike(term),
                Lead.contact_number.ilike(term)
            )
        )

    if created_from is not None:
        start = datetime.combine(
            created_from,
            time.min,
            tzinfo=ZoneInfo("Asia/Kolkata"),
        ).astimezone(timezone.utc)
        query = query.filter(Lead.created_at >= start)

    if created_to is not None:
        end_exclusive = datetime.combine(
            created_to + timedelta(days=1),
            time.min,
            tzinfo=ZoneInfo("Asia/Kolkata"),
        ).astimezone(timezone.utc)
        query = query.filter(Lead.created_at < end_exclusive)

    if next_follow_up_from is not None:
        query = query.filter(Lead.next_follow_up_date >= next_follow_up_from)

    if next_follow_up_to is not None:
        query = query.filter(Lead.next_follow_up_date <= next_follow_up_to)

    total = query.count()

    leads = (
        query.order_by(Lead.created_at.desc(), Lead.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "leads": leads
    }


def get_lead(
    db: Session,
    lead_id: int,
    current_user: User | None = None,
):
    return get_lead_or_404(db, lead_id, current_user)


def update_lead(db: Session, lead_id: int, data, current_user: User):
    lead = get_lead_or_404(db, lead_id, current_user, write=True)
    if lead.lead_status == "CONVERTED":
        raise HTTPException(status_code=400, detail="Converted leads cannot be edited.")
    old_snapshot = _lead_snapshot(lead)
    updates = data.model_dump(exclude_unset=True)
    if _role_name(current_user) == "EMPLOYEE":
        protected_fields = {"institution_id", "institution_name", "assigned_employee_id"}
        if protected_fields.intersection(updates):
            raise HTTPException(status_code=403, detail="Employees cannot change a lead's institution or assignment.")
    merged_category = updates.get("institution_category", lead.institution_category)
    merged_institution_id = updates.get("institution_id", lead.institution_id)
    merged_institution_name = updates.get("institution_name", lead.institution_name)
    if merged_institution_id is None and not merged_institution_name:
        raise HTTPException(status_code=400, detail="A lead must reference an institution or institution name.")
    validate_institution(db, merged_institution_id, merged_category)
    if _role_name(current_user) == "EMPLOYEE":
        if merged_institution_id is None:
            raise HTTPException(status_code=422, detail="Employees must keep leads linked to an assigned institution.")
        employee_institution = db.query(Institution).filter(
            Institution.id == merged_institution_id,
            Institution.assigned_employee_id == current_user.id,
        ).first()
        if employee_institution is None:
            raise HTTPException(status_code=404, detail="Institution not found.")
    if _role_name(current_user) == "REGIONAL_MANAGER":
        if merged_institution_id is None:
            raise HTTPException(status_code=422, detail="Regional Managers must keep leads linked to an institution within their assigned region.")
        linked_institution = db.query(Institution).filter(Institution.id == merged_institution_id).first()
        if linked_institution is None:
            raise HTTPException(status_code=404, detail="Institution not found.")
        ensure_geographic_access(db, Institution, linked_institution, current_user)
    if "assigned_employee_id" in updates:
        validate_employee(db, updates["assigned_employee_id"])
    identity_fields = {
        "email",
        "institution_id",
        "institution_name",
        "institution_category",
    }
    if identity_fields.intersection(updates):
        merged_email = updates.get("email", lead.email)
        check_duplicate_lead(
            db,
            merged_institution_id,
            merged_institution_name,
            merged_category,
            str(merged_email) if merged_email else None,
            exclude_id=lead.id,
        )
    for field, value in updates.items():
        if field != "lead_status":
            setattr(lead, field, value)
    try:
        db.flush()
        new_snapshot = _lead_snapshot(lead)
        changed_fields = [key for key in old_snapshot if old_snapshot[key] != new_snapshot[key]]
        if changed_fields:
            _record_lead_audit(db, actor=current_user, action="LEAD_UPDATED", lead=lead,
                description=f"Lead updated: {lead.lead_name}.",
                old_values={key: old_snapshot[key] for key in changed_fields},
                new_values={key: new_snapshot[key] for key in changed_fields})
        db.commit()
        db.refresh(lead)
        return lead
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Lead update conflicts with an existing record.")
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to update lead.")


def update_lead_status(db: Session, lead_id: int, data, current_user: User):
    lead = get_lead_or_404(db, lead_id, current_user, write=True)
    new_status = data.lead_status
    current_status = lead.lead_status
    if new_status == current_status:
        raise HTTPException(status_code=400, detail="Lead already has this status.")
    if new_status not in VALID_TRANSITIONS.get(current_status, set()):
        raise HTTPException(status_code=400, detail=f"Invalid lead status transition: {current_status} to {new_status}.")
    # Capture the previous values before mutating the ORM object so
    # the audit log accurately represents the state transition.
    old_lost_reason = lead.lost_reason
    if new_status == "LOST":
        if not data.lost_reason or not data.lost_reason.strip():
            raise HTTPException(status_code=422, detail="A reason is required when marking a lead as lost.")
    if new_status == "CONVERTED":
        raise HTTPException(status_code=400, detail="Use the dedicated lead conversion workflow.")
    if new_status == "NEW":
        check_duplicate_lead(
            db,
            lead.institution_id,
            lead.institution_name,
            lead.institution_category,
            lead.email,
            exclude_id=lead.id,
        )
    old_values = {
        "lead_status": current_status,
        "lost_reason": old_lost_reason,
    }
    if new_status == "LOST":
        lead.lost_reason = data.lost_reason.strip()
    elif new_status == "NEW":
        lead.lost_reason = None
    lead.lead_status = new_status
    try:
        _record_lead_audit(db, actor=current_user, action="LEAD_STATUS_CHANGED", lead=lead,
            description=f"Lead status changed from {current_status} to {new_status}.",
            old_values=old_values, new_values={"lead_status": new_status, "lost_reason": lead.lost_reason})
        db.commit()
        db.refresh(lead)
        return lead
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to update lead status.")


def assign_lead(db: Session, lead_id: int, employee_id: int, current_user: User):
    if _role_name(current_user) not in {"ADMIN", "MANAGEMENT", "REGIONAL_MANAGER"}:
        raise HTTPException(status_code=403, detail="You cannot reassign leads.")
    lead = get_lead_or_404(db, lead_id, current_user, write=True)
    if lead.lead_status in {"CONVERTED", "LOST"}:
        raise HTTPException(status_code=400, detail="Cannot assign a converted or lost lead.")
    validate_employee(db, employee_id)
    old_employee_id = lead.assigned_employee_id
    if old_employee_id == employee_id:
        raise HTTPException(status_code=400, detail="Lead is already assigned to this employee.")
    lead.assigned_employee_id = employee_id
    try:
        _record_lead_audit(db, actor=current_user, action="LEAD_ASSIGNED", lead=lead,
            description=f"Lead assigned to employee ID {employee_id}.",
            old_values={"assigned_employee_id": old_employee_id},
            new_values={"assigned_employee_id": employee_id})
        db.commit()
        db.refresh(lead)
        return lead
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to assign lead.")


