import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Integer, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, SoftDeleteMixin

if TYPE_CHECKING:
    from app.models.bookings.booking import Booking
    from app.models.communications.conversation import Conversation
    from app.models.communications.rating import Rating
    from app.models.communications.review import Review
    from app.models.identity.user import User
    from app.models.inquiries.quotation import Quotation
    from app.models.marketplace.service import Service
    from app.models.transactions.payout import Payout
    from app.models.vendors.vendor_application import VendorApplication
    from app.models.vendors.vendor_payout import VendorPayout


class VendorProfile(BaseEntity, SoftDeleteMixin):
    """Approved vendor business profile linked 1-to-0..1 with an existing User."""

    __tablename__ = "vendor_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
        index=True,
    )
    approved_application_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_applications.id", ondelete="SET NULL"),
        unique=True,
        nullable=True,
    )
    business_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    business_entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    operating_address: Mapped[str] = mapped_column(String(500), nullable=False)
    service_coverage: Mapped[str] = mapped_column(String(300), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    average_rating: Mapped[Decimal] = mapped_column(
        Numeric(3, 2),
        default=Decimal("0.00"),
        nullable=False,
    )
    total_reviews: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    user: Mapped["User"] = relationship(back_populates="vendor_profile")
    approved_application: Mapped["VendorApplication | None"] = relationship(
        foreign_keys=[approved_application_id],
    )
    services: Mapped[list["Service"]] = relationship(back_populates="vendor")
    quotations: Mapped[list["Quotation"]] = relationship(back_populates="vendor")
    bookings: Mapped[list["Booking"]] = relationship(back_populates="vendor")
    payout_accounts: Mapped[list["VendorPayout"]] = relationship(
        back_populates="vendor_profile",
    )
    payouts: Mapped[list["Payout"]] = relationship(back_populates="vendor")
    reviews: Mapped[list["Review"]] = relationship(back_populates="vendor")
    rating_summary: Mapped["Rating | None"] = relationship(
        back_populates="vendor",
        uselist=False,
    )
    conversations: Mapped[list["Conversation"]] = relationship(back_populates="vendor")
