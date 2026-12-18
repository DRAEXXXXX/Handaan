import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, TicketPriority, TicketStatus

if TYPE_CHECKING:
    from app.models.identity.administrator import Administrator


class AdminSupportRequest(BaseEntity):
    """Internal administrative support/escalation ticket submitted by a System Admin to Super Admins."""

    __tablename__ = "admin_support_requests"

    request_reference: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
    )
    submitted_by_admin_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("administrators.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    assigned_super_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("administrators.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    category: Mapped[str] = mapped_column(String(80), default="operational", nullable=False)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[TicketPriority] = mapped_column(
        Enum(TicketPriority, native_enum=False, length=24),
        default=TicketPriority.MEDIUM,
        nullable=False,
    )
    status: Mapped[TicketStatus] = mapped_column(
        Enum(TicketStatus, native_enum=False, length=24),
        default=TicketStatus.OPEN,
        nullable=False,
        index=True,
    )
    response_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    submitted_by_admin: Mapped["Administrator"] = relationship(
        back_populates="submitted_support_requests",
        foreign_keys=[submitted_by_admin_id],
    )
    assigned_super_admin: Mapped["Administrator | None"] = relationship(
        back_populates="assigned_super_admin_requests",
        foreign_keys=[assigned_super_admin_id],
    )
