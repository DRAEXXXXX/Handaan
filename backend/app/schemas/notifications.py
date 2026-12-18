from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.base import NotificationType

DevicePlatformLiteral = Literal[
    "android",
    "ios",
    "web",
    "windows",
    "macos",
    "linux",
    "unknown",
]


class NotificationRead(BaseModel):
    """Serialized in-app notification returned to its owning user."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    notification_type: NotificationType
    title: str
    body: str
    reference_entity: str | None = None
    reference_id: str | None = None
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime


class NotificationPageRead(BaseModel):
    """Paginated notification list with live unread total."""

    items: list[NotificationRead]
    page: int
    page_size: int
    total: int
    unread_count: int
    has_more: bool


class UnreadCountRead(BaseModel):
    """Unread notification count response."""

    unread_count: int


class MarkAllReadResponse(BaseModel):
    """Result summary for mark-all-as-read."""

    updated_count: int


class NotificationPreferenceRead(BaseModel):
    """Persisted user-scoped notification preferences."""

    model_config = ConfigDict(from_attributes=True)

    push_enabled: bool
    in_app_enabled: bool
    booking_updates_enabled: bool
    messages_enabled: bool
    reviews_enabled: bool
    updated_at: datetime


class NotificationPreferenceUpdate(BaseModel):
    """Partial update payload for user notification preferences."""

    model_config = ConfigDict(extra="forbid")

    push_enabled: bool | None = None
    in_app_enabled: bool | None = None
    booking_updates_enabled: bool | None = None
    messages_enabled: bool | None = None
    reviews_enabled: bool | None = None


class DeviceTokenRegisterRequest(BaseModel):
    """Device FCM token registration payload."""

    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=10, max_length=512)
    platform: DevicePlatformLiteral = "unknown"

    @field_validator("token", mode="before")
    @classmethod
    def _strip_token(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Device token must be a string.")
        cleaned = value.strip()
        if len(cleaned) < 10 or len(cleaned) > 512:
            raise ValueError("Device token length must be between 10 and 512 characters.")
        if any(ch.isspace() for ch in cleaned):
            raise ValueError("Device token cannot contain whitespace.")
        return cleaned


class DeviceTokenDeactivateRequest(BaseModel):
    """Device FCM token deactivation payload."""

    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=10, max_length=512)

    @field_validator("token", mode="before")
    @classmethod
    def _strip_token(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Device token must be a string.")
        cleaned = value.strip()
        if len(cleaned) < 10 or len(cleaned) > 512:
            raise ValueError("Device token length must be between 10 and 512 characters.")
        return cleaned


class DeviceTokenStatusResponse(BaseModel):
    """Sanitized device token status (never exposes raw device token)."""

    registered: bool
    platform: str
    is_active: bool
    last_seen_at: datetime
