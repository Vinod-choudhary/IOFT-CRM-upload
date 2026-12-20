from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_roles
from app.core.geographic_access import ensure_geographic_access, role_name
from app.modules.institutions.institution import Institution
from app.modules.institutions.contact_schemas import (
    InstitutionContactCreate,
    InstitutionContactUpdate,
    InstitutionContactResponse,
    InstitutionContactListResponse,
)
from app.modules.institutions import contact_service


router = APIRouter(
    prefix="/institutions/{institution_id}/contacts",
    tags=["Institution Contacts"],
)


CONTACT_ROLES = (
    "ADMIN",
    "MANAGEMENT",
    "EMPLOYEE",
    "REGIONAL_MANAGER",
)

contact_access = Depends(require_roles(*CONTACT_ROLES))


def authorize_institution_scope(db: Session, institution_id: int, current_user) -> Institution:
    """Authorize access to the parent institution before contact operations.

    Admin and Management have organization-wide access. Regional Managers are
    restricted by their configured geographic scopes. Employees can access
    only institutions assigned directly to them. Trainer Coordinators are
    intentionally excluded until an institution-assignment relationship is
    defined for that role.
    """
    institution = (
        db.query(Institution)
        .filter(Institution.id == institution_id)
        .first()
    )
    if institution is None:
        raise HTTPException(status_code=404, detail="Institution not found.")

    role = role_name(current_user)
    if role in {"ADMIN", "MANAGEMENT"}:
        return institution
    if role == "REGIONAL_MANAGER":
        ensure_geographic_access(db, Institution, institution, current_user)
        return institution
    if role == "EMPLOYEE":
        if institution.assigned_employee_id != current_user.id:
            raise HTTPException(status_code=404, detail="Institution not found.")
        return institution

    raise HTTPException(status_code=403, detail="You do not have access to this institution.")


@router.post(
    "",
    response_model=InstitutionContactResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_institution_contact(
    institution_id: int,
    contact_data: InstitutionContactCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*CONTACT_ROLES)),
):
    authorize_institution_scope(db, institution_id, current_user)
    return contact_service.create_contact(
        db=db,
        institution_id=institution_id,
        data=contact_data,
        request=request,
        current_user=current_user,
    )


@router.get(
    "",
    response_model=InstitutionContactListResponse,
    dependencies=[contact_access],
)
def list_institution_contacts(
    institution_id: int,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    search: str | None = Query(default=None, max_length=150),
    include_archived: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*CONTACT_ROLES)),
):
    authorize_institution_scope(db, institution_id, current_user)
    return contact_service.list_contacts(
        db=db,
        institution_id=institution_id,
        skip=skip,
        limit=limit,
        search=search,
        include_archived=include_archived,
    )


@router.get(
    "/{contact_id}",
    response_model=InstitutionContactResponse,
    dependencies=[contact_access],
)
def get_institution_contact(
    institution_id: int,
    contact_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*CONTACT_ROLES)),
):
    authorize_institution_scope(db, institution_id, current_user)
    return contact_service.get_contact(
        db=db,
        institution_id=institution_id,
        contact_id=contact_id,
    )


@router.put(
    "/{contact_id}",
    response_model=InstitutionContactResponse,
)
def update_institution_contact(
    institution_id: int,
    contact_id: int,
    contact_data: InstitutionContactUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*CONTACT_ROLES)),
):
    authorize_institution_scope(db, institution_id, current_user)
    return contact_service.update_contact(
        db=db,
        institution_id=institution_id,
        contact_id=contact_id,
        data=contact_data,
        request=request,
        current_user=current_user,
    )


@router.patch(
    "/{contact_id}/archive",
    response_model=InstitutionContactResponse,
)
def archive_institution_contact(
    institution_id: int,
    contact_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*CONTACT_ROLES)),
):
    authorize_institution_scope(db, institution_id, current_user)
    return contact_service.archive_contact(
        db=db,
        institution_id=institution_id,
        contact_id=contact_id,
        request=request,
        current_user=current_user,
    )


@router.patch(
    "/{contact_id}/restore",
    response_model=InstitutionContactResponse,
)
def restore_institution_contact(
    institution_id: int,
    contact_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*CONTACT_ROLES)),
):
    authorize_institution_scope(db, institution_id, current_user)
    return contact_service.restore_contact(
        db=db,
        institution_id=institution_id,
        contact_id=contact_id,
        request=request,
        current_user=current_user,
    )