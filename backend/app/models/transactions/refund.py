import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Numeric, String, Text, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, RefundStatus

if TYPE_CHECKING:
    from app.models.identity.administrator import Administrator
    from app.models.transactions.payment import Payment
    from app.models.transactions.transaction import Transaction


class Refund(BaseEntity):
    """Refund record linked to a settled Payment."""

    __tablename__ = "refunds"
    __table_args__ = (
        Index(
            "uq_refunds_active_payment",
            "payment_id",
            unique=True,
            sqlite_where=text("status IN ('REQUESTED', 'PROCESSING', 'COMPLETED')"),
            postgresql_where=text("status IN ('REQUESTED', 'PROCESSING', 'COMPLETED')"),
        ),
    )

    payment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("payments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    transaction_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("transactions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    refund_reference: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[RefundStatus] = mapped_column(
        Enum(RefundStatus, native_enum=False, length=32),
        default=RefundStatus.REQUESTED,
        nullable=False,
        index=True,
    )
    gateway_refund_reference: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
        index=True,
    )
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("administrators.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    payment: Mapped["Payment"] = relationship(back_populates="refunds")
    transaction: Mapped["Transaction"] = relationship(back_populates="refunds")
    reviewed_by_admin: Mapped["Administrator | None"] = relationship()
