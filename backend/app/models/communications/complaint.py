import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, ComplaintStatus

if TYPE_CHECKING:
    from app.models.bookings.booking import Booking
    from app.models.identity.administrator import Administrator
    from app.models.identity.user import User


class Complaint(BaseEntity):
    """Formal dispute or complaint filed by a marketplace participant."""

    __tablename__ = "complaints"

    booking_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    complainant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    against_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    assigned_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("administrators.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[ComplaintStatus] = mapped_column(
        Enum(ComplaintStatus, native_enum=False, length=32),
        default=ComplaintStatus.SUBMITTED,
        nullable=False,
        index=True,
    )
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    escalated_for_refund: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    booking: Mapped["Booking | None"] = relationship(back_populates="complaints")
    complainant: Mapped["User"] = relationship(
        back_populates="complaints_filed",
        foreign_keys=[complainant_id],
    )
    against_user: Mapped["User | None"] = relationship(foreign_keys=[against_user_id])
    assigned_admin: Mapped["Administrator | None"] = relationship(
        back_populates="assigned_complaints",
        foreign_keys=[assigned_admin_id],
    )
