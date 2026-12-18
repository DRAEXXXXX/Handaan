import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, PaymentMethodType, PaymentStatus

if TYPE_CHECKING:
    from app.models.bookings.booking import Booking
    from app.models.transactions.payment_webhook import PaymentWebhook
    from app.models.transactions.refund import Refund
    from app.models.transactions.transaction import Transaction


class Payment(BaseEntity):
    """Payment attempt/settlement record linked to a gateway such as Xendit."""

    __tablename__ = "payments"

    transaction_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("transactions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    booking_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    payment_reference: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
    )
    payment_method: Mapped[PaymentMethodType] = mapped_column(
        Enum(PaymentMethodType, native_enum=False, length=40),
        nullable=False,
    )
    gateway_name: Mapped[str] = mapped_column(String(40), default="xendit", nullable=False)
    gateway_transaction_reference: Mapped[str | None] = mapped_column(
        String(128),
        unique=True,
        nullable=True,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="PHP", nullable=False)
    status: Mapped[PaymentStatus] = mapped_column(
        Enum(PaymentStatus, native_enum=False, length=32),
        default=PaymentStatus.PENDING,
        nullable=False,
        index=True,
    )
    paid_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    transaction: Mapped["Transaction"] = relationship(back_populates="payments")
    booking: Mapped["Booking"] = relationship(back_populates="payments")
    refunds: Mapped[list["Refund"]] = relationship(back_populates="payment")
    webhooks: Mapped[list["PaymentWebhook"]] = relationship(
        back_populates="related_payment",
    )
