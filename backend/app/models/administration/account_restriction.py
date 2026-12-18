import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseEntity, RestrictionType
from app.models.base.mixins import utc_now

if TYPE_CHECKING:
    from app.models.identity.administrator import Administrator
    from app.models.identity.user import User


class AccountRestriction(BaseEntity):
    """Administrative warning, hold, or suspension applied to a User."""

    __tablename__ = "account_restrictions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    issued_by_admin_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("administrators.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    restriction_type: Mapped[RestrictionType] = mapped_column(
        Enum(RestrictionType, native_enum=False, length=32),
        nullable=False,
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    ends_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    user: Mapped["User"] = relationship(
        back_populates="restrictions",
        foreign_keys=[user_id],
    )
    issued_by_admin: Mapped["Administrator"] = relationship(
        back_populates="restrictions_issued",
    )
