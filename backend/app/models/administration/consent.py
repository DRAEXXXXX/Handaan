import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity
from app.models.base.mixins import utc_now

if TYPE_CHECKING:
    from app.models.administration.policy import Policy
    from app.models.identity.user import User


class Consent(BaseEntity):
    """Audit-friendly record of a user's legal or marketing consent."""

    __tablename__ = "consents"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    policy_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("policies.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    consent_given: Mapped[bool] = mapped_column(Boolean, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    source_channel: Mapped[str] = mapped_column(
        String(64),
        default="flutter_app",
        nullable=False,
    )

    user: Mapped["User"] = relationship(back_populates="consents")
    policy: Mapped["Policy"] = relationship(back_populates="consents")
