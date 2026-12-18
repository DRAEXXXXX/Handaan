import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Enum, ForeignKey, Integer, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, PricingMethod

if TYPE_CHECKING:
    from app.models.marketplace.service import Service


class ServicePricing(BaseEntity):
    """Granular pricing structure for a service."""

    __tablename__ = "service_pricing"

    service_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("services.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    pricing_method: Mapped[PricingMethod] = mapped_column(
        Enum(PricingMethod, native_enum=False, length=32),
        nullable=False,
    )
    base_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="PHP", nullable=False)
    unit_label: Mapped[str] = mapped_column(String(64), default="event", nullable=False)
    min_units: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_units: Mapped[int | None] = mapped_column(Integer, nullable=True)

    service: Mapped["Service"] = relationship(back_populates="pricing_tiers")
