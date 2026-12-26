from datetime import datetime, timedelta, timezone
import logging

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)
from fastapi.security import HTTPAuthorizationCredentials

from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.core.dependencies import (
    get_db,
    get_current_user,
    bearer_scheme,
    hash_access_token,
    require_roles,
)

from app.core.security import hash_password, verify_password
from app.core.jwt import create_access_token, decode_access_token

from app.modules.users.user import User
from app.modules.users.role import Role
from app.modules.auth.password_reset_request import PasswordResetRequest
from app.modules.notifications.service import notification_service
from app.modules.notifications.email_outbox_service import enqueue_email
from app.core.config import settings
from app.modules.auth.token_revocation import RevokedToken

from app.modules.auth.schemas import (
    LoginRequest,
    LoginResponse,
    UserLoginResponse,
    MyProfileUpdate,
    ChangePasswordRequest,
    PasswordRecoveryOptionsRequest,
    PasswordRecoveryOptionsResponse,
    ForgotPasswordRequest,
    AdminPasswordResetRequest,
)

from app.modules.audit.service import audit_service
from sqlalchemy import text


# ============================================================
# LOGGER CONFIGURATION
# ============================================================

logger = logging.getLogger("ioft_crm.authentication")


# ============================================================
# AUTHENTICATION ROUTER
# ============================================================

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


# ============================================================
# 1. USER LOGIN
# ============================================================

@router.post(
    "/login",
    response_model=LoginResponse,
    status_code=status.HTTP_200_OK,
)
def login(
    credentials: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Authenticate a user and return a JWT access token.

    Workflow:
        1. Normalize email.
        2. Retrieve user.
        3. Verify password.
        4. Check account status.
        5. Verify assigned role.
        6. Generate JWT access token.
        7. Include token_version in JWT.
        8. Record successful login activity.
        9. Return login response.

    Security:
        - Passwords are never stored in audit logs.
        - Raw JWT tokens are never stored in audit logs.
        - JWT includes the user's token_version.
    """

    # STEP 1: NORMALIZE EMAIL

    email = str(credentials.email).strip().lower()

    # STEP 2: RETRIEVE USER

    user = (
        db.query(User)
        .filter(User.email == email)
        .first()
    )

    # STEP 3: VERIFY USER CREDENTIALS

    if user is None or not verify_password(
        credentials.password,
        user.hashed_password,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
        )

    # STEP 4: CHECK ACCOUNT STATUS

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is inactive.",
        )

    # STEP 5: VERIFY ASSIGNED ROLE

    if user.role is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No role is assigned to this account.",
        )

    # STEP 6: GENERATE ACCESS TOKEN

    access_token = create_access_token(
        data={
            "sub": str(user.id),
            "role": user.role.name,
            "token_version": user.token_version,
        }
    )

    # STEP 7: CAPTURE REQUEST INFORMATION

    client_ip = (
        request.client.host
        if request.client
        else None
    )

    user_agent = request.headers.get("user-agent")

    # STEP 8: RECORD SUCCESSFUL LOGIN

    try:
        audit_service.create_log(
            db,
            actor_id=user.id,
            action="LOGIN",
            module_name="Authentication",
            entity_type="User",
            entity_id=user.id,
            description=(
                f"Successful login for user {user.email}."
            ),
            old_values=None,
            new_values={
                "email": user.email,
                "role": user.role.name,
                "login_status": "SUCCESS",
            },
            ip_address=client_ip,
            user_agent=user_agent,
            commit=True,
        )

    except Exception:
        logger.exception(
            "Unable to record successful login audit event."
        )

    # STEP 9: RETURN LOGIN RESPONSE

    return LoginResponse(
        access_token=access_token,
        token_type="bearer",
        user=UserLoginResponse(
            id=user.id,
            full_name=user.full_name,
            email=user.email,
            role=user.role.name,
            photo_url=user.photo_url,
            phone=user.phone,
            alternate_phone=user.alternate_phone,
            city=user.city,
            state=user.state,
            country=user.country,
            address=user.address,
        ),
    )


# ============================================================
# 2. GET CURRENT USER PROFILE
# ============================================================

@router.get(
    "/me",
    response_model=UserLoginResponse,
    status_code=status.HTTP_200_OK,
)
def get_my_profile(
    current_user: User = Depends(get_current_user),
):
    """
    Return the profile of the currently authenticated user.

    Authentication checks:
        - JWT validity.
        - Token revocation.
        - User existence.
        - Account active status.
        - Token version validation.
    """

    return UserLoginResponse(
        id=current_user.id,
        full_name=current_user.full_name,
        email=current_user.email,
        role=current_user.role.name,
        photo_url=current_user.photo_url,
        phone=current_user.phone,
        alternate_phone=current_user.alternate_phone,
        city=current_user.city,
        state=current_user.state,
        country=current_user.country,
        address=current_user.address,
    )


@router.patch(
    "/me",
    response_model=UserLoginResponse,
    status_code=status.HTTP_200_OK,
)
def update_my_profile(
    data: MyProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Persist the authenticated user's own editable personal information."""
    values = data.model_dump(exclude_unset=True)

    # Trainer identity changes must continue through the existing verification
    # and approval workflow; this endpoint must not bypass that safeguard.
    role_name = (current_user.role.name if current_user.role else "").strip().upper()
    if role_name == "TRAINER":
        restricted_changes = [
            field for field in ("full_name", "phone")
            if field in values and values[field] != getattr(current_user, field, None)
        ]
        if restricted_changes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Trainers must submit full-name or primary-phone changes "
                    "through the identity verification and administrator approval workflow."
                ),
            )

    for field, value in values.items():
        setattr(current_user, field, value)

    try:
        db.add(current_user)
        db.commit()
        db.refresh(current_user)
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to save personal profile for user_id=%s", current_user.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Your profile could not be saved. Please try again.",
        )

    return UserLoginResponse(
        id=current_user.id,
        full_name=current_user.full_name,
        email=current_user.email,
        role=current_user.role.name,
        photo_url=current_user.photo_url,
        phone=current_user.phone,
        alternate_phone=current_user.alternate_phone,
        city=current_user.city,
        state=current_user.state,
        country=current_user.country,
        address=current_user.address,
    )


