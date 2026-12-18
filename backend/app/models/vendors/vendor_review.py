import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, ReviewDecision
from app.models.base.mixins import utc_now

if TYPE_CHECKING:
    from app.models.identity.administrator import Administrator
    from app.models.vendors.vendor_application import VendorApplication


class VendorReview(BaseEntity):
    """Historical administrative review decisions for a vendor application."""

    __tablename__ = "vendor_reviews"

    application_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_applications.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    reviewer_admin_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("administrators.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    decision: Mapped[ReviewDecision] = mapped_column(
        Enum(ReviewDecision, native_enum=False, length=40),
        nullable=False,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    application: Mapped["VendorApplication"] = relationship(back_populates="reviews")
    reviewer: Mapped["Administrator"] = relationship(back_populates="vendor_reviews")
