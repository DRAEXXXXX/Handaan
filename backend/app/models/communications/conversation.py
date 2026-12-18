import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, String, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity

if TYPE_CHECKING:
    from app.models.bookings.booking import Booking
    from app.models.communications.message import Message
    from app.models.identity.user import User
    from app.models.inquiries.service_inquiry import ServiceInquiry
    from app.models.vendors.vendor_profile import VendorProfile


class Conversation(BaseEntity):
    """Customer-to-vendor messaging thread."""

    __tablename__ = "conversations"
    __table_args__ = (
        Index(
            "uq_conversations_booking_id",
            "booking_id",
            unique=True,
            sqlite_where=text("booking_id IS NOT NULL"),
            postgresql_where=text("booking_id IS NOT NULL"),
        ),
        Index(
            "uq_conversations_inquiry_id",
            "inquiry_id",
            unique=True,
            sqlite_where=text("inquiry_id IS NOT NULL"),
            postgresql_where=text("inquiry_id IS NOT NULL"),
        ),
    )

    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    vendor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_profiles.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    inquiry_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("service_inquiries.id", ondelete="SET NULL"),
        nullable=True,
    )
    booking_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="SET NULL"),
        nullable=True,
    )
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    last_message_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    customer: Mapped["User"] = relationship(foreign_keys=[customer_id])
    vendor: Mapped["VendorProfile"] = relationship(back_populates="conversations")
    inquiry: Mapped["ServiceInquiry | None"] = relationship()
    booking: Mapped["Booking | None"] = relationship()
    messages: Mapped[list["Message"]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
    )
