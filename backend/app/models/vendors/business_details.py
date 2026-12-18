import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity

if TYPE_CHECKING:
    from app.models.vendors.vendor_application import VendorApplication


class BusinessDetails(BaseEntity):
    """Business identity and operational scope for a vendor application."""

    __tablename__ = "business_details"

    application_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_applications.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    legal_business_name: Mapped[str] = mapped_column(String(200), nullable=False)
    business_entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    business_address: Mapped[str] = mapped_column(String(500), nullable=False)
    operating_address: Mapped[str] = mapped_column(String(500), nullable=False)
    service_coverage: Mapped[str] = mapped_column(String(300), nullable=False)
    years_in_operation: Mapped[int] = mapped_column(Integer, nullable=False)
    number_of_staff: Mapped[int] = mapped_column(Integer, nullable=False)

    application: Mapped["VendorApplication"] = relationship(
        back_populates="business_details",
    )
