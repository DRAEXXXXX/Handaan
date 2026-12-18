import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, ReviewDecision
from app.models.base.mixins import utc_now

if TYPE_CHECKING:
    from app.models.identity.administrator import Administrator
    from app.models.verification.account_verification import AccountVerification


class VerificationReview(BaseEntity):
    """Historical administrative review decisions for a customer verification."""

    __tablename__ = "verification_reviews"

    verification_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("account_verifications.id", ondelete="RESTRICT"),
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

    verification: Mapped["AccountVerification"] = relationship(back_populates="reviews")
    reviewer: Mapped["Administrator"] = relationship(
        back_populates="verification_reviews",
    )
