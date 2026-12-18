import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Date, DateTime, Enum, ForeignKey, Index, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, EventType, InquiryStatus

if TYPE_CHECKING:
    from app.models.events.event import Event
    from app.models.identity.user import User
    from app.models.inquiries.inquiry_service import InquiryService
    from app.models.inquiries.quotation import Quotation


class ServiceInquiry(BaseEntity):
    """Multi-service event inquiry submitted by a customer."""

    __tablename__ = "service_inquiries"
    __table_args__ = (
        Index("ix_service_inquiries_customer_status", "customer_id", "status"),
    )

    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("events.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    event_type: Mapped[EventType] = mapped_column(
        Enum(EventType, native_enum=False, length=40),
        nullable=False,
    )
    requested_categories: Mapped[list[str]] = mapped_column(
        JSON,
        default=list,
        nullable=False,
    )
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    event_location_summary: Mapped[str] = mapped_column(String(300), nullable=False)
    budget_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    attachment_references: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON,
        default=list,
        nullable=False,
    )
    status: Mapped[InquiryStatus] = mapped_column(
        Enum(InquiryStatus, native_enum=False, length=32),
        default=InquiryStatus.SUBMITTED,
        nullable=False,
        index=True,
    )
    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    customer: Mapped["User"] = relationship(back_populates="inquiries")
    event: Mapped["Event | None"] = relationship(back_populates="inquiries")
    requested_services: Mapped[list["InquiryService"]] = relationship(
        back_populates="inquiry",
        cascade="all, delete-orphan",
    )
    quotations: Mapped[list["Quotation"]] = relationship(back_populates="inquiry")
