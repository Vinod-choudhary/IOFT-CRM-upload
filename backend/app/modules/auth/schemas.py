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
    phone: str | None = None
    alternate_phone: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    address: str | None = None

    model_config = ConfigDict(from_attributes=True)


class MyProfileUpdate(BaseModel):
    """Fields an authenticated user may edit on their own profile.

    Email, role, account status, permissions and password are intentionally
    excluded from this self-service contract.
    """

    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    alternate_phone: str | None = Field(default=None, max_length=30)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default=None, max_length=100)
    address: str | None = Field(default=None, max_length=5000)

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Full name must contain at least 2 characters.")
        return value

    @field_validator("phone", "alternate_phone", "city", "state", "country", "address")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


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

# ============================================================
# 5. PASSWORD RECOVERY REQUESTS
# ============================================================

class PasswordRecoveryOptionsRequest(BaseModel):
    email: EmailStr


class PasswordRecoveryOptionsResponse(BaseModel):
    methods: list[str]


class ForgotPasswordRequest(BaseModel):
    email: EmailStr
    method: str = Field(pattern=r"^(EMAIL|CRM_NOTIFICATION)$")


class AdminPasswordResetRequest(BaseModel):
    new_password: str = Field(min_length=8, max_length=72)
    confirm_new_password: str = Field(min_length=8, max_length=72)

    @field_validator("new_password", "confirm_new_password")
    @classmethod
    def validate_password_byte_length(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 UTF-8 bytes.")
        return value

    @model_validator(mode="after")
    def validate_confirmation(self):
        if self.new_password != self.confirm_new_password:
            raise ValueError("New password and confirmation password do not match.")
        return self
