import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Enum, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, ContactKind

if TYPE_CHECKING:
    from app.models.verification.account_verification import AccountVerification


class ContactInformation(BaseEntity):
    """Primary and backup contact numbers attached to customer verification."""

    __tablename__ = "contact_information"

    verification_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("account_verifications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    contact_kind: Mapped[ContactKind] = mapped_column(
        Enum(ContactKind, native_enum=False, length=32),
        nullable=False,
    )
    phone_number: Mapped[str] = mapped_column(String(32), nullable=False)
    network_provider: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    verification: Mapped["AccountVerification"] = relationship(back_populates="contacts")
