import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, VerificationStatus

if TYPE_CHECKING:
    from app.models.identity.administrator import Administrator
    from app.models.identity.user import User
    from app.models.verification.address import Address
    from app.models.verification.contact_information import ContactInformation
    from app.models.verification.identity_document import IdentityDocument
    from app.models.verification.verification_review import VerificationReview


class AccountVerification(BaseEntity):
    """Customer KYC verification submission and lifecycle status."""

    __tablename__ = "account_verifications"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    verification_status: Mapped[VerificationStatus] = mapped_column(
        Enum(VerificationStatus, native_enum=False, length=40),
        default=VerificationStatus.UNVERIFIED,
        nullable=False,
        index=True,
    )
    face_verification_reference: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
    )
    face_verification_result: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )
    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    reviewer_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("administrators.id", ondelete="SET NULL"),
        nullable=True,
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship(back_populates="verifications")
    reviewer: Mapped["Administrator | None"] = relationship(
        foreign_keys=[reviewer_admin_id],
    )
    contacts: Mapped[list["ContactInformation"]] = relationship(
        back_populates="verification",
        cascade="all, delete-orphan",
    )
    addresses: Mapped[list["Address"]] = relationship(
        back_populates="verification",
        cascade="all, delete-orphan",
    )
    identity_documents: Mapped[list["IdentityDocument"]] = relationship(
        back_populates="verification",
        cascade="all, delete-orphan",
    )
    reviews: Mapped[list["VerificationReview"]] = relationship(
        back_populates="verification",
    )
