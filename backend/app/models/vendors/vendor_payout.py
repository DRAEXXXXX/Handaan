import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Enum, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, VerificationStatus

if TYPE_CHECKING:
    from app.models.vendors.vendor_application import VendorApplication
    from app.models.vendors.vendor_profile import VendorProfile


class VendorPayout(BaseEntity):
    """Tokenized payout and tax onboarding reference (never stores raw bank credentials)."""

    __tablename__ = "vendor_payouts"

    application_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_applications.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    vendor_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_profiles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    payout_method: Mapped[str] = mapped_column(String(100), nullable=False)
    account_holder: Mapped[str] = mapped_column(String(150), nullable=False)
    secure_payout_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    masked_account_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        Enum(VerificationStatus, native_enum=False, length=40),
        default=VerificationStatus.SUBMITTED,
        nullable=False,
    )

    application: Mapped["VendorApplication"] = relationship(
        back_populates="payout_onboarding",
    )
    vendor_profile: Mapped["VendorProfile | None"] = relationship(
        back_populates="payout_accounts",
    )
