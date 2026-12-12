from datetime import datetime

from pydantic import BaseModel, ConfigDict


class NotificationResponse(BaseModel):
    id: int
    recipient_user_id: int
    title: str
    message: str
    category: str
    related_entity_type: str | None
    related_entity_id: int | None
    status: str
    is_read: bool
    created_at: datetime
    read_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class NotificationListResponse(BaseModel):
    total: int
    skip: int
    limit: int
    notifications: list[NotificationResponse]


class UnreadNotificationCountResponse(BaseModel):
    unread_count: int


class MarkAllNotificationsReadResponse(BaseModel):
    updated_count: int
