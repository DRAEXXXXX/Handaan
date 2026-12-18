import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity

if TYPE_CHECKING:
    from app.models.transactions.transaction import Transaction


class PlatformFee(BaseEntity):
    """Platform commission breakdown associated with a Transaction."""

    __tablename__ = "platform_fees"

    transaction_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("transactions.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
        index=True,
    )
    fee_rate_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    fee_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="PHP", nullable=False)
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)

    transaction: Mapped["Transaction"] = relationship(back_populates="platform_fee")
