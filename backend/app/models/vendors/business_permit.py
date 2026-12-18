import uuid
from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import Date, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity

if TYPE_CHECKING:
    from app.models.vendors.vendor_application import VendorApplication


class BusinessPermit(BaseEntity):
    """Business permit and compliance document reference."""

    __tablename__ = "business_permits"

    application_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_applications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    permit_type: Mapped[str] = mapped_column(String(100), nullable=False)
    permit_number_masked: Mapped[str | None] = mapped_column(String(64), nullable=True)
    storage_reference: Mapped[str] = mapped_column(String(512), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    expires_on: Mapped[date | None] = mapped_column(Date, nullable=True)

    application: Mapped["VendorApplication"] = relationship(back_populates="permits")
