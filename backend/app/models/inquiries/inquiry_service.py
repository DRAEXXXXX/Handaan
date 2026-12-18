import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity

if TYPE_CHECKING:
    from app.models.inquiries.service_inquiry import ServiceInquiry
    from app.models.marketplace.service import Service


class InquiryService(BaseEntity):
    """Associates a ServiceInquiry with one or more target services/categories."""

    __tablename__ = "inquiry_services"

    inquiry_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("service_inquiries.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    service_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("services.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    service_category_name: Mapped[str] = mapped_column(String(120), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    inquiry: Mapped["ServiceInquiry"] = relationship(back_populates="requested_services")
    service: Mapped["Service | None"] = relationship(back_populates="inquiry_links")
