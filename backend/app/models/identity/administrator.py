import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import AdminRoleType, AdminStatus, BaseEntity

if TYPE_CHECKING:
    from app.models.administration.account_restriction import AccountRestriction
    from app.models.administration.admin_support_request import AdminSupportRequest
    from app.models.communications.complaint import Complaint
    from app.models.communications.review import Review
    from app.models.communications.support_ticket import SupportTicket
    from app.models.identity.admin_audit_log import AdminAuditLog
    from app.models.identity.admin_invitation import AdminInvitation
    from app.models.identity.role import Role
    from app.models.identity.soft_deleted_administrator import SoftDeletedAdministrator
    from app.models.identity.user import User
    from app.models.marketplace.service_moderation_review import ServiceModerationReview
    from app.models.vendors.vendor_review import VendorReview
    from app.models.verification.verification_review import VerificationReview


class Administrator(BaseEntity):
    """Administrative account identity separate from customer/vendor roles."""

    __tablename__ = "administrators"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
        index=True,
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("roles.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    admin_role: Mapped[AdminRoleType] = mapped_column(
        Enum(AdminRoleType, native_enum=False, length=32),
        nullable=False,
        index=True,
    )
    status: Mapped[AdminStatus] = mapped_column(
        Enum(AdminStatus, native_enum=False, length=32),
        default=AdminStatus.ACTIVE,
        nullable=False,
        index=True,
    )
    contact_number: Mapped[str | None] = mapped_column(String(30), nullable=True)
    invited_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("administrators.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("administrators.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    last_modified_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("administrators.id", ondelete="SET NULL"),
        nullable=True,
    )
    suspended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    suspension_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
    )
    deleted_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("administrators.id", ondelete="SET NULL"),
        nullable=True,
    )
    deletion_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship(back_populates="administrator")
    role: Mapped["Role"] = relationship(back_populates="administrators")
    soft_delete_records: Mapped[list["SoftDeletedAdministrator"]] = relationship(
        back_populates="original_admin",
        foreign_keys="SoftDeletedAdministrator.original_admin_id",
    )
    invitations_sent: Mapped[list["AdminInvitation"]] = relationship(
        back_populates="invited_by",
        foreign_keys="AdminInvitation.invited_by_id",
    )
    audit_logs: Mapped[list["AdminAuditLog"]] = relationship(
        back_populates="administrator",
    )
    verification_reviews: Mapped[list["VerificationReview"]] = relationship(
        back_populates="reviewer",
    )
    vendor_reviews: Mapped[list["VendorReview"]] = relationship(
        back_populates="reviewer",
    )
    assigned_tickets: Mapped[list["SupportTicket"]] = relationship(
        back_populates="assigned_admin",
    )
    restrictions_issued: Mapped[list["AccountRestriction"]] = relationship(
        back_populates="issued_by_admin",
    )
    service_moderation_reviews: Mapped[list["ServiceModerationReview"]] = relationship(
        back_populates="reviewer",
    )
    assigned_complaints: Mapped[list["Complaint"]] = relationship(
        back_populates="assigned_admin",
        foreign_keys="Complaint.assigned_admin_id",
    )
    moderated_reviews: Mapped[list["Review"]] = relationship(
        back_populates="moderated_by_admin",
        foreign_keys="Review.moderated_by_admin_id",
    )
    submitted_support_requests: Mapped[list["AdminSupportRequest"]] = relationship(
        back_populates="submitted_by_admin",
        foreign_keys="AdminSupportRequest.submitted_by_admin_id",
    )
    assigned_super_admin_requests: Mapped[list["AdminSupportRequest"]] = relationship(
        back_populates="assigned_super_admin",
        foreign_keys="AdminSupportRequest.assigned_super_admin_id",
    )
