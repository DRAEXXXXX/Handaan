from enum import StrEnum


class AccountStatus(StrEnum):
    UNVERIFIED = "unverified"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    DEACTIVATED = "deactivated"


class AdminRoleType(StrEnum):
    SUPER_ADMIN = "super_admin"
    SYSTEM_ADMIN = "system_admin"


class AdminStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"


class InvitationStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class VerificationStatus(StrEnum):
    UNVERIFIED = "unverified"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    REQUIRES_ADDITIONAL_INFORMATION = "requires_additional_information"


class VendorApplicationStatus(StrEnum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    REQUIRES_ADDITIONAL_INFORMATION = "requires_additional_information"


class ReviewDecision(StrEnum):
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    REQUIRES_ADDITIONAL_INFORMATION = "requires_additional_information"


class ContactKind(StrEnum):
    PRIMARY = "primary"
    BACKUP = "backup"
    ONSITE_COORDINATOR = "onsite_coordinator"


class DocumentType(StrEnum):
    GOVERNMENT_ID = "government_id"
    FACE_VERIFICATION = "face_verification"
    BUSINESS_PERMIT = "business_permit"
    TAX_CERTIFICATE = "tax_certificate"
    PORTFOLIO = "portfolio"


class ServiceStatus(StrEnum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    ACTIVE = "active"
    REQUIRES_REVISION = "requires_revision"
    REJECTED = "rejected"
    PAUSED = "paused"
    SUSPENDED = "suspended"
    ARCHIVED = "archived"


class PricingMethod(StrEnum):
    FIXED = "fixed"
    HOURLY = "hourly"
    PER_PERSON = "per_person"
    PER_EVENT = "per_event"
    CUSTOM_QUOTATION = "custom_quotation"


class EventType(StrEnum):
    WEDDING = "wedding"
    BIRTHDAY = "birthday"
    DEBUT = "debut"
    REUNION = "reunion"
    ANNIVERSARY = "anniversary"
    CORPORATE_EVENT = "corporate_event"
    PRIVATE_GATHERING = "private_gathering"
    OTHER = "other"


class EventStatus(StrEnum):
    PLANNING = "planning"
    OPEN_FOR_INQUIRIES = "open_for_inquiries"
    CONFIRMED = "confirmed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class InquiryStatus(StrEnum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    QUOTED = "quoted"
    ACCEPTED = "accepted"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class QuotationStatus(StrEnum):
    DRAFT = "draft"
    SENT = "sent"
    REVISED = "revised"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    EXPIRED = "expired"


class BookingType(StrEnum):
    DIRECT = "direct"
    QUOTATION = "quotation"


class BookingStatus(StrEnum):
    PENDING_CONFIRMATION = "pending_confirmation"
    AWAITING_PAYMENT = "awaiting_payment"
    CONFIRMED = "confirmed"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    DISPUTED = "disputed"


class BookingParticipantRole(StrEnum):
    CUSTOMER = "customer"
    VENDOR = "vendor"
    ONSITE_COORDINATOR = "onsite_coordinator"
    GUEST_CONTACT = "guest_contact"


class PaymentStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    PAID = "paid"
    FAILED = "failed"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"
    PARTIALLY_REFUNDED = "partially_refunded"


class PaymentMethodType(StrEnum):
    XENDIT_EWALLET = "xendit_ewallet"
    XENDIT_CARD = "xendit_card"
    XENDIT_BANK_TRANSFER = "xendit_bank_transfer"
    XENDIT_QRPH = "xendit_qrph"
    BANK_TRANSFER = "bank_transfer"


class TransactionType(StrEnum):
    BOOKING_PAYMENT = "booking_payment"
    REFUND = "refund"
    VENDOR_PAYOUT = "vendor_payout"
    PLATFORM_FEE = "platform_fee"


class RefundStatus(StrEnum):
    REQUESTED = "requested"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    REJECTED = "rejected"


class PayoutStatus(StrEnum):
    PENDING = "pending"
    SCHEDULED = "scheduled"
    PROCESSING = "processing"
    PAID = "paid"
    FAILED = "failed"
    CANCELLED = "cancelled"


class NotificationType(StrEnum):
    BOOKING_UPDATE = "booking_update"
    INQUIRY_RESPONSE = "inquiry_response"
    QUOTATION_RECEIVED = "quotation_received"
    PAYMENT_UPDATE = "payment_update"
    VENDOR_UPDATE = "vendor_update"
    VERIFICATION_UPDATE = "verification_update"
    ADMIN_NOTICE = "admin_notice"
    NEW_MESSAGE = "new_message"
    REVIEW_RECEIVED = "review_received"


class TicketStatus(StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    AWAITING_USER = "awaiting_user"
    RESOLVED = "resolved"
    CLOSED = "closed"


class TicketPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class ComplaintStatus(StrEnum):
    SUBMITTED = "submitted"
    UNDER_INVESTIGATION = "under_investigation"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class RestrictionType(StrEnum):
    WARNING = "warning"
    BOOKING_HOLD = "booking_hold"
    SUSPENSION = "suspension"
    PERMANENT_BAN = "permanent_ban"


class RestorationStatus(StrEnum):
    PENDING = "pending"
    RESTORED = "restored"
    FAILED = "failed"


class AuditStatus(StrEnum):
    ATTEMPT = "attempt"
    SUCCESS = "success"
    FAILED = "failed"


class AuditSeverity(StrEnum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AuditActionType(StrEnum):
    AUTHENTICATION = "authentication"
    ACCOUNT_MANAGEMENT = "account_management"
    ACCOUNT_RECOVERY = "account_recovery"
    ACCOUNT_VERIFICATION = "account_verification"
    VENDOR_MANAGEMENT = "vendor_management"
    SERVICE_MANAGEMENT = "service_management"
    EVENT_MANAGEMENT = "event_management"
    INQUIRY_MANAGEMENT = "inquiry_management"
    QUOTATION_MANAGEMENT = "quotation_management"
    BOOKING_MANAGEMENT = "booking_management"
    PAYMENT_MANAGEMENT = "payment_management"
    REFUND_MANAGEMENT = "refund_management"
    PAYOUT_MANAGEMENT = "payout_management"
    REVIEW_MANAGEMENT = "review_management"
    ADMINISTRATIVE_ACTION = "administrative_action"
    SYSTEM_CONFIGURATION = "system_configuration"
    DATA_ACCESS = "data_access"
    OTHER = "other"


class ActorRole(StrEnum):
    CUSTOMER = "customer"
    VENDOR = "vendor"
    SYSTEM_ADMIN = "system_admin"
    SUPER_ADMIN = "super_admin"
    SYSTEM = "system"
    UNKNOWN = "unknown"


class FirebaseSyncType(StrEnum):
    VERIFICATION_DECISION = "verification_decision"
    VENDOR_APPLICATION_DECISION = "vendor_application_decision"
    USER_DISABLED_STATE = "user_disabled_state"


class FirebaseSyncStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SYNCED = "synced"
    FAILED = "failed"
    PERMANENT_FAILURE = "permanent_failure"
