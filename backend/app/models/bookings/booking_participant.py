import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Enum, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, BookingParticipantRole

if TYPE_CHECKING:
    from app.models.bookings.booking import Booking
    from app.models.identity.user import User


class BookingParticipant(BaseEntity):
    """People assigned to coordinate or participate in a booking."""

    __tablename__ = "booking_participants"

    booking_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    participant_role: Mapped[BookingParticipantRole] = mapped_column(
        Enum(BookingParticipantRole, native_enum=False, length=32),
        nullable=False,
    )
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    contact_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    email: Mapped[str | None] = mapped_column(String(254), nullable=True)

    booking: Mapped["Booking"] = relationship(back_populates="participants")
    user: Mapped["User | None"] = relationship()
