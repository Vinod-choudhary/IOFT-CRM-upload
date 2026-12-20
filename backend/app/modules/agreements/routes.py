from datetime import datetime, timedelta, timezone
from uuid import uuid4
import hashlib

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_db
from app.modules.agreements.models import (
    Agreement,
    AgreementAcceptance,
    AgreementEvent,
    AgreementTemplate,
)
from app.modules.agreements.schemas import (
    AcceptanceCreate,
    AgreementCreate,
    AgreementOut,
    TemplateCreate,
    TemplateOut,
)
from app.modules.institutions.institution import Institution


MANAGER_ROLES = {"ADMIN", "MANAGEMENT"}
CREATE_ROLES = MANAGER_ROLES | {"REGIONAL_MANAGER", "EMPLOYEE", "TRAINER_COORDINATOR"}

router = APIRouter(prefix="/agreements", tags=["Agreement Management"])


def _role(user) -> str:
    """Return a normalized role name for either a Role model or a string role."""
    role_value = getattr(user, "role", None)

    # User.role is a SQLAlchemy relationship to the Role model in this project.
    if role_value is not None and hasattr(role_value, "name"):
        role_value = role_value.name

    # Keep compatibility with authentication objects that expose role_name.
    if not role_value:
        role_value = getattr(user, "role_name", None)

    return str(role_value or "").strip().upper().replace("-", "_").replace(" ", "_")


def _require_role(user, allowed: set[str]) -> None:
    if _role(user) not in allowed:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to perform this agreement action",
        )


def _ensure_record_scope(item: Agreement, user, db: Session) -> None:
    role = _role(user)
    if role in MANAGER_ROLES:
        return

    institution = None
    if item.institution_id is not None:
        institution = (
            db.query(Institution)
            .filter(Institution.id == item.institution_id)
            .first()
        )

    if role == "EMPLOYEE" and institution and institution.assigned_employee_id == user.id:
        return

    if item.created_by_id == user.id and role in CREATE_ROLES:
        return

    raise HTTPException(status_code=403, detail="You do not have access to this agreement")


