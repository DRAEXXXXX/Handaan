from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Enum, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import AccountStatus, BaseEntity, SoftDeleteMixin

if TYPE_CHECKING:
    from app.models.administration.account_restriction import AccountRestriction
    from app.models.administration.consent import Consent
    from app.models.bookings.booking import Booking
    from app.models.communications.complaint import Complaint
    from app.models.communications.device_token import DeviceToken
    from app.models.communications.notification import Notification
    from app.models.communications.notification_preference import NotificationPreference
    from app.models.communications.review import Review
    from app.models.communications.support_ticket import SupportTicket
    from app.models.events.event import Event
    from app.models.identity.administrator import Administrator
    from app.models.identity.customer_profile import CustomerProfile
    from app.models.inquiries.service_inquiry import ServiceInquiry
    from app.models.transactions.transaction import Transaction
    from app.models.vendors.vendor_application import VendorApplication
    from app.models.vendors.vendor_profile import VendorProfile
    from app.models.verification.account_verification import AccountVerification


class User(BaseEntity, SoftDeleteMixin):
    """Central account identity linked to Firebase Authentication UID."""

    __tablename__ = "users"
    __table_args__ = (
        Index("ix_users_account_status_created_at", "account_status", "created_at"),
    )

    firebase_uid: Mapped[str | None] = mapped_column(
        String(128),
        unique=True,
        nullable=True,
        index=True,
    )
    email: Mapped[str] = mapped_column(
        String(254),
        unique=True,
        nullable=False,
        index=True,
    )
    username: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        index=True,
    )
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    account_status: Mapped[AccountStatus] = mapped_column(
        Enum(AccountStatus, native_enum=False, length=32),
        default=AccountStatus.UNVERIFIED,
        nullable=False,
        index=True,
    )
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    phone_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    customer_profile: Mapped["CustomerProfile | None"] = relationship(
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    vendor_profile: Mapped["VendorProfile | None"] = relationship(
        back_populates="user",
        uselist=False,
    )
    administrator: Mapped["Administrator | None"] = relationship(
        back_populates="user",
        uselist=False,
    )
    verifications: Mapped[list["AccountVerification"]] = relationship(
        back_populates="user",
    )
    vendor_applications: Mapped[list["VendorApplication"]] = relationship(
        back_populates="user",
    )
    events: Mapped[list["Event"]] = relationship(back_populates="owner")
    inquiries: Mapped[list["ServiceInquiry"]] = relationship(back_populates="customer")
    customer_bookings: Mapped[list["Booking"]] = relationship(
        back_populates="customer",
        foreign_keys="Booking.customer_id",
    )
    transactions: Mapped[list["Transaction"]] = relationship(
        back_populates="customer",
        foreign_keys="Transaction.customer_id",
    )
    notifications: Mapped[list["Notification"]] = relationship(back_populates="user")
    device_tokens: Mapped[list["DeviceToken"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    notification_preference: Mapped["NotificationPreference | None"] = relationship(
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    consents: Mapped[list["Consent"]] = relationship(back_populates="user")
    restrictions: Mapped[list["AccountRestriction"]] = relationship(
        back_populates="user",
        foreign_keys="AccountRestriction.user_id",
    )
    reviews_written: Mapped[list["Review"]] = relationship(
        back_populates="customer",
        foreign_keys="Review.customer_id",
    )
    complaints_filed: Mapped[list["Complaint"]] = relationship(
        back_populates="complainant",
        foreign_keys="Complaint.complainant_id",
    )
    support_tickets: Mapped[list["SupportTicket"]] = relationship(
        back_populates="user",
        foreign_keys="SupportTicket.user_id",
    )

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()
