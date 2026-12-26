from pydantic import BaseModel, EmailStr, Field, ConfigDict
from datetime import datetime


class UserCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8)
    role_id: int = Field(gt=0)


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    email: EmailStr | None = None
    role_id: int | None = Field(default=None, gt=0)
    whatsapp_phone: str | None = Field(default=None, min_length=8, max_length=20)
    whatsapp_opt_in: bool | None = None


class WhatsAppPreferencesUpdate(BaseModel):
    whatsapp_phone: str | None = Field(default=None, min_length=8, max_length=20)
    whatsapp_opt_in: bool


class UserStatusUpdate(BaseModel):
    is_active: bool


class UserResponse(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    role_id: int
    role: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    photo_url: str | None = None
    whatsapp_phone: str | None = None
    whatsapp_opt_in: bool = False
    whatsapp_consent_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class UserListResponse(BaseModel):
    total: int
    users: list[UserResponse]