from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.base import ComplaintStatus, TicketPriority, TicketStatus


class ReviewCreateRequest(BaseModel):
    """Customer review submission for a completed booking."""

    model_config = ConfigDict(extra="forbid")

    rating_score: int = Field(ge=1, le=5)
    title: str | None = Field(default=None, max_length=200)
    comment: str = Field(min_length=1, max_length=2000)

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("comment")
    @classmethod
    def validate_comment(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Review comment cannot be empty.")
        if len(cleaned) > 2000:
            raise ValueError("Review comment must not exceed 2000 characters.")
        return cleaned


class VendorReviewResponseRequest(BaseModel):
    """Approved vendor reply to a customer review on their own profile."""

    model_config = ConfigDict(extra="forbid")

    response: str = Field(min_length=1, max_length=2000)

    @field_validator("response")
    @classmethod
    def validate_response(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Vendor response cannot be empty.")
        if len(cleaned) > 2000:
            raise ValueError("Vendor response must not exceed 2000 characters.")
        return cleaned


class ReviewRead(BaseModel):
    """Sanitized review DTO for public, customer, and vendor views."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    booking_id: uuid.UUID
    booking_reference: str
    service_id: uuid.UUID | None = None
    service_name: str | None = None
    customer_id: uuid.UUID
    customer_name: str
    vendor_id: uuid.UUID
    vendor_name: str
    rating_score: int
    title: str | None = None
    comment: str | None = None
    is_published: bool
    vendor_response: str | None = None
    vendor_responded_at: datetime | None = None
    created_at: datetime


class RatingSummaryRead(BaseModel):
    """Authoritative aggregated rating breakdown for a vendor."""

    vendor_id: uuid.UUID
    average_score: Decimal
    total_reviews: int
    five_star_count: int = 0
    four_star_count: int = 0
    three_star_count: int = 0
    two_star_count: int = 0
    one_star_count: int = 0


class ReviewPageRead(BaseModel):
    """Paginated list of reviews."""

    items: list[ReviewRead]
    page: int
    page_size: int
    total: int
    has_more: bool


class PublicVendorReviewsPageRead(BaseModel):
    """Public or vendor-scoped review feed with authoritative rating summary."""

    rating_summary: RatingSummaryRead
    items: list[ReviewRead]
    page: int
    page_size: int
    total: int
    has_more: bool


class SupportTicketCreateRequest(BaseModel):
    """Authenticated user support ticket submission."""

    model_config = ConfigDict(extra="forbid")

    subject: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5, max_length=4000)
    priority: TicketPriority = TicketPriority.MEDIUM

    @field_validator("subject")
    @classmethod
    def validate_subject(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Subject must be at least 3 characters.")
        return cleaned

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 5:
            raise ValueError("Description must be at least 5 characters.")
        return cleaned


class SupportTicketRead(BaseModel):
    """User-scoped support ticket view."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ticket_reference: str
    user_id: uuid.UUID
    subject: str
    description: str
    priority: TicketPriority
    status: TicketStatus
    resolution_notes: str | None = None
    resolved_at: datetime | None = None
    created_at: datetime


class SupportTicketPageRead(BaseModel):
    """Paginated list of support tickets owned by the authenticated user."""

    items: list[SupportTicketRead]
    page: int
    page_size: int
    total: int
    has_more: bool


class ComplaintCreateRequest(BaseModel):
    """Authenticated user complaint/dispute filing."""

    model_config = ConfigDict(extra="forbid")

    booking_id: uuid.UUID | None = None
    against_user_id: uuid.UUID | None = None
    subject: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5, max_length=4000)

    @field_validator("subject")
    @classmethod
    def validate_subject(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Subject must be at least 3 characters.")
        return cleaned

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 5:
            raise ValueError("Description must be at least 5 characters.")
        return cleaned


class ComplaintRead(BaseModel):
    """User-scoped complaint view."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    booking_id: uuid.UUID | None = None
    booking_reference: str | None = None
    complainant_id: uuid.UUID
    against_user_id: uuid.UUID | None = None
    subject: str
    description: str
    status: ComplaintStatus
    resolution_notes: str | None = None
    escalated_for_refund: bool
    resolved_at: datetime | None = None
    created_at: datetime


class ComplaintPageRead(BaseModel):
    """Paginated list of complaints filed by the authenticated user."""

    items: list[ComplaintRead]
    page: int
    page_size: int
    total: int
    has_more: bool
