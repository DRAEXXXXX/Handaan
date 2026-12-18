from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.session import session_scope
from app.models.base import (
    ActorRole,
    AuditActionType,
    AuditSeverity,
    AuditStatus,
    NotificationType,
    TicketPriority,
    TicketStatus,
)
from app.models.bookings import Booking
from app.models.communications import (
    Conversation,
    Message,
    Notification,
    Rating,
    Review,
    SupportTicket,
)
from app.models.identity import Administrator, AuditTrail, User
from app.models.vendors import VendorProfile
from app.scripts.seeders.seeder_utils import (
    SeederStats,
    ensure_safe_seed_environment,
    get_or_create_by_id,
    get_or_create_by_unique,
    stable_seed_uuid,
)


def seed_notifications(session: Session) -> SeederStats:
    stats = SeederStats("seed_notifications")
    now = datetime.now(timezone.utc)

    verified_customer = session.scalar(
        select(User).where(User.email == "verified@handaan.local")
    )
    applicant = session.scalar(
        select(User).where(User.email == "applicant@handaan.local")
    )
    vendor = session.scalar(select(VendorProfile).limit(1))
    booking = session.scalar(
        select(Booking).where(Booking.booking_reference == "BK-2027-0001")
    )
    sys_admin = session.scalar(select(Administrator).limit(1))

    if not all([verified_customer, vendor, booking]):
        raise RuntimeError("Missing prerequisites. Run earlier seeders first.")

    get_or_create_by_id(
        session,
        Notification,
        stable_seed_uuid("notif:verified:booking"),
        lambda: Notification(
            user_id=verified_customer.id,
            notification_type=NotificationType.BOOKING_UPDATE,
            title="Booking Completed",
            body="Your booking BK-2027-0001 has been marked completed.",
            reference_entity="booking",
            reference_id=str(booking.id),
            is_read=False,
            is_seed_data=True,
        ),
        stats,
    )

    if applicant is not None:
        get_or_create_by_id(
            session,
            Notification,
            stable_seed_uuid("notif:applicant:vendor_review"),
            lambda: Notification(
                user_id=applicant.id,
                notification_type=NotificationType.VENDOR_UPDATE,
                title="Vendor Application Under Review",
                body="Your vendor application is currently under review by an administrator.",
                reference_entity="vendor_application",
                reference_id=str(applicant.id),
                is_read=False,
                is_seed_data=True,
            ),
            stats,
        )

    conv = get_or_create_by_id(
        session,
        Conversation,
        stable_seed_uuid("conv:verified:vendor"),
        lambda: Conversation(
            customer_id=verified_customer.id,
            vendor_id=vendor.id,
            booking_id=booking.id,
            subject="Setup timeline for BK-2027-0001",
            last_message_at=now,
            is_seed_data=True,
        ),
        stats,
    )
    get_or_create_by_id(
        session,
        Message,
        stable_seed_uuid("msg:conv1:1"),
        lambda: Message(
            conversation_id=conv.id,
            sender_user_id=verified_customer.id,
            body="Hi! Confirming ingress time at 10:00 AM on Feb 14.",
            is_read=True,
            sent_at=now,
            is_seed_data=True,
        ),
        stats,
    )

    get_or_create_by_id(
        session,
        Review,
        stable_seed_uuid("review:bk1:customer"),
        lambda: Review(
            booking_id=booking.id,
            customer_id=verified_customer.id,
            vendor_id=vendor.id,
            rating_score=5,
            title="Seamless Pavilion & Catering Execution",
            comment="Everything was ready ahead of schedule and guests loved the buffet.",
            is_published=True,
            is_seed_data=True,
        ),
        stats,
    )
    get_or_create_by_unique(
        session,
        Rating,
        Rating.vendor_id == vendor.id,
        stable_seed_uuid("rating:vendor"),
        lambda: Rating(
            vendor_id=vendor.id,
            average_score=Decimal("5.00"),
            total_reviews=1,
            five_star_count=1,
            is_seed_data=True,
        ),
        stats,
    )

    get_or_create_by_unique(
        session,
        SupportTicket,
        SupportTicket.ticket_reference == "TKT-2027-0001",
        stable_seed_uuid("ticket:TKT-2027-0001"),
        lambda: SupportTicket(
            ticket_reference="TKT-2027-0001",
            user_id=verified_customer.id,
            assigned_admin_id=sys_admin.id if sys_admin else None,
            subject="Official Receipt Copy Request",
            description="Requesting PDF copy of official receipt for BK-2027-0001.",
            priority=TicketPriority.LOW,
            status=TicketStatus.OPEN,
            is_seed_data=True,
        ),
        stats,
    )

    super_admin_user = session.scalar(
        select(User).where(User.email == "superadmin@handaan.local")
    )
    sys_admin_user = session.scalar(
        select(User).where(User.email == "admin@handaan.local")
    )
    vendor_user = session.scalar(
        select(User).where(User.email == "vendor@handaan.local")
    )
    unverified_customer = session.scalar(
        select(User).where(User.email == "customer@handaan.local")
    )

    audit_entries = [
        (
            "audit_seed:cust_auth_attempt",
            str(unverified_customer.id) if unverified_customer else "customer_dev",
            unverified_customer.full_name if unverified_customer else "Carlo Mendoza",
            ActorRole.CUSTOMER.value,
            AuditStatus.ATTEMPT,
            AuditActionType.AUTHENTICATION,
            AuditSeverity.INFO,
            "user",
            str(unverified_customer.id) if unverified_customer else None,
            "Customer initiated sign-in verification challenge.",
            None,
            {"channel": "email"},
        ),
        (
            "audit_seed:cust_payment_success",
            str(verified_customer.id),
            verified_customer.full_name,
            ActorRole.CUSTOMER.value,
            AuditStatus.SUCCESS,
            AuditActionType.PAYMENT_MANAGEMENT,
            AuditSeverity.MEDIUM,
            "booking",
            str(booking.id),
            "Booking deposit settled cleanly via payment gateway.",
            None,
            {"bookingReference": booking.booking_reference, "currency": "PHP"},
        ),
        (
            "audit_seed:vendor_service_update",
            str(vendor_user.id) if vendor_user else str(vendor.user_id),
            vendor_user.full_name if vendor_user else vendor.business_name,
            ActorRole.VENDOR.value,
            AuditStatus.SUCCESS,
            AuditActionType.SERVICE_MANAGEMENT,
            AuditSeverity.LOW,
            "vendor_profile",
            str(vendor.id),
            "Vendor published updated event package pricing and availability.",
            None,
            {"businessName": vendor.business_name},
        ),
        (
            "audit_seed:sysadmin_kyc_review",
            str(sys_admin_user.id) if sys_admin_user else "sysadmin",
            sys_admin_user.full_name if sys_admin_user else "System Admin",
            ActorRole.SYSTEM_ADMIN.value,
            AuditStatus.SUCCESS,
            AuditActionType.ACCOUNT_VERIFICATION,
            AuditSeverity.HIGH,
            "user",
            str(verified_customer.id),
            "System Administrator approved customer KYC verification submission.",
            None,
            {"decision": "approved"},
        ),
        (
            "audit_seed:superadmin_policy_config",
            str(super_admin_user.id) if super_admin_user else "superadmin",
            super_admin_user.full_name if super_admin_user else "Super Admin",
            ActorRole.SUPER_ADMIN.value,
            AuditStatus.SUCCESS,
            AuditActionType.SYSTEM_CONFIGURATION,
            AuditSeverity.HIGH,
            "system_configuration",
            "platform_fee_percent",
            "Super Administrator verified platform fee baseline configuration.",
            None,
            {"configKey": "platform_fee_percent", "value": "10.00"},
        ),
        (
            "audit_seed:system_webhook_fail",
            "system",
            "Handaan Reconciliation Worker",
            ActorRole.SYSTEM.value,
            AuditStatus.FAILED,
            AuditActionType.PAYOUT_MANAGEMENT,
            AuditSeverity.CRITICAL,
            "payout",
            "payout-reconcile-seed",
            "Automated payout reconciliation encountered transient upstream timeout.",
            "Upstream payout gateway timed out after 30s; queued for retry.",
            {"attempt": 1, "retryScheduled": True},
        ),
    ]
    for (
        seed_key,
        uid_val,
        uname_val,
        role_val,
        status_val,
        action_val,
        severity_val,
        target_entity_val,
        target_id_val,
        desc_val,
        fail_val,
        meta_val,
    ) in audit_entries:
        get_or_create_by_id(
            session,
            AuditTrail,
            stable_seed_uuid(seed_key),
            lambda uid=uid_val, un=uname_val, rl=role_val, st=status_val, ac=action_val, sv=severity_val, te=target_entity_val, ti=target_id_val, ds=desc_val, fr=fail_val, md=meta_val, sk=seed_key: AuditTrail(
                user_id=uid,
                user_name=un,
                actor_role=rl,
                date_time=now,
                status=st,
                action_type=ac,
                severity=sv,
                target_entity=te,
                target_id=ti,
                description=ds,
                failure_reason=fr,
                event_metadata=md,
                correlation_id=str(stable_seed_uuid(f"corr:{sk}")),
                is_seed_data=True,
            ),
            stats,
        )

    stats.details["notifications"] = session.scalar(
        select(func.count(Notification.id))
    ) or 0
    return stats


def main() -> None:
    ensure_safe_seed_environment()
    with session_scope() as session:
        stats = seed_notifications(session)
        stats.print_summary()


if __name__ == "__main__":
    main()
