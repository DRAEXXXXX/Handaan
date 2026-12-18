from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity
from app.models.base.mixins import utc_now

if TYPE_CHECKING:
    from app.models.administration.consent import Consent


class Policy(BaseEntity):
    """Versioned legal policy or terms document."""

    __tablename__ = "policies"
    __table_args__ = (
        UniqueConstraint("policy_type", "version", name="uq_policies_type_version"),
    )

    policy_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content_summary: Mapped[str] = mapped_column(Text, nullable=False)
    effective_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    consents: Mapped[list["Consent"]] = relationship(back_populates="policy")
