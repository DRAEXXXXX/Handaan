import uuid
from datetime import date

from sqlalchemy import asc, select
from sqlalchemy.orm import Session, selectinload

from app.models.base import PricingMethod, ServiceStatus
from app.models.marketplace import (
    Service,
    ServiceAvailability,
    ServiceCategory,
    ServicePackage,
)
from app.models.vendors import VendorProfile
from app.repositories.base import BaseRepository


class MarketplaceRepository(BaseRepository[Service]):
    """Repository for querying marketplace services, vendor catalogs, and availability."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, Service)

    def list_categories(self) -> list[ServiceCategory]:
        stmt = (
            select(ServiceCategory)
            .where(ServiceCategory.is_active.is_(True))
            .order_by(asc(ServiceCategory.name))
        )
        return list(self._session.scalars(stmt).all())

    def list_active_by_category(self, category_id: uuid.UUID) -> list[Service]:
        stmt = (
            select(Service)
            .join(VendorProfile, Service.vendor_id == VendorProfile.id)
            .where(
                Service.category_id == category_id,
                Service.status == ServiceStatus.ACTIVE,
                Service.deleted_at.is_(None),
                VendorProfile.is_active.is_(True),
                VendorProfile.deleted_at.is_(None),
            )
        )
        return list(self._session.scalars(stmt).all())

    def get_category_by_slug(self, slug: str) -> ServiceCategory | None:
        stmt = select(ServiceCategory).where(ServiceCategory.slug == slug)
        return self._session.scalar(stmt)

    def list_active_services(
        self,
        *,
        category_slug: str | None = None,
        pricing_method: PricingMethod | None = None,
        query: str | None = None,
    ) -> list[Service]:
        stmt = (
            select(Service)
            .join(VendorProfile, Service.vendor_id == VendorProfile.id)
            .join(ServiceCategory, Service.category_id == ServiceCategory.id)
            .options(
                selectinload(Service.category),
                selectinload(Service.vendor),
                selectinload(Service.packages),
                selectinload(Service.pricing_tiers),
                selectinload(Service.locations),
                selectinload(Service.images),
                selectinload(Service.availabilities),
            )
            .where(
                Service.status == ServiceStatus.ACTIVE,
                Service.deleted_at.is_(None),
                VendorProfile.is_active.is_(True),
                VendorProfile.deleted_at.is_(None),
            )
        )
        if category_slug:
            stmt = stmt.where(ServiceCategory.slug == category_slug.strip().lower())
        if pricing_method is not None:
            stmt = stmt.where(Service.pricing_method == pricing_method)
        if query and query.strip():
            term = f"%{query.strip()}%"
            stmt = stmt.where(
                Service.name.ilike(term)
                | Service.description.ilike(term)
                | Service.specialty.ilike(term)
                | Service.service_coverage.ilike(term)
                | VendorProfile.business_name.ilike(term)
            )
        stmt = stmt.order_by(asc(Service.name))
        return list(self._session.scalars(stmt).all())

    def get_service_detail(self, service_id: uuid.UUID) -> Service | None:
        stmt = (
            select(Service)
            .options(
                selectinload(Service.category),
                selectinload(Service.vendor),
                selectinload(Service.packages),
                selectinload(Service.pricing_tiers),
                selectinload(Service.locations),
                selectinload(Service.images),
                selectinload(Service.availabilities),
            )
            .where(Service.id == service_id, Service.deleted_at.is_(None))
        )
        return self._session.scalar(stmt)

    def list_vendor_services(self, vendor_id: uuid.UUID) -> list[Service]:
        stmt = (
            select(Service)
            .options(
                selectinload(Service.category),
                selectinload(Service.packages),
                selectinload(Service.pricing_tiers),
                selectinload(Service.locations),
                selectinload(Service.images),
                selectinload(Service.availabilities),
            )
            .where(Service.vendor_id == vendor_id, Service.deleted_at.is_(None))
            .order_by(asc(Service.created_at))
        )
        return list(self._session.scalars(stmt).all())

    def get_package_for_service(
        self,
        *,
        package_id: uuid.UUID,
        service_id: uuid.UUID,
    ) -> ServicePackage | None:
        stmt = select(ServicePackage).where(
            ServicePackage.id == package_id,
            ServicePackage.service_id == service_id,
        )
        return self._session.scalar(stmt)

    def get_availability_slot(
        self,
        *,
        service_id: uuid.UUID,
        target_date: date,
    ) -> ServiceAvailability | None:
        stmt = select(ServiceAvailability).where(
            ServiceAvailability.service_id == service_id,
            ServiceAvailability.available_date == target_date,
        )
        return self._session.scalar(stmt)

    def list_availability_for_service(
        self,
        service_id: uuid.UUID,
    ) -> list[ServiceAvailability]:
        stmt = (
            select(ServiceAvailability)
            .where(ServiceAvailability.service_id == service_id)
            .order_by(asc(ServiceAvailability.available_date))
        )
        return list(self._session.scalars(stmt).all())
