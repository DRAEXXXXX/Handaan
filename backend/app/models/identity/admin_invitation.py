import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import AdminRoleType, BaseEntity, InvitationStatus

if TYPE_CHECKING:
    from app.models.identity.administrator import Administrator
    from app.models.identity.role import Role
    from app.models.identity.user import User


class AdminInvitation(BaseEntity):
    """Time-limited, email-bound System Admin invitation issued by a Super Admin."""

    __tablename__ = "admin_invitations"
    __table_args__ = (
        Index("ix_admin_invitations_email_status", "email", "invitation_status"),
    )

    email: Mapped[str] = mapped_column(String(254), nullable=False, index=True)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    assigned_role_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("roles.id", ondelete="RESTRICT"),
        nullable=False,
    )
    assigned_role_type: Mapped[AdminRoleType] = mapped_column(
        Enum(AdminRoleType, native_enum=False, length=32),
        default=AdminRoleType.SYSTEM_ADMIN,
        nullable=False,
    )
    token_hash: Mapped[str] = mapped_column(
        String(128),
        unique=True,
        nullable=False,
    )
    invitation_status: Mapped[InvitationStatus] = mapped_column(
        Enum(InvitationStatus, native_enum=False, length=32),
        default=InvitationStatus.PENDING,
        nullable=False,
        index=True,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    invited_by_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("administrators.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    accepted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    assigned_role: Mapped["Role"] = relationship()
    invited_by: Mapped["Administrator"] = relationship(
        back_populates="invitations_sent",
        foreign_keys=[invited_by_id],
    )
    accepted_by_user: Mapped["User | None"] = relationship(
        foreign_keys=[accepted_by_user_id],
    )
