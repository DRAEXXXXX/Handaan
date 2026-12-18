import uuid
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Date, Enum, ForeignKey, Index, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, QuotationStatus

if TYPE_CHECKING:
    from app.models.bookings.booking import Booking
    from app.models.inquiries.quotation_item import QuotationItem
    from app.models.inquiries.service_inquiry import ServiceInquiry
    from app.models.vendors.vendor_profile import VendorProfile


class Quotation(BaseEntity):
    """Vendor quotation issued in response to a customer ServiceInquiry."""

    __tablename__ = "quotations"
    __table_args__ = (
        Index("ix_quotations_vendor_status", "vendor_id", "status"),
    )

    inquiry_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("service_inquiries.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    vendor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_profiles.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    quotation_reference: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
    )
    subtotal_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    additional_charges: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        nullable=False,
    )
    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        nullable=False,
    )
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="PHP", nullable=False)
    valid_until: Mapped[date] = mapped_column(Date, nullable=False)
    terms_and_conditions: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[QuotationStatus] = mapped_column(
        Enum(QuotationStatus, native_enum=False, length=32),
        default=QuotationStatus.SENT,
        nullable=False,
        index=True,
    )

    inquiry: Mapped["ServiceInquiry"] = relationship(back_populates="quotations")
    vendor: Mapped["VendorProfile"] = relationship(back_populates="quotations")
    items: Mapped[list["QuotationItem"]] = relationship(
        back_populates="quotation",
        cascade="all, delete-orphan",
    )
    booking: Mapped["Booking | None"] = relationship(
        back_populates="accepted_quotation",
        uselist=False,
    )
