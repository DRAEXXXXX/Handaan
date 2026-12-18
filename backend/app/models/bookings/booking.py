import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, BookingStatus, BookingType, PaymentStatus
from app.models.base.mixins import utc_now

if TYPE_CHECKING:
    from app.models.bookings.booking_participant import BookingParticipant
    from app.models.bookings.booking_requirement import BookingRequirement
    from app.models.bookings.booking_schedule import BookingSchedule
    from app.models.bookings.booking_status_history import BookingStatusHistory
    from app.models.communications.complaint import Complaint
    from app.models.communications.review import Review
    from app.models.events.event import Event
    from app.models.identity.user import User
    from app.models.inquiries.quotation import Quotation
    from app.models.marketplace.service import Service
    from app.models.marketplace.service_package import ServicePackage
    from app.models.transactions.payment import Payment
    from app.models.transactions.transaction import Transaction
    from app.models.vendors.vendor_profile import VendorProfile


class Booking(BaseEntity):
    """Service booking created either via accepted quotation or direct booking."""

    __tablename__ = "bookings"
    __table_args__ = (
        Index("ix_bookings_customer_status", "customer_id", "booking_status"),
        Index("ix_bookings_vendor_status", "vendor_id", "booking_status"),
        CheckConstraint(
            "(booking_type = 'QUOTATION' AND accepted_quotation_id IS NOT NULL) "
            "OR (booking_type = 'DIRECT' AND accepted_quotation_id IS NULL)",
            name="type_quotation_consistency",
        ),
    )

    booking_reference: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
    )
    booking_type: Mapped[BookingType] = mapped_column(
        Enum(BookingType, native_enum=False, length=24),
        default=BookingType.QUOTATION,
        nullable=False,
        index=True,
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
    service_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("services.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    service_package_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("service_packages.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    event_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("events.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    accepted_quotation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("quotations.id", ondelete="RESTRICT"),
        unique=True,
        nullable=True,
    )
    booked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    service_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    agreed_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="PHP", nullable=False)
    payment_status: Mapped[PaymentStatus] = mapped_column(
        Enum(PaymentStatus, native_enum=False, length=32),
        default=PaymentStatus.PENDING,
        nullable=False,
        index=True,
    )
    booking_status: Mapped[BookingStatus] = mapped_column(
        Enum(BookingStatus, native_enum=False, length=32),
        default=BookingStatus.PENDING_CONFIRMATION,
        nullable=False,
        index=True,
    )
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    contract_reference: Mapped[str | None] = mapped_column(String(512), nullable=True)

    customer: Mapped["User"] = relationship(
        back_populates="customer_bookings",
        foreign_keys=[customer_id],
    )
    vendor: Mapped["VendorProfile"] = relationship(back_populates="bookings")
    service: Mapped["Service"] = relationship()
    service_package: Mapped["ServicePackage | None"] = relationship()
    event: Mapped["Event"] = relationship(back_populates="bookings")
    accepted_quotation: Mapped["Quotation | None"] = relationship(back_populates="booking")
    participants: Mapped[list["BookingParticipant"]] = relationship(
        back_populates="booking",
        cascade="all, delete-orphan",
    )
    schedules: Mapped[list["BookingSchedule"]] = relationship(
        back_populates="booking",
        cascade="all, delete-orphan",
    )
    requirements: Mapped[list["BookingRequirement"]] = relationship(
        back_populates="booking",
        cascade="all, delete-orphan",
    )
    status_history: Mapped[list["BookingStatusHistory"]] = relationship(
        back_populates="booking",
    )
    payments: Mapped[list["Payment"]] = relationship(back_populates="booking")
    transactions: Mapped[list["Transaction"]] = relationship(back_populates="booking")
    reviews: Mapped[list["Review"]] = relationship(back_populates="booking")
    complaints: Mapped[list["Complaint"]] = relationship(back_populates="booking")
