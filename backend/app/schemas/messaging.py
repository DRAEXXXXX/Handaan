from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ConversationCreateRequest(BaseModel):
    """Request to create or retrieve a conversation for an inquiry or booking."""

    model_config = ConfigDict(extra="forbid")

    booking_id: uuid.UUID | None = None
    inquiry_id: uuid.UUID | None = None
    vendor_id: uuid.UUID | None = None
    subject: str | None = Field(default=None, max_length=255)

    @field_validator("subject")
    @classmethod
    def normalize_subject(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @model_validator(mode="after")
    def validate_reference(self) -> ConversationCreateRequest:
        if self.booking_id is None and self.inquiry_id is None:
            raise ValueError("Either booking_id or inquiry_id is required.")
        return self


class ConversationRead(BaseModel):
    """Serialized conversation summary/detail for an authorized participant."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_id: uuid.UUID
    customer_name: str
    vendor_id: uuid.UUID
    vendor_name: str
    booking_id: uuid.UUID | None = None
    inquiry_id: uuid.UUID | None = None
    subject: str | None = None
    last_message_at: datetime | None = None
    last_message_preview: str | None = None
    unread_count: int = 0
    created_at: datetime


class ConversationPageRead(BaseModel):
    """Paginated list of conversations for the authenticated participant."""

    items: list[ConversationRead]
    page: int
    page_size: int
    total: int
    has_more: bool


class MessageCreateRequest(BaseModel):
    """Request payload for sending a text message inside a conversation."""

    model_config = ConfigDict(extra="forbid")

    body: str = Field(min_length=1, max_length=2000)

    @field_validator("body")
    @classmethod
    def validate_body(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message body cannot be empty.")
        if len(cleaned) > 2000:
            raise ValueError("Message body must not exceed 2000 characters.")
        return cleaned


class MessageRead(BaseModel):
    """Serialized message in a conversation thread."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    sender_user_id: uuid.UUID
    sender_name: str
    sender_role: str
    body: str
    is_read: bool
    sent_at: datetime


class MessagePageRead(BaseModel):
    """Paginated message list for a conversation thread."""

    items: list[MessageRead]
    page: int
    page_size: int
    total: int
    has_more: bool


class ConversationMarkReadResponse(BaseModel):
    """Result summary when marking incoming conversation messages as read."""

    conversation_id: uuid.UUID
    updated_count: int
