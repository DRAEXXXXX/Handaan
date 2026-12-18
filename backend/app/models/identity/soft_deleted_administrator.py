import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Index, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import (
    AdminRoleType,
    AdminStatus,
    BaseEntity,
    RestorationStatus,
)
from app.models.base.mixins import utc_now

if TYPE_CHECKING:
    from app.models.identity.administrator import Administrator
    from app.models.identity.user import User


class SoftDeletedAdministrator(BaseEntity):
    """Historical soft-deletion record for a System Administrator account.

    The record snapshots identity and deletion metadata at the point of deletion
    so the original account remains identifiable without duplicating credentials.
    Authentication secrets are never stored here.
    """

    __tablename__ = "soft_deleted_administrators"
    __table_args__ = (
        UniqueConstraint(
            "original_admin_id",
            "deletion_date",
            name="uq_soft_deleted_administrators_admin_deleted",
        ),
        Index("ix_soft_deleted_administrators_email", "email"),
        Index("ix_soft_deleted_administrators_status", "restoration_status"),
    )

    original_admin_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("administrators.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    username: Mapped[str] = mapped_column(String(50), nullable=False)
    contact_number: Mapped[str | None] = mapped_column(String(30), nullable=True)
    original_role: Mapped[AdminRoleType] = mapped_column(
        Enum(AdminRoleType, native_enum=False, length=32),
        nullable=False,
    )
    deletion_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
        index=True,
    )
    deleted_by_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("administrators.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    deletion_reason: Mapped[str] = mapped_column(Text, nullable=False)
    previous_account_status: Mapped[AdminStatus] = mapped_column(
        Enum(AdminStatus, native_enum=False, length=32),
        nullable=False,
    )
    restoration_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    restored_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("administrators.id", ondelete="SET NULL"),
        nullable=True,
    )
    restoration_status: Mapped[RestorationStatus] = mapped_column(
        Enum(RestorationStatus, native_enum=False, length=32),
        default=RestorationStatus.PENDING,
        nullable=False,
        index=True,
    )

    original_admin: Mapped["Administrator"] = relationship(
        back_populates="soft_delete_records",
        foreign_keys=[original_admin_id],
    )
    user: Mapped["User"] = relationship(foreign_keys=[user_id])
    deleted_by: Mapped["Administrator"] = relationship(foreign_keys=[deleted_by_id])
    restored_by: Mapped["Administrator | None"] = relationship(
        foreign_keys=[restored_by_id],
    )

    @property
    def is_pending(self) -> bool:
        return self.restoration_status == RestorationStatus.PENDING
