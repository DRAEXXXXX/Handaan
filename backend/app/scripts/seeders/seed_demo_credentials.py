"""Idempotent Firebase-synced demo account credentials and complete activity seeder.

Provisions real Firebase Auth + Firestore identities for:
- 1 System Administrator (demo.sysadmin01@handaan.demo)
- 3 Non-Verified Customers (demo.customer07..09@handaan.demo)
- 6 Verified Customers (demo.customer01..06@handaan.demo)
- 8 Approved Vendors (demo.vendor01..08@handaan.demo)

And ensures every customer, vendor, and system administrator has relationally
consistent activity across all required workflow states.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import session_scope
from app.models.base import (
    AccountStatus,
    AdminRoleType,
    AdminStatus,
    AuditActionType,
    AuditSeverity,
    AuditStatus,
    BookingParticipantRole,
    BookingStatus,
    BookingType,
    EventStatus,
    EventType,
    InquiryStatus,
    NotificationType,
    PaymentMethodType,
    PaymentStatus,
    ReviewDecision,
    ServiceStatus,
    TicketPriority,
    TicketStatus,
    TransactionType,
)
from app.models.bookings import (
    Booking,
    BookingParticipant,
    BookingRequirement,
    BookingStatusHistory,
)
from app.models.communications import Notification, SupportTicket
from app.models.events import Event
from app.models.identity import (
    Administrator,
    AuditTrail,
    CustomerProfile,
    Role,
    User,
)
from app.models.inquiries import InquiryService, ServiceInquiry
from app.models.marketplace import DiscoveryQueryLog, Service, ServiceModerationReview
from app.models.transactions import Payment, PlatformFee, Transaction
from app.models.vendors import VendorApplication, VendorProfile, VendorReview
from app.models.verification import AccountVerification, VerificationReview
from app.scripts.seeders.seed_demo_expansion import seed_demo_expansion
from app.scripts.seeders.seeder_utils import (
    SEED_NAMESPACE,
    SeederStats,
    ensure_safe_seed_environment,
    is_firebase_sync_enabled,
)
from app.services.firebase_identity_service import FirebaseIdentityService

DEMO_ROLE_PASSWORDS: dict[str, str] = {
    "system_admin": "Handaan@DemoSys2026!",
    "customer": "Handaan@DemoCust2026!",
    "vendor": "Handaan@DemoVend2026!",
}

MANIFEST_PATH = Path(__file__).resolve().parents[3] / "demo_credentials_manifest.local.md"


def _cred_id(key: str) -> uuid.UUID:
    return uuid.uuid5(SEED_NAMESPACE, f"demo_cred:{key}")


def _resolve_demo_uid(
    *,
    email: str,
    password: str,
    display_name: str,
    seed_key: str,
    custom_claims: dict[str, str] | None = None,
) -> str:
    if is_firebase_sync_enabled():
        fb = FirebaseIdentityService()
        return fb.ensure_dev_user(
            email=email,
            password=password,
            display_name=display_name,
            custom_claims=custom_claims,
        )
    return f"demo_fb_{_cred_id(seed_key).hex[:24]}"


def seed_demo_credentials(session: Session) -> SeederStats:
    stats = SeederStats("seed_demo_credentials")
    now = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)

    # Ensure base demo dataset exists first.
    if session.scalar(select(User).where(User.email == "demo.customer01@handaan.demo")) is None:
        stats.merge(seed_demo_expansion(session))

    sys_role = session.scalar(select(Role).where(Role.name == "system_admin"))
    if sys_role is None:
        raise RuntimeError("Missing system_admin Role; run seed_all/seed_demo_expansion first.")

    # ------------------------------------------------------------------
    # 1. Dedicated Demo System Administrator
    # ------------------------------------------------------------------
    sysadmin_email = "demo.sysadmin01@handaan.demo"
    sysadmin_uid = _resolve_demo_uid(
        email=sysadmin_email,
        password=DEMO_ROLE_PASSWORDS["system_admin"],
        display_name="Marco Villanueva",
        seed_key="sysadmin:01",
        custom_claims={"adminRole": "system_admin"},
    )
    sysadmin_user = session.scalar(select(User).where(User.email == sysadmin_email))
    if sysadmin_user is None:
        sysadmin_user = User(
            id=_cred_id("user:sysadmin01"),
            firebase_uid=sysadmin_uid,
            email=sysadmin_email,
            username="demo_sysadmin_01",
            first_name="Marco",
            last_name="Villanueva",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
            phone_verified=True,
            is_seed_data=True,
        )
        session.add(sysadmin_user)
        session.flush()
        stats.created += 1
    elif sysadmin_user.firebase_uid != sysadmin_uid:
        sysadmin_user.firebase_uid = sysadmin_uid
        stats.updated += 1
    else:
        stats.skipped += 1

    demo_sysadmin = session.scalar(
        select(Administrator).where(Administrator.user_id == sysadmin_user.id)
    )
    if demo_sysadmin is None:
        demo_sysadmin = Administrator(
            id=_cred_id("admin:sysadmin01"),
            user_id=sysadmin_user.id,
            role_id=sys_role.id,
            admin_role=AdminRoleType.SYSTEM_ADMIN,
            status=AdminStatus.ACTIVE,
            is_seed_data=True,
        )
        session.add(demo_sysadmin)
        session.flush()
        stats.created += 1
    else:
        stats.skipped += 1

    # Sync System Admin to Firestore
    if is_firebase_sync_enabled():
        fb = FirebaseIdentityService()
        fb.sync_user_profile(
            uid=sysadmin_uid,
            first_name="Marco",
            surname="Villanueva",
            email=sysadmin_email,
            username="demo_sysadmin_01",
            role="customer",
            account_status="active",
            verification_status="approved",
            vendor_application_status="not_applied",
        )
        fb.sync_administrator_profile(
            uid=sysadmin_uid,
            first_name="Marco",
            surname="Villanueva",
            email=sysadmin_email,
            role="system_admin",
            status="active",
            permissions=["review_verifications", "review_vendor_applications"],
        )

    # ------------------------------------------------------------------
    # 2. Provision Firebase Auth + Firestore for 9 Demo Customers (6 Verified + 3 Non-Verified)
    # ------------------------------------------------------------------
    for c_idx in range(1, 10):
        email = f"demo.customer{c_idx:02d}@handaan.demo"
        user = session.scalar(select(User).where(User.email == email))
        if user is None:
            continue
        c_profile = session.scalar(
            select(CustomerProfile).where(CustomerProfile.user_id == user.id)
        )
        c_kyc = session.scalar(
            select(AccountVerification).where(AccountVerification.user_id == user.id)
        )
        fb_uid = _resolve_demo_uid(
            email=email,
            password=DEMO_ROLE_PASSWORDS["customer"],
            display_name=f"{user.first_name} {user.last_name}",
            seed_key=f"customer:{c_idx:02d}",
        )
        if user.firebase_uid != fb_uid:
            user.firebase_uid = fb_uid
            stats.updated += 1
        else:
            stats.skipped += 1

        if is_firebase_sync_enabled():
            fb = FirebaseIdentityService()
            ver_str = (
                c_profile.verification_status.value
                if c_profile is not None
                else "not_submitted"
            )
            if ver_str == "unverified":
                ver_str = "not_submitted"
            fb.sync_user_profile(
                uid=fb_uid,
                first_name=user.first_name,
                surname=user.last_name,
                email=email,
                username=user.username,
                role="customer",
                account_status=user.account_status.value,
                verification_status=ver_str,
                vendor_application_status="not_applied",
                marketing_opt_in=bool(c_profile.marketing_opt_in) if c_profile else False,
            )
            if c_kyc is not None:
                fb.sync_account_verification(
                    uid=fb_uid,
                    residential_address=f"{c_idx}00 Roxas Ave., Davao City",
                    primary_contact_number=f"+6391755500{c_idx:02d}",
                    backup_contact_number=f"+6391855500{c_idx:02d}",
                    billing_address=f"{c_idx}00 Roxas Ave., Davao City",
                    id_doc_ref={
                        "fileName": f"demo_id_{c_idx:02d}.jpg",
                        "storagePath": f"https://res.cloudinary.com/dfqsud2z/image/upload/v1/handaan/seed/demo_id_{c_idx:02d}.jpg",
                        "sizeBytes": 180000,
                    },
                    face_doc_ref={
                        "fileName": f"demo_face_{c_idx:02d}.jpg",
                        "storagePath": f"https://res.cloudinary.com/dfqsud2z/image/upload/v1/handaan/seed/demo_face_{c_idx:02d}.jpg",
                        "sizeBytes": 120000,
                    },
                    verification_status=c_kyc.verification_status.value,
                )

    # ------------------------------------------------------------------
    # 3. Provision Firebase Auth + Firestore for 8 Approved Demo Vendors
    # ------------------------------------------------------------------
    for v_idx in range(1, 9):
        email = f"demo.vendor{v_idx:02d}@handaan.demo"
        user = session.scalar(select(User).where(User.email == email))
        if user is None:
            continue
        vp = session.scalar(select(VendorProfile).where(VendorProfile.user_id == user.id))
        va = session.scalar(
            select(VendorApplication).where(VendorApplication.user_id == user.id)
        )
        fb_uid = _resolve_demo_uid(
            email=email,
            password=DEMO_ROLE_PASSWORDS["vendor"],
            display_name=vp.business_name if vp else f"{user.first_name} {user.last_name}",
            seed_key=f"vendor:{v_idx:02d}",
        )
        if user.firebase_uid != fb_uid:
            user.firebase_uid = fb_uid
            stats.updated += 1
        else:
            stats.skipped += 1

        if is_firebase_sync_enabled():
            fb = FirebaseIdentityService()
            fb.sync_user_profile(
                uid=fb_uid,
                first_name=user.first_name,
                surname=user.last_name,
                email=email,
                username=user.username,
                role="vendor",
                account_status="active",
                verification_status="approved",
                vendor_application_status="approved",
                marketing_opt_in=True,
            )
            if va is not None and vp is not None:
                fb.sync_vendor_application(
                    uid=fb_uid,
                    business_details={
                        "businessName": vp.business_name,
                        "businessType": "Sole Proprietorship",
                        "businessAddress": f"{v_idx}50 Matina Town Square, Davao City",
                        "businessEmail": email,
                        "businessPhone": f"+6391788800{v_idx:02d}",
                        "yearsInOperation": 4 + v_idx,
                    },
                    contact_details={
                        "primaryContact": {
                            "fullName": f"{user.first_name} {user.last_name}",
                            "roleTitle": "Owner / Manager",
                            "mainNumber": f"+6391788800{v_idx:02d}",
                            "backupNumber": f"+6391888800{v_idx:02d}",
                            "email": email,
                        }
                    },
                    service_categories=["Catering", "Venues", "Photography"],
                    service_specialties=["Weddings", "Debuts", "Corporate Events"],
                    portfolio_references=[],
                    compliance_document_references=[],
                    tax_tin=f"***-***-7{v_idx:02d}-000",
                    payout_onboarding_reference={
                        "payoutMethod": "Bank Transfer (BPI)",
                        "maskedAccount": f"****80{v_idx:02d}",
                        "status": "approved",
                    },
                    application_status="approved",
                )

    # ------------------------------------------------------------------
    # 4. Fill Remaining Activity & Workflow States
    # ------------------------------------------------------------------
    # 4a. Non-verified customer limited activity (customer07..09)
    for nv_idx in (7, 8, 9):
        nv_user = session.scalar(
            select(User).where(User.email == f"demo.customer{nv_idx:02d}@handaan.demo")
        )
        if nv_user is None:
            continue

        # Discovery query log
        d_id = _cred_id(f"nv_disc:{nv_idx}")
        if session.get(DiscoveryQueryLog, d_id) is None:
            session.add(
                DiscoveryQueryLog(
                    id=d_id,
                    query_hash=f"demonvhash{nv_idx:054d}",
                    query_length=38,
                    extraction_mode="deterministic",
                    provider_name="deterministic",
                    extracted_event_type=EventType.BIRTHDAY.value,
                    extracted_categories=["Catering"],
                    matched_service_count=3,
                    latency_ms=95,
                    fallback_used=True,
                    is_refinement=False,
                    actor_role="customer",
                    user_id=nv_user.id,
                    is_seed_data=True,
                )
            )
            stats.created += 1

        # Support ticket assigned to demo_sysadmin
        t_id = _cred_id(f"nv_ticket:{nv_idx}")
        if session.get(SupportTicket, t_id) is None:
            session.add(
                SupportTicket(
                    id=t_id,
                    ticket_reference=f"TKT-DEMO-NV{nv_idx:02d}",
                    user_id=nv_user.id,
                    assigned_admin_id=demo_sysadmin.id,
                    subject=f"[Demo] Account verification inquiry (#{nv_idx:02d})",
                    description="[Demo] Checking requirements to complete customer KYC verification.",
                    priority=TicketPriority.MEDIUM,
                    status=TicketStatus.IN_PROGRESS if nv_idx == 8 else TicketStatus.OPEN,
                    is_seed_data=True,
                )
            )
            stats.created += 1

        # Welcome / KYC status notification
        n_id = _cred_id(f"nv_notif:{nv_idx}")
        if session.get(Notification, n_id) is None:
            session.add(
                Notification(
                    id=n_id,
                    user_id=nv_user.id,
                    notification_type=NotificationType.VERIFICATION_UPDATE,
                    title="[Demo] Complete Verification to Unlock Bookings",
                    body="[Demo] Submit valid ID and selfie verification to send inquiries and book services.",
                    is_read=False,
                    is_seed_data=True,
                )
            )
            stats.created += 1

    # VerificationReview for demo.customer09 (rejected) by demo_sysadmin
    cust09 = session.scalar(select(User).where(User.email == "demo.customer09@handaan.demo"))
    if cust09 is not None:
        kyc09 = session.scalar(
            select(AccountVerification).where(AccountVerification.user_id == cust09.id)
        )
        if kyc09 is not None:
            vr_id = _cred_id("ver_review:cust09")
            if session.get(VerificationReview, vr_id) is None:
                session.add(
                    VerificationReview(
                        id=vr_id,
                        verification_id=kyc09.id,
                        reviewer_admin_id=demo_sysadmin.id,
                        decision=ReviewDecision.REJECTED,
                        reason="[Demo] Uploaded ID photo is blurry; please resubmit.",
                        reviewed_at=now - timedelta(days=5),
                        is_seed_data=True,
                    )
                )
                stats.created += 1

    # 4b. Draft Inquiries for Verified Customers (customer01, customer02)
    demo_services = list(
        session.scalars(
            select(Service)
            .where(Service.status == ServiceStatus.ACTIVE, Service.is_seed_data.is_(True))
            .order_by(Service.name)
        ).all()
    )
    for d_idx in (1, 2):
        cust = session.scalar(
            select(User).where(User.email == f"demo.customer{d_idx:02d}@handaan.demo")
        )
        evt = session.scalar(select(Event).where(Event.owner_id == cust.id).limit(1))
        if cust is None or evt is None or not demo_services:
            continue
        svc = demo_services[(d_idx - 1) % len(demo_services)]
        inq_id = _cred_id(f"draft_inq:{d_idx}")
        if session.get(ServiceInquiry, inq_id) is None:
            session.add(
                ServiceInquiry(
                    id=inq_id,
                    customer_id=cust.id,
                    event_id=evt.id,
                    event_type=evt.event_type,
                    requested_categories=["Catering"],
                    event_date=evt.event_date,
                    event_location_summary="Davao City",
                    budget_amount=evt.budget_max,
                    description=f"[Demo] Draft inquiry for {svc.name} (saved before submission).",
                    status=InquiryStatus.DRAFT,
                    is_seed_data=True,
                )
            )
            session.flush()
            session.add(
                InquiryService(
                    id=_cred_id(f"draft_inq_svc:{d_idx}"),
                    inquiry_id=inq_id,
                    service_id=svc.id,
                    service_category_name="Catering",
                    notes="[Demo] Draft service selection",
                    is_seed_data=True,
                )
            )
            stats.created += 1

    # 4c. Failed Payment Scenario (customer03 + vendor08)
    cust03 = session.scalar(select(User).where(User.email == "demo.customer03@handaan.demo"))
    vendor08_user = session.scalar(select(User).where(User.email == "demo.vendor08@handaan.demo"))
    vendor08 = (
        session.scalar(select(VendorProfile).where(VendorProfile.user_id == vendor08_user.id))
        if vendor08_user
        else None
    )
    if cust03 is not None and vendor08 is not None:
        svc8 = session.scalar(
            select(Service).where(
                Service.vendor_id == vendor08.id,
                Service.status == ServiceStatus.ACTIVE,
            ).limit(1)
        )
        evt3 = session.scalar(select(Event).where(Event.owner_id == cust03.id).limit(1))
        bk_fail_id = _cred_id("booking:failed_payment")
        if svc8 is not None and evt3 is not None and session.get(Booking, bk_fail_id) is None:
            amt = svc8.starting_price
            bk_fail = Booking(
                id=bk_fail_id,
                booking_reference="BK-DEMO-FAIL01",
                booking_type=BookingType.DIRECT,
                customer_id=cust03.id,
                vendor_id=vendor08.id,
                service_id=svc8.id,
                event_id=evt3.id,
                booked_at=now - timedelta(days=3),
                service_date=date(2027, 6, 15),
                agreed_amount=amt,
                currency="PHP",
                payment_status=PaymentStatus.FAILED,
                booking_status=BookingStatus.AWAITING_PAYMENT,
                is_seed_data=True,
            )
            session.add(bk_fail)
            session.flush()
            session.add(
                BookingParticipant(
                    id=_cred_id("bk_fail_part"),
                    booking_id=bk_fail.id,
                    user_id=cust03.id,
                    participant_role=BookingParticipantRole.CUSTOMER,
                    full_name=f"{cust03.first_name} {cust03.last_name}",
                    is_seed_data=True,
                )
            )
            session.add(
                BookingRequirement(
                    id=_cred_id("bk_fail_req"),
                    booking_id=bk_fail.id,
                    requirement_text="[Demo] Standard Davao City setup.",
                    is_fulfilled=False,
                    is_seed_data=True,
                )
            )
            session.add(
                BookingStatusHistory(
                    id=_cred_id("bk_fail_hist"),
                    booking_id=bk_fail.id,
                    previous_status=None,
                    new_status=BookingStatus.AWAITING_PAYMENT.value,
                    changed_by_user_id=cust03.id,
                    reason="[Demo] Payment attempt failed; awaiting retry.",
                    changed_at=now - timedelta(days=3),
                    is_seed_data=True,
                )
            )
            fee_amt = (amt * Decimal("0.10")).quantize(Decimal("0.01"))
            tx_fail = Transaction(
                id=_cred_id("tx:failed_payment"),
                transaction_reference="TX-DEMO-FAIL01",
                booking_id=bk_fail.id,
                customer_id=cust03.id,
                vendor_id=vendor08.id,
                transaction_type=TransactionType.BOOKING_PAYMENT,
                gross_amount=amt,
                platform_fee_amount=fee_amt,
                vendor_payable_amount=amt - fee_amt,
                currency="PHP",
                payment_status=PaymentStatus.FAILED,
                is_seed_data=True,
            )
            session.add(tx_fail)
            session.flush()
            session.add(
                Payment(
                    id=_cred_id("pay:failed_payment"),
                    transaction_id=tx_fail.id,
                    booking_id=bk_fail.id,
                    payment_reference="PAY-DEMO-FAIL01",
                    payment_method=PaymentMethodType.XENDIT_EWALLET,
                    gateway_name="xendit",
                    gateway_transaction_reference="demo_inv_fail01",
                    amount=amt,
                    currency="PHP",
                    status=PaymentStatus.FAILED,
                    is_seed_data=True,
                )
            )
            session.add(
                PlatformFee(
                    id=_cred_id("fee:failed_payment"),
                    transaction_id=tx_fail.id,
                    fee_rate_percent=Decimal("10.00"),
                    fee_amount=fee_amt,
                    currency="PHP",
                    notes="[Demo] 10% platform fee snapshot (unsettled)",
                    is_seed_data=True,
                )
            )
            stats.created += 4

    # 4d. System Administrator Audit Trails & Administrative Reviews
    for a_idx in range(1, 6):
        aid = _cred_id(f"sysadmin_audit:{a_idx}")
        if session.get(AuditTrail, aid) is None:
            session.add(
                AuditTrail(
                    id=aid,
                    user_id=str(sysadmin_user.id),
                    user_name=sysadmin_email,
                    actor_role="system_admin",
                    date_time=now - timedelta(hours=a_idx),
                    action_type=(
                        AuditActionType.ACCOUNT_VERIFICATION
                        if a_idx <= 2
                        else (
                            AuditActionType.VENDOR_MANAGEMENT
                            if a_idx <= 4
                            else AuditActionType.SERVICE_MANAGEMENT
                        )
                    ),
                    severity=AuditSeverity.INFO,
                    status=AuditStatus.SUCCESS,
                    description=f"[Demo] System Admin review action #{a_idx:02d}.",
                    target_entity="demo_admin_action",
                    target_id=f"SYS-DEMO-{a_idx:02d}",
                    event_metadata={"demo": True, "admin_username": "demo_sysadmin_01"},
                    is_seed_data=True,
                )
            )
            stats.created += 1

    session.flush()
    return stats


def write_local_credential_manifest(session: Session) -> Path:
    """Write a local-only (gitignored) manifest of all demo accounts and credentials."""
    lines = [
        "# Handaan Local-Only Demo Credentials Manifest",
        "",
        "> **WARNING:** Development-only demonstration credentials. Never commit or use in production.",
        "",
        "| Role | Full Name | Username | Email | Password | Account Status | Verification / Vendor Status | Firebase UID |",
        "|---|---|---|---|---|---|---|---|",
    ]
    rows: list[tuple[str, str, str, str]] = [
        ("system_admin", "demo.sysadmin01@handaan.demo", DEMO_ROLE_PASSWORDS["system_admin"], "approved (system_admin)"),
    ]
    for i in range(1, 7):
        rows.append(("verified_customer", f"demo.customer{i:02d}@handaan.demo", DEMO_ROLE_PASSWORDS["customer"], "approved"))
    for i in range(7, 10):
        rows.append(("non_verified_customer", f"demo.customer{i:02d}@handaan.demo", DEMO_ROLE_PASSWORDS["customer"], "unverified/pending/rejected"))
    for i in range(1, 9):
        rows.append(("approved_vendor", f"demo.vendor{i:02d}@handaan.demo", DEMO_ROLE_PASSWORDS["vendor"], "approved"))

    for role_label, email, pwd, extra in rows:
        u = session.scalar(select(User).where(User.email == email))
        if u is None:
            continue
        lines.append(
            f"| `{role_label}` | {u.first_name} {u.last_name} | `{u.username}` | `{u.email}` | `{pwd}` | `{u.account_status.value}` | `{extra}` | `{u.firebase_uid or 'N/A'}` |"
        )

    MANIFEST_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return MANIFEST_PATH


def main() -> None:
    ensure_safe_seed_environment()
    with session_scope() as session:
        stats = seed_demo_credentials(session)
        manifest = write_local_credential_manifest(session)
        stats.print_summary()
        print(f"[seed_demo_credentials] local manifest written: {manifest.name}")


if __name__ == "__main__":
    main()
