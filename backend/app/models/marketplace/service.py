import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, PricingMethod, ServiceStatus, SoftDeleteMixin

if TYPE_CHECKING:
    from app.models.identity.administrator import Administrator
    from app.models.inquiries.inquiry_service import InquiryService
    from app.models.marketplace.service_availability import ServiceAvailability
    from app.models.marketplace.service_category import ServiceCategory
    from app.models.marketplace.service_image import ServiceImage
    from app.models.marketplace.service_location import ServiceLocation
    from app.models.marketplace.service_moderation_review import ServiceModerationReview
    from app.models.marketplace.service_package import ServicePackage
    from app.models.marketplace.service_pricing import ServicePricing
    from app.models.vendors.vendor_profile import VendorProfile


class Service(BaseEntity, SoftDeleteMixin):
    """Event service offering published by an approved vendor."""

    __tablename__ = "services"
    __table_args__ = (
        Index("ix_services_vendor_status", "vendor_id", "status"),
    )

    vendor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_profiles.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("service_categories.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    specialty: Mapped[str] = mapped_column(String(120), nullable=False)
    starting_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    pricing_method: Mapped[PricingMethod] = mapped_column(
        Enum(PricingMethod, native_enum=False, length=32),
        default=PricingMethod.FIXED,
        nullable=False,
    )
    status: Mapped[ServiceStatus] = mapped_column(
        Enum(ServiceStatus, native_enum=False, length=32),
        default=ServiceStatus.PENDING_REVIEW,
        nullable=False,
        index=True,
    )
    service_coverage: Mapped[str] = mapped_column(String(300), nullable=False)
    additional_requirements: Mapped[str | None] = mapped_column(Text, nullable=True)
    moderation_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("administrators.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    vendor: Mapped["VendorProfile"] = relationship(back_populates="services")
    category: Mapped["ServiceCategory"] = relationship(back_populates="services")
    packages: Mapped[list["ServicePackage"]] = relationship(
        back_populates="service",
        cascade="all, delete-orphan",
    )
    pricing_tiers: Mapped[list["ServicePricing"]] = relationship(
        back_populates="service",
        cascade="all, delete-orphan",
    )
    availabilities: Mapped[list["ServiceAvailability"]] = relationship(
        back_populates="service",
        cascade="all, delete-orphan",
    )
    locations: Mapped[list["ServiceLocation"]] = relationship(
        back_populates="service",
        cascade="all, delete-orphan",
    )
    images: Mapped[list["ServiceImage"]] = relationship(
        back_populates="service",
        cascade="all, delete-orphan",
    )
    inquiry_links: Mapped[list["InquiryService"]] = relationship(
        back_populates="service",
    )
    reviewer: Mapped["Administrator | None"] = relationship(
        foreign_keys=[reviewed_by_admin_id],
    )
    moderation_reviews: Mapped[list["ServiceModerationReview"]] = relationship(
        back_populates="service",
        cascade="all, delete-orphan",
    )
