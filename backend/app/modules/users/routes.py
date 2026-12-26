from fastapi import APIRouter, Depends, HTTPException, status
from datetime import datetime, timezone
import re
from datetime import datetime, timezone
import re
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload
from sqlalchemy.exc import IntegrityError

from app.core.dependencies import get_db, require_roles, get_current_user
from app.core.security import hash_password

from app.modules.users.user import User
from app.modules.users.role import Role
from app.modules.users.geographic_scope import UserGeographicScope

from app.modules.users.schemas import (
    UserCreate,
    UserUpdate,
    UserStatusUpdate,
    UserResponse,
    UserListResponse,
    WhatsAppPreferencesUpdate,
)

from app.modules.audit.service import audit_service


router = APIRouter(
    prefix="/users",
    tags=["User Management"],
)


# ============================================================
# AUTHORIZATION
# ============================================================

admin_role = require_roles("ADMIN")

admin_only = Depends(admin_role)


# ============================================================
# USER SERIALIZATION
# ============================================================

def serialize_user(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        role_id=user.role_id,
        role=user.role.name,
        is_active=user.is_active,
        created_at=user.created_at,
        updated_at=user.updated_at,
        photo_url=user.photo_url,
        whatsapp_phone=user.whatsapp_phone,
        whatsapp_opt_in=user.whatsapp_opt_in,
        whatsapp_consent_at=user.whatsapp_consent_at,
    )


# ============================================================
# 1. LIST USERS
# ============================================================

@router.get(
    "",
    response_model=UserListResponse,
    dependencies=[admin_only],
)
def list_users(db: Session = Depends(get_db)):

    users = (
        db.query(User)
        .options(joinedload(User.role))
        .order_by(User.id)
        .all()
    )

    return UserListResponse(
        total=len(users),
        users=[serialize_user(user) for user in users],
    )


@router.get(
    "/roles",
    dependencies=[admin_only],
)
def list_roles(db: Session = Depends(get_db)):
    roles = db.query(Role).order_by(Role.id).all()
    return {
        "roles": [
            {"id": role.id, "name": role.name}
            for role in roles
        ],
    }


# ============================================================
# WHATSAPP CONTACT AND CONSENT â€” CURRENT USER
# Keep this route before /{user_id} so "me" is not parsed as an ID.
# ============================================================

@router.patch("/me/whatsapp", status_code=status.HTTP_200_OK)
def update_my_whatsapp_preferences(
    data: WhatsAppPreferencesUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    phone = (data.whatsapp_phone or "").strip()
    if phone:
        # Store E.164 only. Example: +919876543210.
        if not re.fullmatch(r"\+[1-9][0-9]{7,14}", phone):
            raise HTTPException(
                status_code=422,
                detail="Enter the WhatsApp number in international format, e.g. +919876543210.",
            )
        duplicate = db.query(User).filter(
            User.whatsapp_phone == phone,
            User.id != current_user.id,
        ).first()
        if duplicate:
            raise HTTPException(status_code=409, detail="This WhatsApp number is already linked to another CRM user.")
    elif data.whatsapp_opt_in:
        raise HTTPException(status_code=422, detail="Add a WhatsApp number before enabling consent.")

    current_user.whatsapp_phone = phone or None
    current_user.whatsapp_opt_in = bool(data.whatsapp_opt_in and phone)
    current_user.whatsapp_consent_at = datetime.now(timezone.utc) if current_user.whatsapp_opt_in else None
    db.commit()
    db.refresh(current_user)
    return {
        "whatsapp_phone": current_user.whatsapp_phone,
        "whatsapp_opt_in": current_user.whatsapp_opt_in,
        "whatsapp_consent_at": current_user.whatsapp_consent_at,
        "message": "WhatsApp preferences updated.",
    }


# ============================================================
# WHATSAPP CONTACT AND CONSENT â€” CURRENT USER
# Keep this route before /{user_id} so "me" is not parsed as an ID.
# ============================================================

@router.patch("/me/whatsapp", status_code=status.HTTP_200_OK)
# 2. GET USER BY ID
# ============================================================

class GeographicScopeInput(BaseModel):
    country: str | None = Field(default="India", max_length=100)
    state: str | None = Field(default=None, max_length=100)
    district: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=100)

    def validate_scope(self):
        if not any((self.country, self.state, self.district, self.city)):
            raise HTTPException(
                status_code=422,
                detail="At least one geographical field must be supplied.",
            )


