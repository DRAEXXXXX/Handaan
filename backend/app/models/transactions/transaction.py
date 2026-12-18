import uuid
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Enum, ForeignKey, Index, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, PaymentStatus, TransactionType

if TYPE_CHECKING:
    from app.models.bookings.booking import Booking
    from app.models.identity.user import User
    from app.models.transactions.payment import Payment
    from app.models.transactions.payout import Payout
    from app.models.transactions.platform_fee import PlatformFee
    from app.models.transactions.refund import Refund
    from app.models.vendors.vendor_profile import VendorProfile


class Transaction(BaseEntity):
    """Immutable financial ledger record with snapshot amounts."""

    __tablename__ = "transactions"
    __table_args__ = (
        Index("ix_transactions_booking_status", "booking_id", "payment_status"),
    )

    transaction_reference: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
    )
    booking_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="RESTRICT"),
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
    transaction_type: Mapped[TransactionType] = mapped_column(
        Enum(TransactionType, native_enum=False, length=32),
        default=TransactionType.BOOKING_PAYMENT,
        nullable=False,
    )
    gross_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    platform_fee_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        nullable=False,
    )
    vendor_payable_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )
    currency: Mapped[str] = mapped_column(String(8), default="PHP", nullable=False)
    payment_status: Mapped[PaymentStatus] = mapped_column(
        Enum(PaymentStatus, native_enum=False, length=32),
        default=PaymentStatus.PENDING,
        nullable=False,
        index=True,
    )
    financial_snapshot: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=dict,
        nullable=False,
    )

    booking: Mapped["Booking"] = relationship(back_populates="transactions")
    customer: Mapped["User"] = relationship(
        back_populates="transactions",
        foreign_keys=[customer_id],
    )
    vendor: Mapped["VendorProfile"] = relationship()
    payments: Mapped[list["Payment"]] = relationship(back_populates="transaction")
    refunds: Mapped[list["Refund"]] = relationship(back_populates="transaction")
    payouts: Mapped[list["Payout"]] = relationship(back_populates="transaction")
    platform_fee: Mapped["PlatformFee | None"] = relationship(
        back_populates="transaction",
        uselist=False,
    )