# ============================================================
# 3. CHANGE USER PASSWORD
# ============================================================

@router.post(
    "/change-password",
    status_code=status.HTTP_200_OK,
)
def change_password(
    password_data: ChangePasswordRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Change the password of the currently authenticated user.

    Workflow:
        1. Verify current password.
        2. Reject reuse of the current password.
        3. Hash the new password.
        4. Update the user's password.
        5. Increment token_version.
        6. Record password-change audit activity.
        7. Commit both changes together.

    Security:
        - Plain-text passwords are never stored.
        - Passwords are never written to audit logs.
        - Incrementing token_version invalidates existing JWT sessions.
        - The user must log in again after changing the password.
    """

    # STEP 1: VERIFY CURRENT PASSWORD

    if not verify_password(
        password_data.current_password,
        current_user.hashed_password,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    # STEP 2: PREVENT REUSING THE CURRENT PASSWORD

    if verify_password(
        password_data.new_password,
        current_user.hashed_password,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from the current password.",
        )

    # STEP 3: CAPTURE REQUEST INFORMATION

    client_ip = (
        request.client.host
        if request.client
        else None
    )

    user_agent = request.headers.get("user-agent")

    # STEP 4: UPDATE PASSWORD AND TOKEN VERSION

    old_token_version = current_user.token_version

    try:
        current_user.hashed_password = hash_password(
            password_data.new_password
        )

        current_user.token_version = old_token_version + 1

        db.add(current_user)

        # STEP 5: RECORD PASSWORD CHANGE IN AUDIT LOG

        audit_service.create_log(
            db,
            actor_id=current_user.id,
            action="PASSWORD_CHANGE",
            module_name="Authentication",
            entity_type="User",
            entity_id=current_user.id,
            description=(
                f"Password changed successfully for user "
                f"{current_user.email}."
            ),
            old_values={
                "token_version": old_token_version,
            },
            new_values={
                "token_version": current_user.token_version,
                "password_changed": True,
                "sessions_invalidated": True,
            },
            ip_address=client_ip,
            user_agent=user_agent,
            commit=False,
        )

        # STEP 6: COMMIT PASSWORD AND AUDIT RECORD TOGETHER

        db.commit()

    except SQLAlchemyError:
        db.rollback()

        logger.exception(
            "Database error while changing user password."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to change password.",
        )

    except Exception:
        db.rollback()

        logger.exception(
            "Unexpected error while changing user password."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to change password.",
        )

    # STEP 7: RETURN SUCCESS RESPONSE

    return {
        "message": (
            "Password changed successfully. "
            "Please log in again."
        ),
        "password_changed": True,
        "sessions_invalidated": True,
    }


# ============================================================
# 4. USER LOGOUT
# ============================================================

@router.post(
    "/logout",
    status_code=status.HTTP_200_OK,
)
def logout(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(
        bearer_scheme
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Log out the currently authenticated user.

    Workflow:
        1. Retrieve the current JWT.
        2. Verify its expiration information.
        3. Generate a SHA-256 token fingerprint.
        4. Store the revoked token in PostgreSQL.
        5. Record logout activity in the audit log.
        6. Commit both operations together.

    Security:
        - Raw JWT is never stored in the database.
        - Only the SHA-256 token fingerprint is stored.
        - Logout revokes the current token.
        - The token cannot be reused after revocation.
    """

    # STEP 1: EXTRACT CURRENT JWT

    token = credentials.credentials

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token is required.",
        )

    # STEP 2: DECODE TOKEN

    payload = decode_access_token(token)

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication credentials.",
        )

    # STEP 3: GET TOKEN EXPIRATION

    token_expiration = payload.get("exp")

    if token_expiration is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expiration information is missing.",
        )

    try:
        expires_at = datetime.fromtimestamp(
            float(token_expiration),
            tz=timezone.utc,
        )

    except (
        TypeError,
        ValueError,
        OverflowError,
        OSError,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token expiration information.",
        )

    # STEP 4: GENERATE TOKEN FINGERPRINT

    token_hash = hash_access_token(token)

    # STEP 5: CAPTURE REQUEST INFORMATION

    client_ip = (
        request.client.host
        if request.client
        else None
    )

    user_agent = request.headers.get("user-agent")

    # STEP 6: REVOKE TOKEN AND RECORD AUDIT ACTIVITY

    try:
        revoked_token = RevokedToken(
            token_hash=token_hash,
            user_id=current_user.id,
            expires_at=expires_at,
            revoked_at=datetime.now(timezone.utc),
            created_at=datetime.now(timezone.utc),
        )

        db.add(revoked_token)

        # ADD LOGOUT AUDIT RECORD

        audit_service.create_log(
            db,
            actor_id=current_user.id,
            action="LOGOUT",
            module_name="Authentication",
            entity_type="User",
            entity_id=current_user.id,
            description=(
                f"User {current_user.email} logged out successfully."
            ),
            old_values=None,
            new_values={
                "email": current_user.email,
                "logout_status": "SUCCESS",
                "token_revoked": True,
            },
            ip_address=client_ip,
            user_agent=user_agent,
            commit=False,
        )

        # COMMIT BOTH OPERATIONS

        db.commit()

    except SQLAlchemyError:
        db.rollback()

        logger.exception(
            "Database error while processing user logout."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to complete logout.",
        )

    except Exception:
        db.rollback()

        logger.exception(
            "Unexpected error while processing user logout."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to complete logout.",
        )

    # STEP 7: RETURN LOGOUT RESPONSE

    return {
        "message": "Successfully logged out.",
        "token_revoked": True,
    }