@router.get("/templates", response_model=list[TemplateOut])
def list_templates(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return (
        db.query(AgreementTemplate)
        .filter(AgreementTemplate.is_active.is_(True))
        .order_by(AgreementTemplate.name)
        .all()
    )


@router.post("/templates", response_model=TemplateOut, status_code=201)
def create_template(
    payload: TemplateCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    _require_role(user, MANAGER_ROLES)
    item = AgreementTemplate(**payload.model_dump(), created_by_id=user.id)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.post("/templates/{template_id}/versions", response_model=TemplateOut, status_code=201)
def version_template(
    template_id: int,
    payload: TemplateCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    _require_role(user, MANAGER_ROLES)
    old = db.query(AgreementTemplate).filter(AgreementTemplate.id == template_id).first()
    if old is None:
        raise HTTPException(status_code=404, detail="Template not found")

    old.is_active = False
    item = AgreementTemplate(
        name=payload.name,
        agreement_type=payload.agreement_type,
        body=payload.body,
        version=old.version + 1,
        created_by_id=user.id,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.get("/", response_model=list[AgreementOut])
def list_agreements(
    status_filter: str | None = None,
    institution_id: int | None = None,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    role = _role(user)
    query = db.query(Agreement)

    if role == "EMPLOYEE":
        query = (
            query.outerjoin(Institution, Agreement.institution_id == Institution.id)
            .filter(
                or_(
                    Agreement.created_by_id == user.id,
                    Institution.assigned_employee_id == user.id,
                )
            )
        )
    elif role not in MANAGER_ROLES:
        query = query.filter(Agreement.created_by_id == user.id)

    if status_filter:
        query = query.filter(Agreement.status == status_filter.strip().upper())
    if institution_id is not None:
        query = query.filter(Agreement.institution_id == institution_id)

    return query.order_by(Agreement.created_at.desc()).limit(500).all()


@router.post("/", response_model=AgreementOut, status_code=201)
def create_agreement(
    payload: AgreementCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    _require_role(user, CREATE_ROLES)
    data = payload.model_dump()
    template = None

    if data["template_id"] is not None:
        template = (
            db.query(AgreementTemplate)
            .filter(
                AgreementTemplate.id == data["template_id"],
                AgreementTemplate.is_active.is_(True),
            )
            .first()
        )
        if template is None:
            raise HTTPException(status_code=404, detail="Active template not found")
        if template.agreement_type != data["agreement_type"]:
            raise HTTPException(status_code=400, detail="Template type does not match agreement type")

    institution = None
    if data["institution_id"] is not None:
        institution = (
            db.query(Institution)
            .filter(Institution.id == data["institution_id"])
            .first()
        )
        if institution is None:
            raise HTTPException(status_code=404, detail="Institution not found")

    if _role(user) == "EMPLOYEE" and data["institution_id"] is not None:
        if institution.assigned_employee_id != user.id:
            raise HTTPException(
                status_code=403,
                detail="You can only create agreements for institutions assigned to you",
            )

    item = Agreement(
        agreement_uid=f"IOFT-AGR-{datetime.now(timezone.utc):%Y%m%d}-{uuid4().hex[:8].upper()}",
        **data,
        template_version=template.version if template else None,
        created_by_id=user.id,
    )
    db.add(item)
    db.flush()
    db.add(
        AgreementEvent(
            agreement_id=item.id,
            event_type="CREATED",
            actor_id=user.id,
            details={"status": "DRAFT"},
        )
    )
    db.commit()
    db.refresh(item)
    return item


@router.post("/{agreement_id}/submit", response_model=AgreementOut)
def submit_agreement(
    agreement_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    item = (
        db.query(Agreement)
        .filter(Agreement.id == agreement_id)
        .with_for_update()
        .first()
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Agreement not found")

    _require_role(user, MANAGER_ROLES)
    _ensure_record_scope(item, user, db)
    if item.status != "DRAFT":
        raise HTTPException(status_code=409, detail="Only draft agreements can be submitted")

    item.status = "PENDING_ACCEPTANCE"
    db.add(AgreementEvent(agreement_id=item.id, event_type="SUBMITTED", actor_id=user.id))
    db.commit()
    db.refresh(item)
    return item


@router.post("/{agreement_id}/accept", response_model=AgreementOut)
def accept_agreement(
    agreement_id: int,
    payload: AcceptanceCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    item = (
        db.query(Agreement)
        .filter(Agreement.id == agreement_id)
        .with_for_update()
        .first()
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Agreement not found")

    _require_role(user, MANAGER_ROLES)
    _ensure_record_scope(item, user, db)
    if item.status != "PENDING_ACCEPTANCE":
        raise HTTPException(status_code=409, detail="Agreement is not awaiting acceptance")
    if not payload.confirm_exact_version:
        raise HTTPException(status_code=400, detail="Explicit confirmation of the displayed version is required")

    existing_acceptance = (
        db.query(AgreementAcceptance)
        .filter(AgreementAcceptance.agreement_id == item.id)
        .first()
    )
    if existing_acceptance is not None:
        raise HTTPException(status_code=409, detail="Acceptance already recorded")

    version_hash = hashlib.sha256(item.content_snapshot.encode("utf-8")).hexdigest()
    acceptance = AgreementAcceptance(
        agreement_id=item.id,
        representative_name=payload.representative_name,
        representative_email=payload.representative_email,
        acceptance_method=payload.acceptance_method,
        accepted_version=version_hash,
        evidence_reference=payload.evidence_reference,
        recorded_by_id=user.id,
    )
    db.add(acceptance)
    item.status = "ACCEPTED"
    db.add(
        AgreementEvent(
            agreement_id=item.id,
            event_type="ACCEPTED",
            actor_id=user.id,
            details={
                "accepted_version_sha256": version_hash,
                "method": payload.acceptance_method,
            },
        )
    )
    db.commit()
    db.refresh(item)
    return item


@router.post("/{agreement_id}/reject", response_model=AgreementOut)
def reject_agreement(
    agreement_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    item = (
        db.query(Agreement)
        .filter(Agreement.id == agreement_id)
        .with_for_update()
        .first()
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Agreement not found")

    _require_role(user, MANAGER_ROLES)
    _ensure_record_scope(item, user, db)
    if item.status != "PENDING_ACCEPTANCE":
        raise HTTPException(status_code=409, detail="Only pending agreements can be rejected")

    item.status = "REJECTED"
    db.add(AgreementEvent(agreement_id=item.id, event_type="REJECTED", actor_id=user.id))
    db.commit()
    db.refresh(item)
    return item


@router.post("/{agreement_id}/renew", response_model=AgreementOut, status_code=201)
def renew_agreement(
    agreement_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    source = db.query(Agreement).filter(Agreement.id == agreement_id).with_for_update().first()
    if source is None:
        raise HTTPException(status_code=404, detail="Agreement not found")

    _require_role(user, MANAGER_ROLES)
    _ensure_record_scope(source, user, db)
    if source.status not in {"ACCEPTED", "EXPIRED"}:
        raise HTTPException(status_code=409, detail="Only accepted or expired agreements can be renewed")

    source.status = "RENEWAL_PENDING"
    renewed = Agreement(
        agreement_uid=f"IOFT-AGR-{datetime.now(timezone.utc):%Y%m%d}-{uuid4().hex[:8].upper()}",
        title=source.title,
        agreement_type=source.agreement_type,
        template_id=source.template_id,
        template_version=source.template_version,
        institution_id=source.institution_id,
        collaboration_type=source.collaboration_type,
        collaboration_id=source.collaboration_id,
        status="DRAFT",
        content_snapshot=source.content_snapshot,
        expiry_date=None,
        created_by_id=user.id,
    )
    db.add(renewed)
    db.flush()
    db.add(
        AgreementEvent(
            agreement_id=source.id,
            event_type="RENEWAL_INITIATED",
            actor_id=user.id,
            details={"renewal_agreement_id": renewed.id},
        )
    )
    db.add(
        AgreementEvent(
            agreement_id=renewed.id,
            event_type="CREATED_FROM_RENEWAL",
            actor_id=user.id,
            details={"previous_agreement_id": source.id},
        )
    )
    db.commit()
    db.refresh(renewed)
    return renewed


@router.post("/{agreement_id}/terminate", response_model=AgreementOut)
def terminate_agreement(
    agreement_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    item = (
        db.query(Agreement)
        .filter(Agreement.id == agreement_id)
        .with_for_update()
        .first()
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Agreement not found")

    _require_role(user, MANAGER_ROLES)
    _ensure_record_scope(item, user, db)
    if item.status not in {"ACCEPTED", "EXPIRED", "RENEWAL_PENDING"}:
        raise HTTPException(
            status_code=409,
            detail="This agreement cannot be terminated in its current status",
        )

    item.status = "TERMINATED"
    db.add(AgreementEvent(agreement_id=item.id, event_type="TERMINATED", actor_id=user.id))
    db.commit()
    db.refresh(item)
    return item


@router.get("/reports/summary")
def agreement_report_summary(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    _require_role(user, MANAGER_ROLES)
    rows = db.query(Agreement.status, func.count(Agreement.id)).group_by(Agreement.status).all()
    total = sum(count for _, count in rows)
    now = datetime.now(timezone.utc)
    expiring_count = (
        db.query(Agreement)
        .filter(
            Agreement.expiry_date.isnot(None),
            Agreement.expiry_date >= now,
            Agreement.expiry_date <= now + timedelta(days=30),
            Agreement.status == "ACCEPTED",
        )
        .count()
    )
    return {
        "total": total,
        "by_status": {status: count for status, count in rows},
        "expiring_within_30_days": expiring_count,
    }


@router.get("/{agreement_id}/history")
def agreement_history(
    agreement_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    item = db.query(Agreement).filter(Agreement.id == agreement_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Agreement not found")

    _ensure_record_scope(item, user, db)
    return (
        db.query(AgreementEvent)
        .filter(AgreementEvent.agreement_id == agreement_id)
        .order_by(AgreementEvent.created_at.asc())
        .all()
    )
