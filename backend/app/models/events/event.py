import uuid
from datetime import date, time
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Date, Enum, ForeignKey, Integer, Numeric, String, Text, Time, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, EventStatus, EventType, SoftDeleteMixin

if TYPE_CHECKING:
    from app.models.bookings.booking import Booking
    from app.models.events.event_location import EventLocation
    from app.models.events.event_requirement import EventRequirement
    from app.models.identity.user import User
    from app.models.inquiries.service_inquiry import ServiceInquiry


class Event(BaseEntity, SoftDeleteMixin):
    """Customer celebration or corporate event record."""

    __tablename__ = "events"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    event_type: Mapped[EventType] = mapped_column(
        Enum(EventType, native_enum=False, length=40),
        nullable=False,
        index=True,
    )
    custom_event_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    event_name: Mapped[str] = mapped_column(String(200), nullable=False)
    event_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    end_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    expected_attendees: Mapped[int] = mapped_column(Integer, nullable=False)
    budget_min: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    budget_max: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[EventStatus] = mapped_column(
        Enum(EventStatus, native_enum=False, length=32),
        default=EventStatus.PLANNING,
        nullable=False,
        index=True,
    )

    owner: Mapped["User"] = relationship(back_populates="events")
    location: Mapped["EventLocation | None"] = relationship(
        back_populates="event",
        uselist=False,
        cascade="all, delete-orphan",
    )
    requirements: Mapped[list["EventRequirement"]] = relationship(
        back_populates="event",
        cascade="all, delete-orphan",
    )
    inquiries: Mapped[list["ServiceInquiry"]] = relationship(back_populates="event")
    bookings: Mapped[list["Booking"]] = relationship(back_populates="event")
