from datetime import datetime, timezone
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
)

from app.core.security import hash_password, verify_password
from app.core.jwt import create_access_token, decode_access_token

from app.modules.users.user import User
from app.modules.auth.token_revocation import RevokedToken

from app.modules.auth.schemas import (
    LoginRequest,
    LoginResponse,
    UserLoginResponse,
    ChangePasswordRequest,
)

from app.modules.audit.service import audit_service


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