from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

NotificationPreferenceCategory = Literal[
    "FOLLOW_UP", "TRAINING", "ASSIGNMENT", "ACCOUNT"
]


class NotificationPreferenceItem(BaseModel):
    category: NotificationPreferenceCategory
    in_app_enabled: bool


class NotificationPreferencesUpdate(BaseModel):
    preferences: list[NotificationPreferenceItem]


class NotificationPreferenceResponse(NotificationPreferenceItem):
    updated_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class NotificationPreferencesResponse(BaseModel):
    preferences: list[NotificationPreferenceResponse]
