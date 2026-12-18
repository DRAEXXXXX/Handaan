import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, PayoutStatus

if TYPE_CHECKING:
    from app.models.identity.administrator import Administrator
    from app.models.transactions.transaction import Transaction
    from app.models.vendors.vendor_profile import VendorProfile


class Payout(BaseEntity):
    """Disbursement record transferring payable earnings to an approved vendor."""

    __tablename__ = "payouts"
    __table_args__ = (
        Index("uq_payouts_transaction_id", "transaction_id", unique=True),
    )

    vendor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_profiles.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    transaction_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("transactions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    payout_reference: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="PHP", nullable=False)
    gateway_payout_reference: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )
    status: Mapped[PayoutStatus] = mapped_column(
        Enum(PayoutStatus, native_enum=False, length=32),
        default=PayoutStatus.PENDING,
        nullable=False,
        index=True,
    )
    disbursed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    admin_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    disbursed_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("administrators.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    vendor: Mapped["VendorProfile"] = relationship(back_populates="payouts")
    transaction: Mapped["Transaction"] = relationship(back_populates="payouts")
    disbursed_by_admin: Mapped["Administrator | None"] = relationship()
