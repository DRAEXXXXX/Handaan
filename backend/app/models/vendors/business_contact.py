import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Enum, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, ContactKind

if TYPE_CHECKING:
    from app.models.vendors.vendor_application import VendorApplication


class BusinessContact(BaseEntity):
    """Primary and on-site event-day coordinator contacts for a vendor application."""

    __tablename__ = "business_contacts"

    application_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_applications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    contact_kind: Mapped[ContactKind] = mapped_column(
        Enum(ContactKind, native_enum=False, length=32),
        nullable=False,
    )
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    role_title: Mapped[str] = mapped_column(String(100), nullable=False)
    main_phone: Mapped[str] = mapped_column(String(32), nullable=False)
    backup_phone: Mapped[str] = mapped_column(String(32), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False)

    application: Mapped["VendorApplication"] = relationship(back_populates="contacts")
