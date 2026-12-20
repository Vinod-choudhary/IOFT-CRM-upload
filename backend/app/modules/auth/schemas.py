from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    ConfigDict,
    field_validator,
    model_validator,
)


# ============================================================
# 1. LOGIN REQUEST
# ============================================================

class LoginRequest(BaseModel):
    """Credentials submitted during login."""

    email: EmailStr
    password: str = Field(min_length=1)


# ============================================================
# 2. USER LOGIN RESPONSE
# ============================================================

class UserLoginResponse(BaseModel):
    """Basic user information returned after login."""

    id: int
    full_name: str
    email: EmailStr
    role: str
    photo_url: str | None = None

    model_config = ConfigDict(from_attributes=True)


# ============================================================
# 3. LOGIN RESPONSE
# ============================================================

class LoginResponse(BaseModel):
    """Successful authentication response."""

    access_token: str
    token_type: str = "bearer"
    user: UserLoginResponse


# ============================================================
# 4. CHANGE PASSWORD REQUEST
# ============================================================

class ChangePasswordRequest(BaseModel):
    """
    Request submitted when an authenticated user
    wants to change their password.

    The user must provide:

        1. Current password.
        2. New password.
        3. Confirmation of the new password.
    """

    current_password: str = Field(
        min_length=1,
        description="User's existing password.",
    )

    new_password: str = Field(
        min_length=8,
        max_length=72,
        description="New password with at least 8 characters.",
    )

    confirm_new_password: str = Field(
        min_length=8,
        max_length=72,
        description="Confirmation of the new password.",
    )

    # --------------------------------------------------------
    # VALIDATE BCRYPT PASSWORD LENGTH
    # --------------------------------------------------------

    @field_validator(
        "new_password",
        "confirm_new_password",
    )
    @classmethod
    def validate_password_byte_length(cls, value: str) -> str:
        """
        Bcrypt processes a maximum of 72 bytes.

        Validate UTF-8 byte length to avoid password
        truncation or hashing errors.
        """

        if len(value.encode("utf-8")) > 72:
            raise ValueError(
                "Password must not exceed 72 UTF-8 bytes."
            )

        return value

    # --------------------------------------------------------
    # VALIDATE PASSWORD CONFIRMATION
    # --------------------------------------------------------

    @model_validator(mode="after")
    def validate_password_confirmation(self):
        """
        Ensure the new password and confirmation match.
        """

        if self.new_password != self.confirm_new_password:
            raise ValueError(
                "New password and confirmation password do not match."
            )

        return self