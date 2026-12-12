from typing import Callable, Generator
import hashlib

from fastapi import (
    Depends,
    HTTPException,
    status,
)
from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials,
)
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.database.session import SessionLocal
from app.database.models import User, RevokedToken
from app.core.jwt import decode_access_token


# ==========================================================
# 1. AUTHENTICATION CONFIGURATION
# ==========================================================

# HTTP Bearer authentication:
# - Accepts JWT tokens from Swagger.
# - Accepts JWT tokens from the React frontend.
# - Does not automatically generate an error when the token
#   is missing; get_current_user handles that consistently.

bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="JWT Authentication",
    description="Enter your JWT access token. Do not include the word Bearer.",
)


# ==========================================================
# 2. STANDARD AUTHENTICATION ERRORS
# ==========================================================

def authentication_exception() -> HTTPException:
    """
    Return a consistent 401 Unauthorized response.
    """

    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication credentials.",
        headers={
            "WWW-Authenticate": "Bearer"
        },
    )


# ==========================================================
# 3. DATABASE SESSION DEPENDENCY
# ==========================================================

def get_db() -> Generator[Session, None, None]:
    """
    Provide a SQLAlchemy database session to API endpoints.

    A separate session is created for each request and
    automatically closed after the request completes.

    This dependency is used throughout the application.
    """

    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()


# ==========================================================
# 4. TOKEN HASHING
# ==========================================================

def hash_access_token(token: str) -> str:
    """
    Generate a SHA-256 fingerprint of the JWT.

    Raw JWT tokens are never stored in the database.
    """

    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


# ==========================================================
# 5. CURRENT USER AUTHENTICATION
# ==========================================================

def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    ),
    db: Session = Depends(get_db),
) -> User:
    """
    Authenticate the current request using a JWT access token.

    Authentication workflow:

    1. Check whether a Bearer token was provided.
    2. Decode and validate the JWT.
    3. Extract the user ID from the token subject.
    4. Check whether the token has been revoked.
    5. Retrieve the corresponding user from PostgreSQL.
    6. Verify that the user exists.
    7. Verify that the user account is active.
    8. Verify the JWT token version.
    9. Return the authenticated User object.

    All protected API endpoints can reuse this dependency.
    """

    # ------------------------------------------------------
    # STEP 1: Check whether the Authorization header exists.
    # ------------------------------------------------------

    if credentials is None:
        raise authentication_exception()

    # ------------------------------------------------------
    # STEP 2: Extract the JWT access token.
    # ------------------------------------------------------

    token = credentials.credentials

    if not token:
        raise authentication_exception()

    # ------------------------------------------------------
    # STEP 3: Decode and validate the JWT.
    # ------------------------------------------------------

    payload = decode_access_token(token)

    if not isinstance(payload, dict):
        raise authentication_exception()

    # ------------------------------------------------------
    # STEP 4: Extract the user ID from the JWT subject.
    # ------------------------------------------------------

    user_id = payload.get("sub")

    if user_id is None:
        raise authentication_exception()

    try:
        user_id = int(user_id)

    except (TypeError, ValueError):
        raise authentication_exception()

    if user_id <= 0:
        raise authentication_exception()

    # ------------------------------------------------------
    # STEP 5: Check whether the JWT has been revoked.
    # ------------------------------------------------------

    token_hash = hash_access_token(token)

    try:
        revoked_token = (
            db.query(RevokedToken)
            .filter(
                RevokedToken.token_hash == token_hash
            )
            .first()
        )

    except SQLAlchemyError:
        # Do not allow authentication when revocation
        # status cannot be verified.
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to verify authentication credentials.",
        )

    if revoked_token is not None:
        raise authentication_exception()

    # ------------------------------------------------------
    # STEP 6: Retrieve the user from the database.
    # ------------------------------------------------------

    try:
        user = (
            db.query(User)
            .filter(User.id == user_id)
            .first()
        )

    except SQLAlchemyError:
        # Do not expose internal database errors to clients.
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to verify the authenticated user.",
        )

    # ------------------------------------------------------
    # STEP 7: Verify that the user exists.
    # ------------------------------------------------------

    if user is None:
        raise authentication_exception()

    # ------------------------------------------------------
    # STEP 8: Verify that the user account is active.
    # ------------------------------------------------------

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is inactive. Please contact the administrator.",
        )

    # ------------------------------------------------------
    # STEP 9: VERIFY JWT TOKEN VERSION
    # ------------------------------------------------------

    token_version = payload.get("token_version")

    # Reject tokens that do not contain a valid version.

    if (
        isinstance(token_version, bool)
        or not isinstance(token_version, int)
    ):
        raise authentication_exception()

    # Compare the JWT version against the current
    # version stored in the PostgreSQL users table.

    if token_version != user.token_version:
        raise authentication_exception()

    # ------------------------------------------------------
    # STEP 10: RETURN THE AUTHENTICATED USER
    # ------------------------------------------------------

    return user


# ==========================================================
# 7. ROLE-BASED ACCESS CONTROL (RBAC)
# ==========================================================

def require_roles(*allowed_roles: str) -> Callable:
    """
    Restrict API endpoints according to CRM user roles.

    Supported Phase 1 roles:

        ADMIN
        MANAGEMENT
        EMPLOYEE
        TRAINER_COORDINATOR
        TRAINER

    Examples:

        Depends(require_roles("ADMIN"))

        Depends(require_roles("ADMIN", "MANAGEMENT"))

        Depends(require_roles(
            "ADMIN",
            "MANAGEMENT",
            "EMPLOYEE"
        ))

    Authentication and authorization are always checked
    on the backend, not only in the frontend.
    """

    # ------------------------------------------------------
    # Normalize and validate the allowed role names.
    # ------------------------------------------------------

    permitted_roles = {
        role.strip().upper()
        for role in allowed_roles
        if role and role.strip()
    }

    if not permitted_roles:
        raise ValueError(
            "require_roles() must receive at least one valid role."
        )

    # ------------------------------------------------------
    # Role verification dependency.
    # ------------------------------------------------------

    def role_checker(
        current_user: User = Depends(get_current_user),
    ) -> User:

        # Verify that a role is assigned to the user.

        if current_user.role is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No role assigned to this account.",
            )

        # Retrieve the user's assigned role.

        user_role = (
            current_user.role.name.strip().upper()
        )

        # Verify the user's role against permitted roles.

        if user_role not in permitted_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )

        # Return the authenticated and authorized user.

        return current_user

    return role_checker


# ==========================================================
# 8. CURRENT USER SHORTCUT
# ==========================================================

def get_optional_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    ),
    db: Session = Depends(get_db),
) -> User | None:
    """
    Retrieve the current user when a valid Bearer token exists.

    Returns None when no token is provided.

    Important:
    This dependency is intended only for endpoints that
    intentionally support both authenticated and anonymous
    requests.

    It does not replace get_current_user on protected routes.
    """

    if credentials is None:
        return None

    return get_current_user(
        credentials=credentials,
        db=db,
    )