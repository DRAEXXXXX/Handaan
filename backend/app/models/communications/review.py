import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity

if TYPE_CHECKING:
    from app.models.bookings.booking import Booking
    from app.models.identity.administrator import Administrator
    from app.models.identity.user import User
    from app.models.vendors.vendor_profile import VendorProfile


class Review(BaseEntity):
    """Verified customer review for a completed booking."""

    __tablename__ = "reviews"
    __table_args__ = (
        UniqueConstraint("booking_id", "customer_id", name="uq_reviews_booking_customer"),
        CheckConstraint("rating_score >= 1 AND rating_score <= 5", name="rating_range"),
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
    rating_score: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    moderated_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("administrators.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    moderation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    moderated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    vendor_response: Mapped[str | None] = mapped_column(Text, nullable=True)
    vendor_responded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    booking: Mapped["Booking"] = relationship(back_populates="reviews")
    customer: Mapped["User"] = relationship(
        back_populates="reviews_written",
        foreign_keys=[customer_id],
    )
    vendor: Mapped["VendorProfile"] = relationship(back_populates="reviews")
    moderated_by_admin: Mapped["Administrator | None"] = relationship(
        back_populates="moderated_reviews",
        foreign_keys=[moderated_by_admin_id],
    )
