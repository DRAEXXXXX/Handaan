import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, ServiceStatus
from app.models.base.mixins import utc_now

if TYPE_CHECKING:
    from app.models.identity.administrator import Administrator
    from app.models.marketplace.service import Service


class ServiceModerationReview(BaseEntity):
    """Immutable moderation history entry for a vendor service listing."""

    __tablename__ = "service_moderation_reviews"

    service_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("services.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reviewer_admin_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("administrators.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    previous_status: Mapped[ServiceStatus] = mapped_column(
        Enum(ServiceStatus, native_enum=False, length=32),
        nullable=False,
    )
    new_status: Mapped[ServiceStatus] = mapped_column(
        Enum(ServiceStatus, native_enum=False, length=32),
        nullable=False,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    service: Mapped["Service"] = relationship(back_populates="moderation_reviews")
    reviewer: Mapped["Administrator"] = relationship(
        back_populates="service_moderation_reviews",
    )
