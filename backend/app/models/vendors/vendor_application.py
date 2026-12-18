import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Boolean, DateTime, Enum, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, VendorApplicationStatus

if TYPE_CHECKING:
    from app.models.identity.administrator import Administrator
    from app.models.identity.user import User
    from app.models.vendors.business_contact import BusinessContact
    from app.models.vendors.business_details import BusinessDetails
    from app.models.vendors.business_permit import BusinessPermit
    from app.models.vendors.vendor_payout import VendorPayout
    from app.models.vendors.vendor_review import VendorReview


class VendorApplication(BaseEntity):
    """Historical vendor onboarding submission linked to a verified User."""

    __tablename__ = "vendor_applications"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    application_status: Mapped[VendorApplicationStatus] = mapped_column(
        Enum(VendorApplicationStatus, native_enum=False, length=40),
        default=VendorApplicationStatus.DRAFT,
        nullable=False,
        index=True,
    )
    service_categories: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    service_specialties: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    service_descriptions: Mapped[str | None] = mapped_column(Text, nullable=True)
    portfolio_references: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON,
        default=list,
        nullable=False,
    )
    tax_identification_masked: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )
    tax_identification_encrypted: Mapped[dict[str, Any] | None] = mapped_column(
        JSON,
        nullable=True,
    )
    tax_acknowledged: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    terms_accepted: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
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

    user: Mapped["User"] = relationship(back_populates="vendor_applications")
    reviewer: Mapped["Administrator | None"] = relationship(
        foreign_keys=[reviewer_admin_id],
    )
    business_details: Mapped["BusinessDetails | None"] = relationship(
        back_populates="application",
        uselist=False,
        cascade="all, delete-orphan",
    )
    contacts: Mapped[list["BusinessContact"]] = relationship(
        back_populates="application",
        cascade="all, delete-orphan",
    )
    permits: Mapped[list["BusinessPermit"]] = relationship(
        back_populates="application",
        cascade="all, delete-orphan",
    )
    payout_onboarding: Mapped["VendorPayout | None"] = relationship(
        back_populates="application",
        uselist=False,
        cascade="all, delete-orphan",
    )
    reviews: Mapped[list["VendorReview"]] = relationship(
        back_populates="application",
    )