# ============================================================
# 5. PASSWORD RECOVERY OPTIONS
# ============================================================

@router.post(
    "/password-recovery-options",
    response_model=PasswordRecoveryOptionsResponse,
    status_code=status.HTTP_200_OK,
)
def password_recovery_options(
    payload: PasswordRecoveryOptionsRequest,
    db: Session = Depends(get_db),
):
    """Return recovery methods allowed for the supplied account."""
    email = str(payload.email).strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if user is None or not user.is_active or user.role is None:
        # Do not reveal whether an account exists.
        return {"methods": ["EMAIL", "CRM_NOTIFICATION"]}
    if user.role.name.strip().upper() == "ADMIN":
        return {"methods": ["EMAIL"]}
    return {"methods": ["EMAIL", "CRM_NOTIFICATION"]}


# ============================================================
# 6. REQUEST PASSWORD RECOVERY
# ============================================================

@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Create an administrator-mediated password recovery request."""
    generic_response = {
        "message": "If the account is eligible, a password recovery request has been sent to the administrators."
    }
    email = str(payload.email).strip().lower()
    method = payload.method.strip().upper()
    user = db.query(User).filter(User.email == email).first()
    if user is None or not user.is_active or user.role is None:
        return generic_response

    # Admin accounts may only use the email recovery channel.
    if user.role.name.strip().upper() == "ADMIN" and method != "EMAIL":
        return generic_response

    now = datetime.now(timezone.utc)
    recent_query = db.query(PasswordResetRequest).filter(
        PasswordResetRequest.requested_at >= now - timedelta(minutes=30),
    )
    # TEMPORARY DIAGNOSTIC: inspect the exact database connection used by this request.
    try:
        live_db_info = db.execute(text(
            """
            SELECT
                current_database() AS database_name,
                current_user AS database_user,
                inet_server_addr() AS server_address,
                inet_server_port() AS server_port,
                current_schema() AS schema_name,
                current_setting('search_path') AS search_path,
                to_regclass('public.password_reset_requests') AS public_reset_table,
                to_regclass('password_reset_requests') AS visible_reset_table
            """
        )).fetchone()
        logger.error("PASSWORD RESET DB DIAGNOSTIC: %s", live_db_info)
    except Exception:
        logger.exception("PASSWORD RESET DB DIAGNOSTIC QUERY FAILED.")
        raise

    recent_user_count = recent_query.filter(PasswordResetRequest.user_id == user.id).count()
    client_ip = request.client.host if request.client else None
    recent_ip_count = (
        recent_query.filter(PasswordResetRequest.request_ip == client_ip).count()
        if client_ip else 0
    )
    if recent_user_count >= 3 or recent_ip_count >= 10:
        return generic_response

    admins = (
        db.query(User)
        .join(Role, User.role_id == Role.id)
        .filter(Role.name == "ADMIN", User.is_active.is_(True))
        .all()
    )
    if not admins:
        logger.error("Password recovery request could not be routed: no active administrators.")
        return generic_response

    reset_request = PasswordResetRequest(
        user_id=user.id,
        method=method,
        status="PENDING",
        requested_at=now,
        expires_at=now + timedelta(hours=24),
        request_ip=request.client.host if request.client else None,
        user_agent=(request.headers.get("user-agent") or "")[:500] or None,
    )
    try:
        db.add(reset_request)
        db.flush()
        display_role = user.role.name.replace("_", " ").title()
        admin_url = f"{settings.FRONTEND_BASE_URL}/admin/password-reset-requests/{reset_request.id}"
        if method == "EMAIL":
            subject = f"IOFT CRM - Password reset request #{reset_request.id}"
            body = (
                "A password reset has been requested for an IOFT CRM account.\n\n"
                f"User: {user.full_name}\nRole: {display_role}\n"
                f"Email: {user.email}\nRequest ID: {reset_request.id}\n\n"
                "Sign in with an administrator account to review and complete this request:\n"
                f"{admin_url}\n\n"
                "This request expires in 24 hours. Do not forward this message outside IOFT.\n"
            )
            for admin in admins:
                enqueue_email(db, recipient=admin.email, subject=subject, body=body)
        elif method == "CRM_NOTIFICATION":
            for admin in admins:
                notification_service.create_notification(
                    db,
                    recipient_user_id=admin.id,
                    title="Password reset approval required",
                    message=(
                        f"{user.full_name} ({display_role}) has requested a password reset. "
                        "Review this request before changing the account password."
                    ),
                    category="PASSWORD_RESET",
                    related_entity_type="PASSWORD_RESET_REQUEST",
                    related_entity_id=reset_request.id,
                    dedupe_key=f"PASSWORD_RESET_REQUEST:{reset_request.id}:ADMIN:{admin.id}",
                )
        audit_service.create_log(
            db,
            actor_id=user.id,
            action="PASSWORD_RESET_REQUESTED",
            module_name="Authentication",
            entity_type="PasswordResetRequest",
            entity_id=reset_request.id,
            description="A password recovery request was submitted.",
            new_values={"method": method, "status": "PENDING", "role": display_role},
            ip_address=reset_request.request_ip,
            user_agent=reset_request.user_agent,
            commit=False,
        )
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Unable to create password recovery request.")
        # Keep the public response generic.
    return generic_response


# ============================================================
# 7. ADMINISTRATOR PASSWORD RESET REQUESTS
# ============================================================

@router.get("/password-reset-requests", status_code=status.HTTP_200_OK)
def list_password_reset_requests(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN")),
):
    requests = (
        db.query(PasswordResetRequest)
        .filter(PasswordResetRequest.status == "PENDING")
        .order_by(PasswordResetRequest.requested_at.desc())
        .all()
    )
    now = datetime.now(timezone.utc)
    result = []
    for item in requests:
        if item.expires_at <= now:
            item.status = "EXPIRED"
            continue
        result.append({
            "id": item.id,
            "user_id": item.user_id,
            "full_name": item.user.full_name,
            "email": item.user.email,
            "role": item.user.role.name if item.user.role else "UNKNOWN",
            "method": item.method,
            "status": item.status,
            "requested_at": item.requested_at,
            "expires_at": item.expires_at,
        })
    db.commit()
    return {"requests": result, "total": len(result)}


@router.get("/password-reset-requests/{request_id}", status_code=status.HTTP_200_OK)
def get_password_reset_request(
    request_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN")),
):
    item = db.query(PasswordResetRequest).filter(PasswordResetRequest.id == request_id).first()
    if item is None or item.status != "PENDING" or item.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=404, detail="Password reset request not found or expired.")
    return {
        "id": item.id,
        "user_id": item.user_id,
        "full_name": item.user.full_name,
        "email": item.user.email,
        "role": item.user.role.name if item.user.role else "UNKNOWN",
        "method": item.method,
        "status": item.status,
        "requested_at": item.requested_at,
        "expires_at": item.expires_at,
    }


@router.post("/password-reset-requests/{request_id}/reset", status_code=status.HTTP_200_OK)
def complete_admin_password_reset(
    request_id: int,
    payload: AdminPasswordResetRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN")),
):
    item = (
        db.query(PasswordResetRequest)
        .filter(PasswordResetRequest.id == request_id)
        .with_for_update()
        .first()
    )
    now = datetime.now(timezone.utc)
    if item is None or item.status != "PENDING" or item.expires_at <= now:
        raise HTTPException(status_code=404, detail="Password reset request not found or expired.")
    target_user = db.query(User).filter(User.id == item.user_id).with_for_update().first()
    if target_user is None or not target_user.is_active:
        raise HTTPException(status_code=409, detail="The requested account is no longer active.")
    try:
        target_user.hashed_password = hash_password(payload.new_password)
        target_user.token_version += 1
        item.status = "COMPLETED"
        item.completed_at = now
        item.completed_by_user_id = current_user.id
        audit_service.create_log(
            db,
            actor_id=current_user.id,
            action="ADMIN_PASSWORD_RESET",
            module_name="Authentication",
            entity_type="User",
            entity_id=target_user.id,
            description=f"Administrator reset the password for {target_user.email}.",
            old_values=None,
            new_values={"password_reset": True, "sessions_invalidated": True, "request_id": item.id},
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            commit=False,
        )
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Administrator password reset failed for request %s.", request_id)
        raise HTTPException(status_code=500, detail="Unable to reset the account password.")
    return {
        "message": "The account password was reset successfully. The user must sign in again.",
        "user_id": target_user.id,
        "sessions_invalidated": True,
    }