@router.get("/{user_id}/geographic-scopes", dependencies=[admin_only])
def list_user_geographic_scopes(user_id: int, db: Session = Depends(get_db)):
    user = db.query(User).options(joinedload(User.role)).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    return {
        "user_id": user_id,
        "scopes": [
            {
                "id": row.id,
                "country": row.country,
                "state": row.state,
                "district": row.district,
                "city": row.city,
                "created_at": row.created_at,
            }
            for row in db.query(UserGeographicScope)
            .filter(UserGeographicScope.user_id == user_id)
            .order_by(UserGeographicScope.id)
            .all()
        ],
    }


@router.post("/{user_id}/geographic-scopes", status_code=status.HTTP_201_CREATED, dependencies=[admin_only])
def add_user_geographic_scope(
    user_id: int,
    data: GeographicScopeInput,
    db: Session = Depends(get_db),
    current_user: User = Depends(admin_role),
):
    user = db.query(User).options(joinedload(User.role)).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    if not user.role or user.role.name.upper() not in {"REGIONAL_MANAGER"}:
        raise HTTPException(status_code=422, detail="Geographical scopes can only be assigned to Regional Managers.")
    data.validate_scope()
    values = {key: (value.strip() if isinstance(value, str) and value.strip() else None)
              for key, value in data.model_dump().items()}
    if not any(values.values()):
        raise HTTPException(status_code=422, detail="A non-empty geographical scope is required.")
    row = UserGeographicScope(user_id=user_id, **values)
    try:
        db.add(row)
        db.commit()
        db.refresh(row)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="This geographical scope is already assigned.")
    return {"id": row.id, "user_id": row.user_id, **values, "created_at": row.created_at}


@router.delete("/{user_id}/geographic-scopes/{scope_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[admin_only])
def delete_user_geographic_scope(user_id: int, scope_id: int, db: Session = Depends(get_db)):
    row = db.query(UserGeographicScope).filter(
        UserGeographicScope.id == scope_id,
        UserGeographicScope.user_id == user_id,
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Geographical scope not found.")
    db.delete(row)
    db.commit()
    return None


@router.get(
    "/{user_id}",
    response_model=UserResponse,
    dependencies=[admin_only],
)
def get_user(
    user_id: int,
    db: Session = Depends(get_db),
):

    user = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(User.id == user_id)
        .first()
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    return serialize_user(user)


# ============================================================
# 3. CREATE USER
# ============================================================

@router.post(
    "",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[admin_only],
)
def create_user(
    user_data: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(admin_role),
):

    email = str(user_data.email).strip().lower()

    existing_user = (
        db.query(User)
        .filter(User.email == email)
        .first()
    )

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists.",
        )

    role = (
        db.query(Role)
        .filter(Role.id == user_data.role_id)
        .first()
    )

    if role is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid role ID.",
        )

    user = User(
        full_name=user_data.full_name.strip(),
        email=email,
        hashed_password=hash_password(user_data.password),
        role_id=role.id,
        is_active=True,
    )

    try:

        db.add(user)

        # Flush to generate the new user ID.
        db.flush()

        # Record the creation activity.
        audit_service.create_log(
            db,
            actor_id=current_user.id,
            action="USER_CREATED",
            module_name="User Management",
            entity_type="User",
            entity_id=user.id,
            description=f"User account created for {user.email}.",
            old_values=None,
            new_values={
                "full_name": user.full_name,
                "email": user.email,
                "role_id": user.role_id,
                "role": role.name,
                "is_active": user.is_active,
            },
            commit=False,
        )

        # Commit user and audit record together.
        db.commit()

        db.refresh(user)

        return serialize_user(user)

    except IntegrityError:

        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User could not be created. Check for duplicate data.",
        )


# ============================================================
# 4. UPDATE USER
# ============================================================

