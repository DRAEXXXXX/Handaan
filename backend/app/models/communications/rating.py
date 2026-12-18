import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, Numeric, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity

if TYPE_CHECKING:
    from app.models.vendors.vendor_profile import VendorProfile


class Rating(BaseEntity):
    """Aggregated rating breakdown for a VendorProfile."""

    __tablename__ = "ratings"

    vendor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_profiles.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    average_score: Mapped[Decimal] = mapped_column(
        Numeric(3, 2),
        default=Decimal("0.00"),
        nullable=False,
    )
    total_reviews: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    five_star_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    four_star_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    three_star_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    two_star_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    one_star_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    vendor: Mapped["VendorProfile"] = relationship(back_populates="rating_summary")
