from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.database.session import session_scope
from app.models.administration import (
    AccountRestriction,
    Consent,
    FirebaseSyncRecord,
    Policy,
    SystemConfiguration,
)
from app.models.bookings import (
    Booking,
    BookingParticipant,
    BookingRequirement,
    BookingSchedule,
    BookingStatusHistory,
)
from app.models.communications import (
    Complaint,
    Conversation,
    DeviceToken,
    Message,
    Notification,
    NotificationPreference,
    Rating,
    Review,
    SupportTicket,
)
from app.models.events import Event, EventLocation, EventRequirement
from app.models.identity import (
    AdminAuditLog,
    AdminInvitation,
    Administrator,
    CustomerProfile,
    Permission,
    Role,
    RolePermission,
    SoftDeletedAdministrator,
    User,
)
from app.models.inquiries import (
    InquiryService,
    Quotation,
    QuotationItem,
    ServiceInquiry,
)
from app.models.marketplace import (
    Service,
    ServiceAvailability,
    ServiceCategory,
    ServiceImage,
    ServiceLocation,
    ServicePackage,
    ServicePricing,
)
from app.models.transactions import (
    Payment,
    PaymentWebhook,
    Payout,
    PlatformFee,
    Refund,
    Transaction,
)
from app.models.vendors import (
    BusinessContact,
    BusinessDetails,
    BusinessPermit,
    VendorApplication,
    VendorPayout,
    VendorProfile,
    VendorReview,
)
from app.models.verification import (
    AccountVerification,
    Address,
    ContactInformation,
    IdentityDocument,
    VerificationReview,
)
from app.scripts.seeders.seeder_utils import ensure_safe_seed_environment

# Ordered strictly from leaf dependencies up to root entities.
RESET_MODEL_ORDER = [
    PaymentWebhook,
    Refund,
    Payout,
    PlatformFee,
    Payment,
    Transaction,
    Message,
    Conversation,
    DeviceToken,
    NotificationPreference,
    Notification,
    Review,
    Rating,
    Complaint,
    SupportTicket,
    BookingStatusHistory,
    BookingRequirement,
    BookingSchedule,
    BookingParticipant,
    Booking,
    QuotationItem,
    Quotation,
    InquiryService,
    ServiceInquiry,
    EventRequirement,
    EventLocation,
    Event,
    ServiceImage,
    ServiceLocation,
    ServiceAvailability,
    ServicePricing,
    ServicePackage,
    Service,
    ServiceCategory,
    VendorReview,
    VendorPayout,
    BusinessPermit,
    BusinessContact,
    BusinessDetails,
    VendorProfile,
    VendorApplication,
    VerificationReview,
    IdentityDocument,
    Address,
    ContactInformation,
    AccountVerification,
    Consent,
    Policy,
    SystemConfiguration,
    FirebaseSyncRecord,
    AccountRestriction,
    AdminAuditLog,
    # AuditTrail is intentionally excluded: audit_trails is strictly append-only
    # and enforced at the database level via UPDATE/DELETE immutability triggers.
    AdminInvitation,
    SoftDeletedAdministrator,
    Administrator,
    RolePermission,
    Permission,
    Role,
    CustomerProfile,
    User,
]


def reset_seed_data(session: Session) -> dict[str, int]:
    """Delete ONLY rows explicitly tagged with is_seed_data=True."""
    deleted_counts: dict[str, int] = {}
    for model_cls in RESET_MODEL_ORDER:
        stmt = delete(model_cls).where(model_cls.is_seed_data.is_(True))
        result = session.execute(stmt)
        count = int(result.rowcount or 0)
        if count > 0:
            deleted_counts[model_cls.__tablename__] = count
    return deleted_counts


def main() -> None:
    ensure_safe_seed_environment()
    with session_scope() as session:
        deleted = reset_seed_data(session)
        total = sum(deleted.values())
        print(f"[reset_seed_data] deleted_total={total} tables={len(deleted)}")


if __name__ == "__main__":
    main()
