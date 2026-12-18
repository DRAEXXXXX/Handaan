import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, BookingStatus
from app.models.base.mixins import utc_now

if TYPE_CHECKING:
    from app.models.bookings.booking import Booking
    from app.models.identity.user import User


class BookingStatusHistory(BaseEntity):
    """Immutable status transition history for a booking."""

    __tablename__ = "booking_status_history"

    booking_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    previous_status: Mapped[BookingStatus | None] = mapped_column(
        Enum(BookingStatus, native_enum=False, length=32),
        nullable=True,
    )
    new_status: Mapped[BookingStatus] = mapped_column(
        Enum(BookingStatus, native_enum=False, length=32),
        nullable=False,
    )
    changed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    booking: Mapped["Booking"] = relationship(back_populates="status_history")
    changed_by: Mapped["User | None"] = relationship()
