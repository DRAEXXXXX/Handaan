import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Enum, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, DocumentType

if TYPE_CHECKING:
    from app.models.verification.account_verification import AccountVerification


class IdentityDocument(BaseEntity):
    """Secure storage reference and metadata for customer identity documents."""

    __tablename__ = "identity_documents"

    verification_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("account_verifications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_type: Mapped[DocumentType] = mapped_column(
        Enum(DocumentType, native_enum=False, length=40),
        default=DocumentType.GOVERNMENT_ID,
        nullable=False,
    )
    document_number_masked: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )
    storage_reference: Mapped[str] = mapped_column(String(512), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)

    verification: Mapped["AccountVerification"] = relationship(
        back_populates="identity_documents",
    )