@router.put(
    "/{user_id}",
    response_model=UserResponse,
    dependencies=[admin_only],
)
def update_user(
    user_id: int,
    user_data: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(admin_role),
):

    user = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(User.id == user_id)
        .first()
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    updates = user_data.model_dump(exclude_unset=True)

    # Capture original values before modification.
    old_values = {
        "full_name": user.full_name,
        "email": user.email,
        "role_id": user.role_id,
        "role": user.role.name,
    }

    if "full_name" in updates and updates["full_name"] is not None:

        user.full_name = updates["full_name"].strip()

    if "email" in updates and updates["email"] is not None:

        new_email = str(updates["email"]).strip().lower()

        existing_user = (
            db.query(User)
            .filter(
                User.email == new_email,
                User.id != user_id,
            )
            .first()
        )

        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already belongs to another user.",
            )

        user.email = new_email

    if "whatsapp_phone" in updates:
        phone = (updates["whatsapp_phone"] or "").strip()
        if phone:
            if not re.fullmatch(r"\+[1-9][0-9]{7,14}", phone):
                raise HTTPException(status_code=422, detail="WhatsApp number must use international E.164 format.")
            duplicate = db.query(User).filter(User.whatsapp_phone == phone, User.id != user_id).first()
            if duplicate:
                raise HTTPException(status_code=409, detail="This WhatsApp number is already linked to another CRM user.")
        user.whatsapp_phone = phone or None
        if not phone:
            user.whatsapp_opt_in = False
            user.whatsapp_consent_at = None

    if "whatsapp_opt_in" in updates and updates["whatsapp_opt_in"] is not None:
        if updates["whatsapp_opt_in"] and not user.whatsapp_phone:
            raise HTTPException(status_code=422, detail="Add a WhatsApp number before enabling consent.")
        user.whatsapp_opt_in = bool(updates["whatsapp_opt_in"])
        user.whatsapp_consent_at = datetime.now(timezone.utc) if user.whatsapp_opt_in else None

    if "role_id" in updates and updates["role_id"] is not None:

        role = (
            db.query(Role)
            .filter(Role.id == updates["role_id"])
            .first()
        )

        if role is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid role ID.",
            )

        if (
            user.is_active
            and user.role.name == "ADMIN"
            and role.name != "ADMIN"
            and db.query(User)
            .join(Role)
            .filter(
                Role.name == "ADMIN",
                User.is_active.is_(True),
            )
            .count()
            <= 1
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The last active administrator cannot be demoted.",
            )

        user.role_id = role.id
        user.role = role

    # Capture updated values.
    new_values = {
        "full_name": user.full_name,
        "email": user.email,
        "role_id": user.role_id,
        "role": user.role.name,
    }

    # Record only actual changes.
    changed_old_values = {
        key: value
        for key, value in old_values.items()
        if value != new_values[key]
    }

    changed_new_values = {
        key: new_values[key]
        for key in changed_old_values
    }

    try:

        if changed_new_values:

            audit_service.create_log(
                db,
                actor_id=current_user.id,
                action="USER_UPDATED",
                module_name="User Management",
                entity_type="User",
                entity_id=user.id,
                description=f"User account updated for {user.email}.",
                old_values=changed_old_values,
                new_values=changed_new_values,
                commit=False,
            )

        db.commit()

        db.refresh(user)

        return serialize_user(user)

    except IntegrityError:

        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User update conflicts with existing data.",
        )


# ============================================================
# 5. UPDATE USER ACCOUNT STATUS
# ============================================================

@router.patch(
    "/{user_id}/status",
    response_model=UserResponse,
    dependencies=[admin_only],
)
def update_user_status(
    user_id: int,
    status_data: UserStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(admin_role),
):

    user = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(User.id == user_id)
        .first()
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    old_status = user.is_active

    new_status = status_data.is_active

    if user_id == current_user.id and not new_status:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account.",
        )

    if (
        old_status
        and not new_status
        and user.role.name == "ADMIN"
        and db.query(User)
        .join(Role)
        .filter(
            Role.name == "ADMIN",
            User.is_active.is_(True),
        )
        .count()
        <= 1
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The last active administrator cannot be deactivated.",
        )

    user.is_active = new_status

    try:

        if old_status != new_status:

            action = (
                "USER_ACTIVATED"
                if new_status
                else "USER_DEACTIVATED"
            )

            audit_service.create_log(
                db,
                actor_id=current_user.id,
                action=action,
                module_name="User Management",
                entity_type="User",
                entity_id=user.id,
                description=(
                    f"User account {'activated' if new_status else 'deactivated'}: "
                    f"{user.email}."
                ),
                old_values={
                    "is_active": old_status,
                },
                new_values={
                    "is_active": new_status,
                },
                commit=False,
            )

        db.commit()

        db.refresh(user)

        return serialize_user(user)

    except IntegrityError:

        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User status could not be updated.",
        )
