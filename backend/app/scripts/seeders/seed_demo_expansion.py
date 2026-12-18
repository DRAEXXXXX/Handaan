from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import session_scope
from app.models.administration import AccountRestriction, SystemConfiguration
from app.models.base import (
    AccountStatus,
    AuditActionType,
    AuditSeverity,
    AuditStatus,
    BookingParticipantRole,
    BookingStatus,
    BookingType,
    ComplaintStatus,
    ContactKind,
    DocumentType,
    EventStatus,
    EventType,
    InquiryStatus,
    NotificationType,
    PaymentMethodType,
    PaymentStatus,
    PayoutStatus,
    PricingMethod,
    QuotationStatus,
    RefundStatus,
    RestrictionType,
    ReviewDecision,
    ServiceStatus,
    TicketPriority,
    TicketStatus,
    TransactionType,
    VendorApplicationStatus,
    VerificationStatus,
)
from app.models.bookings import (
    Booking,
    BookingParticipant,
    BookingRequirement,
    BookingStatusHistory,
)
from app.models.communications import (
    Complaint,
    Conversation,
    Message,
    Notification,
    Review,
    SupportTicket,
)
from app.models.events import Event, EventLocation, EventRequirement
from app.models.identity import Administrator, AuditTrail, CustomerProfile, User
from app.models.inquiries import (
    InquiryService,
    Quotation,
    QuotationItem,
    ServiceInquiry,
)
from app.models.marketplace import (
    DiscoveryQueryLog,
    Service,
    ServiceAvailability,
    ServiceCategory,
    ServiceImage,
    ServiceLocation,
    ServiceModerationReview,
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
    IdentityDocument,
    VerificationReview,
)
from app.scripts.seeders.seed_all import seed_all
from app.scripts.seeders.seeder_utils import (
    SeederStats,
    ensure_safe_seed_environment,
    stable_seed_uuid,
)
from app.services.rating_aggregation_service import RatingAggregationService

DEMO_NAMESPACE = uuid.UUID("7f3b9c12-8e4a-4d19-9b5f-2c6a1d8e4f01")


def _demo_id(key: str) -> uuid.UUID:
    return uuid.uuid5(DEMO_NAMESPACE, key)


def _get_or_create_by_id(
    session: Session,
    model: type[Any],
    obj_id: uuid.UUID,
    builder: Any,
    stats: SeederStats,
) -> Any:
    existing = session.get(model, obj_id)
    if existing is not None:
        stats.skipped += 1
        return existing
    instance = builder(obj_id)
    session.add(instance)
    session.flush()
    stats.created += 1
    return instance


def seed_demo_expansion(session: Session) -> SeederStats:
    """Idempotently expand the existing database with realistic Davao City demo data."""
    stats = SeederStats("seed_demo_expansion")
    now = datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc)

    # Preserve existing core dev accounts; only bootstrap via seed_all on a fresh DB.
    super_admin = session.scalar(
        select(Administrator).join(User).where(User.email == "superadmin@handaan.local")
    )
    system_admin = session.scalar(
        select(Administrator).join(User).where(User.email == "admin@handaan.local")
    )
    if super_admin is None or system_admin is None:
        seed_all(session)
        super_admin = session.scalar(
            select(Administrator).join(User).where(User.email == "superadmin@handaan.local")
        )
        system_admin = session.scalar(
            select(Administrator).join(User).where(User.email == "admin@handaan.local")
        )
    if super_admin is None or system_admin is None:
        super_admin = session.scalar(select(Administrator))
        system_admin = super_admin
    assert super_admin is not None and system_admin is not None

    # Ensure dynamic SystemConfiguration exists without colliding on config_key
    if (
        session.scalar(
            select(SystemConfiguration).where(
                SystemConfiguration.config_key == "platform_fee_percent"
            )
        )
        is None
    ):
        session.add(
            SystemConfiguration(
                id=_demo_id("sysconfig:platform_fee_percent"),
                config_key="platform_fee_percent",
                config_value="10.00",
                description="Provisional 10% platform commission rate.",
                is_seed_data=True,
            )
        )
        session.flush()
        stats.created += 1
    else:
        stats.skipped += 1

    # ------------------------------------------------------------------
    # A. Demo Customers (10) & Account Verifications / Restrictions
    # ------------------------------------------------------------------
    customer_specs = [
        ("Maria", "Santos", VerificationStatus.APPROVED, AccountStatus.ACTIVE),
        ("Jose", "Reyes", VerificationStatus.APPROVED, AccountStatus.ACTIVE),
        ("Elena", "Mendoza", VerificationStatus.APPROVED, AccountStatus.ACTIVE),
        ("Carlo", "Bautista", VerificationStatus.APPROVED, AccountStatus.ACTIVE),
        ("Camille", "Villanueva", VerificationStatus.APPROVED, AccountStatus.ACTIVE),
        ("Rafael", "Aquino", VerificationStatus.APPROVED, AccountStatus.ACTIVE),
        ("bianca", "Navarro", VerificationStatus.SUBMITTED, AccountStatus.ACTIVE),
        ("Marco", "Lim", VerificationStatus.UNDER_REVIEW, AccountStatus.ACTIVE),
        ("Tessa", "Garcia", VerificationStatus.REJECTED, AccountStatus.ACTIVE),
        ("Paolo", "Dizon", VerificationStatus.UNVERIFIED, AccountStatus.ACTIVE),
    ]
    demo_customers: list[User] = []
    for idx, (fname, lname, v_status, acc_status) in enumerate(customer_specs, start=1):
        email = f"demo.customer{idx:02d}@handaan.demo"
        existing_user = session.scalar(select(User).where(User.email == email))
        if existing_user is not None:
            demo_customers.append(existing_user)
            stats.skipped += 1
            continue

        uid = _demo_id(f"user:cust:{idx}")
        user = User(
            id=uid,
            firebase_uid=None,  # SQL-only demo record; no fake Firebase Auth user
            email=email,
            username=f"demo_cust_{idx:02d}",
            first_name=fname.capitalize(),
            last_name=lname,
            account_status=acc_status,
            email_verified=True,
            phone_verified=(v_status == VerificationStatus.APPROVED),
            is_seed_data=True,
        )
        session.add(user)
        session.flush()
        stats.created += 1

        session.add(
            CustomerProfile(
                id=_demo_id(f"cust_profile:{idx}"),
                user_id=user.id,
                display_name=f"{fname.capitalize()} {lname}",
                preferred_language="en",
                verification_status=v_status,
                marketing_opt_in=(idx % 2 == 0),
                notes="[Demo] Davao City customer profile.",
                is_seed_data=True,
            )
        )
        if v_status != VerificationStatus.UNVERIFIED:
            ver_id = _demo_id(f"acct_ver:{idx}")
            session.add(
                AccountVerification(
                    id=ver_id,
                    user_id=user.id,
                    verification_status=v_status,
                    submitted_at=now - timedelta(days=30 - idx),
                    reviewed_at=(
                        now - timedelta(days=28 - idx)
                        if v_status in {VerificationStatus.APPROVED, VerificationStatus.REJECTED}
                        else None
                    ),
                    reviewer_admin_id=(
                        system_admin.id
                        if v_status in {VerificationStatus.APPROVED, VerificationStatus.REJECTED}
                        else None
                    ),
                    rejection_reason=(
                        "[Demo] Uploaded ID photo was blurred; please resubmit."
                        if v_status == VerificationStatus.REJECTED
                        else None
                    ),
                    is_seed_data=True,
                )
            )
            session.add(
                IdentityDocument(
                    id=_demo_id(f"id_doc:{idx}"),
                    verification_id=ver_id,
                    document_type=DocumentType.GOVERNMENT_ID,
                    document_number_masked=f"DEMO-ID-***{idx:03d}",
                    storage_reference=f"demo://kyc/customer_{idx:02d}_id.png",
                    file_name=f"demo_id_{idx:02d}.png",
                    mime_type="image/png",
                    file_size_bytes=124000,
                    is_seed_data=True,
                )
            )
            if v_status in {VerificationStatus.APPROVED, VerificationStatus.REJECTED}:
                session.add(
                    VerificationReview(
                        id=_demo_id(f"ver_review:{idx}"),
                        verification_id=ver_id,
                        reviewer_admin_id=system_admin.id,
                        decision=(
                            ReviewDecision.APPROVED
                            if v_status == VerificationStatus.APPROVED
                            else ReviewDecision.REJECTED
                        ),
                        reason="[Demo] Initial verification review.",
                        reviewed_at=now - timedelta(days=28 - idx),
                        is_seed_data=True,
                    )
                )
        demo_customers.append(user)

    # 2 Account Restrictions (on customer 9 & 10)
    for r_idx, (c_idx, r_type, reason) in enumerate(
        [
            (8, RestrictionType.WARNING, "[Demo] Repeated late cancellation warning."),
            (9, RestrictionType.BOOKING_HOLD, "[Demo] Temporary booking hold pending verification."),
        ],
        start=1,
    ):
        _get_or_create_by_id(
            session,
            AccountRestriction,
            _demo_id(f"restriction:{r_idx}"),
            lambda oid, ci=c_idx, rt=r_type, rs=reason: AccountRestriction(
                id=oid,
                user_id=demo_customers[ci].id,
                issued_by_admin_id=system_admin.id,
                restriction_type=rt,
                reason=rs,
                starts_at=now - timedelta(days=5),
                ends_at=now + timedelta(days=14),
                is_active=True,
                is_seed_data=True,
            ),
            stats,
        )

    # ------------------------------------------------------------------
    # B. Vendors (8 approved + 4 applicants), 8 Categories, 30 Services
    # ------------------------------------------------------------------
    vendor_specs = [
        ("Apo View Heritage Catering (Demo)", "Sole Proprietorship", "Poblacion District, Davao City", "Davao City & Samal", "Catering"),
        ("Samal Sunset Pavilion (Demo)", "Corporation", "Lanang, Davao City", "Davao City & Samal Island", "Venues"),
        ("Durian City Lens Studio (Demo)", "Sole Proprietorship", "Matina, Davao City", "Davao Region", "Photography"),
        ("Mindanao Pro Audio & Lights (Demo)", "Partnership", "Buhangin, Davao City", "Davao City", "Audio & Lighting"),
        ("Kadaya Flora & Event Styling (Demo)", "Sole Proprietorship", "Torres St, Davao City", "Davao City", "Styling"),
        ("Dabawenyo Live Band & Hosts (Demo)", "Sole Proprietorship", "Ecoland, Davao City", "Davao City", "Entertainment"),
        ("Mt. Apo Artisan Cakes (Demo)", "Sole Proprietorship", "Obrero, Davao City", "Davao City", "Cakes"),
        ("Royal Pearl Bridal & Attire (Demo)", "Sole Proprietorship", "San Pedro St, Davao City", "Davao City", "Attire"),
    ]
    demo_vendors: list[VendorProfile] = []
    for idx, (biz_name, entity_type, addr, coverage, _) in enumerate(vendor_specs, start=1):
        email = f"demo.vendor{idx:02d}@handaan.demo"
        existing_v = session.scalar(
            select(VendorProfile).join(User).where(User.email == email)
        )
        if existing_v is not None:
            demo_vendors.append(existing_v)
            stats.skipped += 1
            continue

        v_user = User(
            id=_demo_id(f"user:vendor:{idx}"),
            firebase_uid=None,
            email=email,
            username=f"demo_vendor_{idx:02d}",
            first_name="Demo",
            last_name=f"Vendor{idx:02d}",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
            phone_verified=True,
            is_seed_data=True,
        )
        session.add(v_user)
        session.flush()

        app_id = _demo_id(f"vendor_app:{idx}")
        session.add(
            VendorApplication(
                id=app_id,
                user_id=v_user.id,
                application_status=VendorApplicationStatus.APPROVED,
                service_categories=[vendor_specs[idx - 1][4]],
                service_specialties=["Weddings", "Corporate Events", "Birthdays"],
                service_descriptions=f"[Demo] Davao City {vendor_specs[idx - 1][4].lower()} provider.",
                tax_identification_masked=f"***-***-{idx:03d}-000",
                tax_acknowledged=True,
                terms_accepted=True,
                submitted_at=now - timedelta(days=60 - idx),
                reviewed_at=now - timedelta(days=58 - idx),
                reviewer_admin_id=system_admin.id,
                is_seed_data=True,
            )
        )
        session.flush()
        session.add(
            BusinessDetails(
                id=_demo_id(f"biz_detail:{idx}"),
                application_id=app_id,
                legal_business_name=biz_name,
                business_entity_type=entity_type,
                business_address=addr,
                operating_address=addr,
                service_coverage=coverage,
                years_in_operation=3 + idx,
                number_of_staff=6,
                is_seed_data=True,
            )
        )
        session.add(
            BusinessContact(
                id=_demo_id(f"biz_contact:{idx}"),
                application_id=app_id,
                contact_kind=ContactKind.PRIMARY,
                full_name=f"Manager {idx:02d} (Demo)",
                role_title="Operations Manager",
                main_phone=f"+63917555{1000 + idx}",
                backup_phone=f"+63918555{1000 + idx}",
                email=email,
                is_seed_data=True,
            )
        )
        session.add(
            BusinessPermit(
                id=_demo_id(f"biz_permit:{idx}"),
                application_id=app_id,
                permit_type="Mayor's Business Permit",
                permit_number_masked=f"DVO-BP-***{idx:03d}",
                storage_reference=f"demo://permits/vendor_{idx:02d}_permit.pdf",
                file_name=f"demo_permit_{idx:02d}.pdf",
                file_size_bytes=245000,
                is_seed_data=True,
            )
        )
        session.add(
            VendorReview(
                id=_demo_id(f"vendor_review:{idx}"),
                application_id=app_id,
                reviewer_admin_id=system_admin.id,
                decision=ReviewDecision.APPROVED,
                reason="[Demo] Business permit and profile verified.",
                reviewed_at=now - timedelta(days=58 - idx),
                is_seed_data=True,
            )
        )
        vp = VendorProfile(
            id=_demo_id(f"vendor_profile:{idx}"),
            user_id=v_user.id,
            approved_application_id=app_id,
            business_name=biz_name,
            business_entity_type=entity_type,
            operating_address=addr,
            service_coverage=coverage,
            is_active=True,
            is_seed_data=True,
        )
        session.add(vp)
        session.flush()
        session.add(
            VendorPayout(
                id=_demo_id(f"vendor_payout:{idx}"),
                application_id=app_id,
                vendor_profile_id=vp.id,
                payout_method="GCash" if idx % 2 == 1 else "Bank Transfer (BPI)",
                account_holder=f"Demo Owner {idx:02d}",
                secure_payout_reference=f"demo_payout_ref_{idx:02d}",
                masked_account_number=f"****{4300 + idx}",
                verification_status=VerificationStatus.APPROVED,
                is_seed_data=True,
            )
        )
        demo_vendors.append(vp)
        stats.created += 1

    # 4 Pending/Rejected Vendor Applicants
    applicant_statuses = [
        VendorApplicationStatus.SUBMITTED,
        VendorApplicationStatus.UNDER_REVIEW,
        VendorApplicationStatus.REJECTED,
        VendorApplicationStatus.REQUIRES_ADDITIONAL_INFORMATION,
    ]
    for a_idx, app_status in enumerate(applicant_statuses, start=1):
        email = f"demo.applicant{a_idx:02d}@handaan.demo"
        if session.scalar(select(User).where(User.email == email)) is not None:
            stats.skipped += 1
            continue
        au = User(
            id=_demo_id(f"user:applicant:{a_idx}"),
            firebase_uid=None,
            email=email,
            username=f"demo_app_{a_idx:02d}",
            first_name="Applicant",
            last_name=f"Demo{a_idx:02d}",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
            is_seed_data=True,
        )
        session.add(au)
        session.flush()
        va_id = _demo_id(f"vendor_app:pending:{a_idx}")
        session.add(
            VendorApplication(
                id=va_id,
                user_id=au.id,
                application_status=app_status,
                service_categories=["Catering"],
                service_specialties=["Birthdays", "Private Gatherings"],
                service_descriptions="[Demo] Pending Davao City applicant.",
                tax_identification_masked=f"***-***-90{a_idx}-000",
                tax_acknowledged=True,
                terms_accepted=True,
                submitted_at=now - timedelta(days=10 - a_idx),
                reviewed_at=(
                    now - timedelta(days=8 - a_idx)
                    if app_status in {VendorApplicationStatus.REJECTED, VendorApplicationStatus.REQUIRES_ADDITIONAL_INFORMATION}
                    else None
                ),
                reviewer_admin_id=(
                    system_admin.id
                    if app_status in {VendorApplicationStatus.REJECTED, VendorApplicationStatus.REQUIRES_ADDITIONAL_INFORMATION}
                    else None
                ),
                rejection_reason=(
                    "[Demo] Mayor's permit expired; please upload current year permit."
                    if app_status == VendorApplicationStatus.REJECTED
                    else None
                ),
                is_seed_data=True,
            )
        )
        session.flush()
        session.add(
            BusinessDetails(
                id=_demo_id(f"biz_detail:pending:{a_idx}"),
                application_id=va_id,
                legal_business_name=f"Davao Applicant Events {a_idx:02d} (Demo)",
                business_entity_type="Sole Proprietorship",
                business_address="Toril, Davao City",
                operating_address="Toril, Davao City",
                service_coverage="Davao City",
                years_in_operation=2,
                number_of_staff=4,
                is_seed_data=True,
            )
        )
        stats.created += 1

    # 8 Service Categories
    cat_specs = [
        ("Catering", "catering", "Full-service Filipino & international event catering"),
        ("Venue Rental", "venue-rental", "Indoor ballrooms, garden pavilions, and beach resorts"),
        ("Photography & Video", "photography-video", "Pre-nup, same-day-edit, and event coverage"),
        ("Sound & Lights", "sound-lights", "Concert-grade audio, LED walls, and ambient lighting"),
        ("Event Styling & Floristry", "event-styling", "Bespoke stage design, centerpieces, and floral arches"),
        ("Entertainment & Hosts", "entertainment-hosts", "Emcees, acoustic bands, and cultural performers"),
        ("Cakes & Desserts", "cakes-desserts", "Custom tiered wedding cakes and grazing tables"),
        ("Bridal & Attire", "bridal-attire", "Gowns, barongs, and entourage styling"),
    ]
    categories: list[ServiceCategory] = []
    for c_name, c_slug, c_desc in cat_specs:
        existing_cat = session.scalar(
            select(ServiceCategory).where(ServiceCategory.slug == c_slug)
        )
        if existing_cat is not None:
            categories.append(existing_cat)
            stats.skipped += 1
        else:
            cat = ServiceCategory(
                id=_demo_id(f"category:{c_slug}"),
                name=c_name,
                slug=c_slug,
                description=c_desc,
                is_seed_data=True,
            )
            session.add(cat)
            session.flush()
            categories.append(cat)
            stats.created += 1

    # 30 Service Listings across Davao City
    demo_services: list[Service] = []
    for s_idx in range(1, 31):
        v_obj = demo_vendors[(s_idx - 1) % len(demo_vendors)]
        cat_obj = categories[(s_idx - 1) % len(categories)]
        svc_id = _demo_id(f"service:{s_idx}")
        existing_svc = session.get(Service, svc_id)
        if existing_svc is not None:
            demo_services.append(existing_svc)
            stats.skipped += 1
            continue

        if s_idx <= 24:
            s_status = ServiceStatus.ACTIVE
        elif s_idx <= 27:
            s_status = ServiceStatus.PENDING_REVIEW
        elif s_idx <= 29:
            s_status = ServiceStatus.REQUIRES_REVISION
        else:
            s_status = ServiceStatus.REJECTED

        p_method = (
            PricingMethod.CUSTOM_QUOTATION
            if s_idx % 5 == 0
            else (PricingMethod.PER_PERSON if s_idx % 3 == 0 else PricingMethod.FIXED)
        )
        base_price = Decimal(str(12000 + (s_idx * 1500)))
        svc = Service(
            id=svc_id,
            vendor_id=v_obj.id,
            category_id=cat_obj.id,
            name=f"[Demo] {cat_obj.name} Package {s_idx:02d}",
            description=(
                f"Demonstration Davao City {cat_obj.name.lower()} service offered by "
                f"{v_obj.business_name}. Includes setup, coordination, and on-site team."
            ),
            specialty=f"Davao {cat_obj.name}",
            starting_price=base_price,
            pricing_method=p_method,
            status=s_status,
            service_coverage=v_obj.service_coverage,
            reviewed_by_admin_id=(
                system_admin.id if s_status != ServiceStatus.PENDING_REVIEW else None
            ),
            reviewed_at=(
                now - timedelta(days=20)
                if s_status != ServiceStatus.PENDING_REVIEW
                else None
            ),
            moderation_notes=(
                "[Demo] Approved for marketplace."
                if s_status == ServiceStatus.ACTIVE
                else "[Demo] Please clarify inclusions."
            ),
            is_seed_data=True,
        )
        session.add(svc)
        session.flush()
        session.add(
            ServicePricing(
                id=_demo_id(f"svc_pricing:{s_idx}"),
                service_id=svc.id,
                pricing_method=p_method,
                base_amount=base_price,
                currency="PHP",
                unit_label="head" if p_method == PricingMethod.PER_PERSON else "event",
                min_units=30 if p_method == PricingMethod.PER_PERSON else 1,
                max_units=250 if p_method == PricingMethod.PER_PERSON else 1,
                is_seed_data=True,
            )
        )
        session.add(
            ServicePackage(
                id=_demo_id(f"svc_pkg:{s_idx}"),
                service_id=svc.id,
                package_name=f"Standard Tier {s_idx:02d}",
                description=f"[Demo] Core {cat_obj.name} package for up to 100 guests.",
                included_items=["Setup & Teardown", "Dedicated Coordinator", "Davao City Transport"],
                exclusions=["Out-of-town barge fees"],
                price=base_price,
                optional_addons=[],
                is_active=True,
                is_seed_data=True,
            )
        )
        session.add(
            ServiceLocation(
                id=_demo_id(f"svc_loc:{s_idx}"),
                service_id=svc.id,
                city="Davao City",
                province="Davao del Sur",
                region="Davao Region (Region XI)",
                service_radius_km=35,
                is_nationwide=False,
                is_seed_data=True,
            )
        )
        session.add(
            ServiceImage(
                id=_demo_id(f"svc_img:{s_idx}"),
                service_id=svc.id,
                storage_reference=f"https://placehold.co/800x600?text=Handaan+Demo+{s_idx:02d}",
                caption=f"[Demo] {svc.name}",
                sort_order=1,
                is_primary=True,
                is_seed_data=True,
            )
        )
        session.add(
            ServiceAvailability(
                id=_demo_id(f"svc_avail:{s_idx}"),
                service_id=svc.id,
                available_date=date(2027, 1, 10) + timedelta(days=s_idx * 3),
                is_available=True,
                notes="[Demo] Open slot",
                is_seed_data=True,
            )
        )
        if s_status != ServiceStatus.PENDING_REVIEW:
            session.add(
                ServiceModerationReview(
                    id=_demo_id(f"svc_mod:{s_idx}"),
                    service_id=svc.id,
                    reviewer_admin_id=system_admin.id,
                    previous_status=ServiceStatus.PENDING_REVIEW,
                    new_status=s_status,
                    reason=svc.moderation_notes or "[Demo] Moderated",
                    reviewed_at=now - timedelta(days=20),
                    is_seed_data=True,
                )
            )
        demo_services.append(svc)
        stats.created += 1

    # ------------------------------------------------------------------
    # C. Events (15) & Discovery Query Logs (10)
    # ------------------------------------------------------------------
    event_types = [
        EventType.WEDDING,
        EventType.BIRTHDAY,
        EventType.DEBUT,
        EventType.REUNION,
        EventType.ANNIVERSARY,
        EventType.CORPORATE_EVENT,
        EventType.PRIVATE_GATHERING,
    ]
    davao_barangays = ["Poblacion", "Lanang", "Matina", "Buhangin", "Talomo", "Toril"]
    demo_events: list[Event] = []
    for e_idx in range(1, 16):
        cust = demo_customers[(e_idx - 1) % 6]
        evt_id = _demo_id(f"event:{e_idx}")
        existing_evt = session.get(Event, evt_id)
        if existing_evt is not None:
            demo_events.append(existing_evt)
            stats.skipped += 1
            continue
        evt = Event(
            id=evt_id,
            owner_id=cust.id,
            event_type=event_types[(e_idx - 1) % len(event_types)],
            event_name=f"[Demo] Davao {event_types[(e_idx - 1) % len(event_types)].value.title()} #{e_idx:02d}",
            event_date=date(2027, 2, 1) + timedelta(days=e_idx * 7),
            expected_attendees=60 + (e_idx * 10),
            budget_min=Decimal("30000.00"),
            budget_max=Decimal(str(80000 + e_idx * 5000)),
            description="[Demo] Sample Davao City event plan for academic demonstration.",
            status=EventStatus.CONFIRMED if e_idx <= 10 else EventStatus.PLANNING,
            is_seed_data=True,
        )
        session.add(evt)
        session.flush()
        session.add(
            EventLocation(
                id=_demo_id(f"evt_loc:{e_idx}"),
                event_id=evt.id,
                venue_name=f"Davao Venue {e_idx:02d} (Demo)",
                street_line=f"{100 + e_idx} J.P. Laurel Ave",
                barangay=davao_barangays[(e_idx - 1) % len(davao_barangays)],
                city="Davao City",
                province="Davao del Sur",
                is_seed_data=True,
            )
        )
        session.add(
            EventRequirement(
                id=_demo_id(f"evt_req:{e_idx}"),
                event_id=evt.id,
                title=f"{categories[(e_idx - 1) % len(categories)].name} Setup",
                details="[Demo] Full setup and Davao City on-site coordination.",
                is_mandatory=True,
                is_seed_data=True,
            )
        )
        demo_events.append(evt)
        stats.created += 1

    for d_idx in range(1, 11):
        _get_or_create_by_id(
            session,
            DiscoveryQueryLog,
            _demo_id(f"disc_log:{d_idx}"),
            lambda oid, di=d_idx: DiscoveryQueryLog(
                id=oid,
                query_hash=f"demoqueryhash{di:051d}",
                query_length=42 + di,
                extraction_mode="slm" if di % 2 == 0 else "deterministic",
                provider_name="ollama" if di % 2 == 0 else "deterministic",
                extracted_event_type=event_types[(di - 1) % len(event_types)].value,
                extracted_categories=[categories[(di - 1) % len(categories)].name],
                matched_service_count=4,
                latency_ms=120 + di * 25,
                fallback_used=di % 2 != 0,
                is_refinement=di > 7,
                actor_role="customer",
                user_id=demo_customers[(di - 1) % 6].id,
                is_seed_data=True,
            ),
            stats,
        )

    # ------------------------------------------------------------------
    # D. Inquiries (15) & Quotations (15)
    # ------------------------------------------------------------------
    demo_quotations: list[Quotation] = []
    demo_inquiries: list[ServiceInquiry] = []
    for q_idx in range(1, 16):
        cust = demo_customers[(q_idx - 1) % 6]
        evt = demo_events[(q_idx - 1) % len(demo_events)]
        svc = demo_services[(q_idx - 1) % 24]
        inq_id = _demo_id(f"inquiry:{q_idx}")
        quot_id = _demo_id(f"quotation:{q_idx}")
        existing_q = session.get(Quotation, quot_id)
        if existing_q is not None:
            demo_inquiries.append(session.get(ServiceInquiry, inq_id))
            demo_quotations.append(existing_q)
            stats.skipped += 1
            continue

        inq_status = (
            InquiryStatus.ACCEPTED
            if q_idx <= 10
            else (InquiryStatus.QUOTED if q_idx <= 13 else InquiryStatus.SUBMITTED)
        )
        inq = ServiceInquiry(
            id=inq_id,
            customer_id=cust.id,
            event_id=evt.id,
            event_type=evt.event_type,
            requested_categories=[categories[(q_idx - 1) % len(categories)].name],
            event_date=evt.event_date,
            event_location_summary="Davao City",
            budget_amount=evt.budget_max,
            description=f"[Demo] Inquiry for {svc.name}: Requesting custom menu and Davao City delivery.",
            status=inq_status,
            is_seed_data=True,
        )
        session.add(inq)
        session.flush()
        session.add(
            InquiryService(
                id=_demo_id(f"inq_svc:{q_idx}"),
                inquiry_id=inq.id,
                service_id=svc.id,
                service_category_name=categories[(q_idx - 1) % len(categories)].name,
                notes="[Demo] Standard package inquiry",
                is_seed_data=True,
            )
        )

        q_status = (
            QuotationStatus.ACCEPTED
            if q_idx <= 10
            else (QuotationStatus.SENT if q_idx <= 13 else QuotationStatus.DECLINED)
        )
        q_amount = svc.starting_price
        quot = Quotation(
            id=quot_id,
            quotation_reference=f"QUO-DEMO-{q_idx:03d}",
            inquiry_id=inq.id,
            vendor_id=svc.vendor_id,
            subtotal_amount=q_amount,
            additional_charges=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            total_amount=q_amount,
            currency="PHP",
            valid_until=date(2027, 4, 30),
            terms_and_conditions="[Demo] Includes Davao City setup and coordination.",
            status=q_status,
            is_seed_data=True,
        )
        session.add(quot)
        session.flush()
        session.add(
            QuotationItem(
                id=_demo_id(f"quot_item:{q_idx}"),
                quotation_id=quot.id,
                service_id=svc.id,
                item_name=svc.name,
                description="[Demo] Primary service package",
                quantity=1,
                unit_price=q_amount,
                line_total=q_amount,
                is_seed_data=True,
            )
        )
        demo_inquiries.append(inq)
        demo_quotations.append(quot)
        stats.created += 1

    # ------------------------------------------------------------------
    # E. Bookings (22) + F. Payments, Fees, Payouts, Refunds
    # ------------------------------------------------------------------
    demo_bookings: list[Booking] = []
    completed_bookings: list[Booking] = []
    for b_idx in range(1, 23):
        bk_id = _demo_id(f"booking:{b_idx}")
        existing_bk = session.get(Booking, bk_id)
        if existing_bk is not None:
            demo_bookings.append(existing_bk)
            if existing_bk.booking_status == BookingStatus.COMPLETED:
                completed_bookings.append(existing_bk)
            stats.skipped += 1
            continue

        cust = demo_customers[(b_idx - 1) % 6]
        evt = demo_events[(b_idx - 1) % len(demo_events)]
        is_quot = b_idx <= 10
        quot = demo_quotations[b_idx - 1] if is_quot else None
        svc = demo_services[(b_idx - 1) % 24]
        if is_quot and quot is not None:
            # Match service of that inquiry
            inq_svc = session.scalar(
                select(InquiryService).where(InquiryService.inquiry_id == quot.inquiry_id)
            )
            if inq_svc is not None:
                svc = session.get(Service, inq_svc.service_id) or svc

        if b_idx <= 12:
            b_status = BookingStatus.COMPLETED
            p_status = PaymentStatus.PAID
        elif b_idx <= 15:
            b_status = BookingStatus.CONFIRMED
            p_status = PaymentStatus.PAID
        elif b_idx <= 17:
            b_status = BookingStatus.CANCELLED
            p_status = PaymentStatus.REFUNDED
        elif b_idx <= 20:
            b_status = BookingStatus.AWAITING_PAYMENT
            p_status = PaymentStatus.PENDING
        else:
            b_status = BookingStatus.PENDING_CONFIRMATION
            p_status = PaymentStatus.PENDING

        bk_time = now - timedelta(days=35 - b_idx)
        amount = quot.total_amount if quot is not None else svc.starting_price
        bk = Booking(
            id=bk_id,
            booking_reference=f"BK-DEMO-{b_idx:03d}",
            booking_type=BookingType.QUOTATION if is_quot else BookingType.DIRECT,
            customer_id=cust.id,
            vendor_id=svc.vendor_id,
            service_id=svc.id,
            event_id=evt.id,
            accepted_quotation_id=quot.id if quot is not None else None,
            booked_at=bk_time,
            service_date=date(2027, 1, 15) + timedelta(days=b_idx * 5),
            agreed_amount=amount,
            currency="PHP",
            payment_status=p_status,
            booking_status=b_status,
            cancellation_reason=(
                "[Demo] Customer cancelled event schedule."
                if b_status == BookingStatus.CANCELLED
                else None
            ),
            created_at=bk_time,
            updated_at=bk_time,
            is_seed_data=True,
        )
        session.add(bk)
        session.flush()
        session.add(
            BookingParticipant(
                id=_demo_id(f"bk_part:{b_idx}"),
                booking_id=bk.id,
                user_id=cust.id,
                participant_role=BookingParticipantRole.CUSTOMER,
                full_name=f"{cust.first_name} {cust.last_name}",
                is_seed_data=True,
            )
        )
        session.add(
            BookingRequirement(
                id=_demo_id(f"bk_req:{b_idx}"),
                booking_id=bk.id,
                requirement_text="[Demo] Standard Davao City setup.",
                is_fulfilled=True,
                is_seed_data=True,
            )
        )
        session.add(
            BookingStatusHistory(
                id=_demo_id(f"bk_hist:{b_idx}"),
                booking_id=bk.id,
                previous_status=None,
                new_status=b_status,
                changed_by_user_id=cust.id,
                reason="[Demo] Initial seeded booking state.",
                changed_at=bk_time,
                is_seed_data=True,
            )
        )
        demo_bookings.append(bk)
        if b_status == BookingStatus.COMPLETED:
            completed_bookings.append(bk)
        stats.created += 1

        # Create Transaction/Payment/Fee/Payout/Refund for first 20 bookings
        if b_idx <= 20:
            fee_amt = (amount * Decimal("0.10")).quantize(Decimal("0.01"))
            net_amt = (amount - fee_amt).quantize(Decimal("0.01"))
            tx = Transaction(
                id=_demo_id(f"tx:{b_idx}"),
                booking_id=bk.id,
                customer_id=cust.id,
                vendor_id=svc.vendor_id,
                transaction_reference=f"TX-DEMO-{b_idx:03d}",
                transaction_type=TransactionType.BOOKING_PAYMENT,
                gross_amount=amount,
                platform_fee_amount=fee_amt,
                vendor_payable_amount=net_amt,
                currency="PHP",
                payment_status=p_status,
                financial_snapshot={
                    "fee_rate_percent": "10.00",
                    "gateway_fee_amount": "150.00" if p_status == PaymentStatus.PAID else "0.00",
                },
                created_at=bk_time,
                updated_at=bk_time,
                is_seed_data=True,
            )
            session.add(tx)
            session.flush()
            session.add(
                PlatformFee(
                    id=_demo_id(f"pfee:{b_idx}"),
                    transaction_id=tx.id,
                    fee_rate_percent=Decimal("10.00"),
                    fee_amount=fee_amt,
                    currency="PHP",
                    created_at=bk_time,
                    updated_at=bk_time,
                    is_seed_data=True,
                )
            )
            pay = Payment(
                id=_demo_id(f"pay:{b_idx}"),
                transaction_id=tx.id,
                booking_id=bk.id,
                payment_reference=f"PAY-DEMO-{b_idx:03d}",
                payment_method=PaymentMethodType.XENDIT_QRPH,
                gateway_name="Xendit",
                gateway_transaction_reference=f"demo_inv_{b_idx:03d}",
                amount=amount,
                currency="PHP",
                status=p_status,
                paid_at=bk_time if p_status in {PaymentStatus.PAID, PaymentStatus.REFUNDED} else None,
                created_at=bk_time,
                updated_at=bk_time,
                is_seed_data=True,
            )
            session.add(pay)
            session.flush()

            if p_status == PaymentStatus.PAID:
                po_paid = b_idx <= 8
                session.add(
                    Payout(
                        id=_demo_id(f"payout:{b_idx}"),
                        vendor_id=svc.vendor_id,
                        transaction_id=tx.id,
                        payout_reference=f"PO-DEMO-{b_idx:03d}",
                        gateway_payout_reference=(
                            f"DEMO-GCASH-{b_idx:03d}" if po_paid else None
                        ),
                        amount=net_amt,
                        currency="PHP",
                        status=PayoutStatus.PAID if po_paid else PayoutStatus.PENDING,
                        admin_notes=(
                            "[Demo] Manually recorded external disbursement."
                            if po_paid
                            else None
                        ),
                        disbursed_by_admin_id=(super_admin.id if po_paid else None),
                        disbursed_at=(bk_time + timedelta(days=2) if po_paid else None),
                        created_at=bk_time,
                        updated_at=bk_time,
                        is_seed_data=True,
                    )
                )
            elif p_status == PaymentStatus.REFUNDED:
                session.add(
                    Payout(
                        id=_demo_id(f"payout:{b_idx}"),
                        vendor_id=svc.vendor_id,
                        transaction_id=tx.id,
                        payout_reference=f"PO-DEMO-{b_idx:03d}",
                        amount=net_amt,
                        currency="PHP",
                        status=PayoutStatus.CANCELLED,
                        created_at=bk_time,
                        updated_at=bk_time,
                        is_seed_data=True,
                    )
                )
                session.add(
                    Refund(
                        id=_demo_id(f"refund:{b_idx}"),
                        payment_id=pay.id,
                        transaction_id=tx.id,
                        refund_reference=f"REF-DEMO-{b_idx:03d}",
                        amount=amount,
                        reason="[Demo] Event cancelled by customer.",
                        status=RefundStatus.COMPLETED,
                        gateway_refund_reference=f"demo_rfd_{b_idx:03d}",
                        decision_reason="[Demo] Approved full refund.",
                        reviewed_by_admin_id=super_admin.id,
                        processed_at=bk_time + timedelta(days=1),
                        created_at=bk_time,
                        updated_at=bk_time,
                        is_seed_data=True,
                    )
                )
            if b_idx <= 4:
                session.add(
                    PaymentWebhook(
                        id=_demo_id(f"webhook:{b_idx}"),
                        related_payment_id=pay.id,
                        gateway_name="xendit",
                        gateway_event_id=f"demo_wh_{b_idx:03d}",
                        event_type="invoice.paid",
                        payload_snapshot={"id": f"demo_inv_{b_idx:03d}", "status": "PAID"},
                        processed=True,
                        processed_at=bk_time,
                        is_seed_data=True,
                    )
                )

    # 1 Pending Refund Request on booking 15 (paid, confirmed)
    if len(demo_bookings) >= 15:
        b15 = demo_bookings[14]
        pay15 = session.get(Payment, _demo_id("pay:15"))
        tx15 = session.get(Transaction, _demo_id("tx:15"))
        if pay15 is not None and tx15 is not None:
            _get_or_create_by_id(
                session,
                Refund,
                _demo_id("refund:pending:15"),
                lambda oid: Refund(
                    id=oid,
                    payment_id=pay15.id,
                    transaction_id=tx15.id,
                    refund_reference="REF-DEMO-PEND-015",
                    amount=pay15.amount,
                    reason="[Demo] Requesting cancellation due to venue conflict.",
                    status=RefundStatus.REQUESTED,
                    is_seed_data=True,
                ),
                stats,
            )

    # ------------------------------------------------------------------
    # G. Reviews (12 on completed bookings) & Rating Aggregation
    # ------------------------------------------------------------------
    rating_svc = RatingAggregationService(session)
    affected_vendors: set[uuid.UUID] = set()
    for r_idx, cbk in enumerate(completed_bookings[:12], start=1):
        rev_id = _demo_id(f"review:{r_idx}")
        if session.get(Review, rev_id) is not None:
            stats.skipped += 1
            continue
        rating_val = 5 if r_idx % 3 != 0 else 4
        session.add(
            Review(
                id=rev_id,
                booking_id=cbk.id,
                customer_id=cbk.customer_id,
                vendor_id=cbk.vendor_id,
                rating_score=rating_val,
                title=f"[Demo] Review for {cbk.booking_reference}",
                comment=f"[Demo] Great Davao City event execution for {cbk.booking_reference}!",
                is_published=True,
                vendor_response=(
                    "[Demo] Thank you for trusting our team!" if r_idx <= 8 else None
                ),
                vendor_responded_at=(now - timedelta(days=2) if r_idx <= 8 else None),
                is_seed_data=True,
            )
        )
        affected_vendors.add(cbk.vendor_id)
        stats.created += 1
    session.flush()
    for vid in affected_vendors:
        rating_svc.recalculate_vendor_rating(vid)

    # ------------------------------------------------------------------
    # H. Support Tickets (10) & Complaints (5)
    # ------------------------------------------------------------------
    ticket_statuses = [
        TicketStatus.OPEN,
        TicketStatus.IN_PROGRESS,
        TicketStatus.AWAITING_USER,
        TicketStatus.RESOLVED,
        TicketStatus.CLOSED,
    ]
    ticket_priorities = [
        TicketPriority.LOW,
        TicketPriority.MEDIUM,
        TicketPriority.HIGH,
        TicketPriority.URGENT,
    ]
    for t_idx in range(1, 11):
        ts = ticket_statuses[(t_idx - 1) % len(ticket_statuses)]
        tp = ticket_priorities[(t_idx - 1) % len(ticket_priorities)]
        _get_or_create_by_id(
            session,
            SupportTicket,
            _demo_id(f"ticket:{t_idx}"),
            lambda oid, ti=t_idx, s=ts, p=tp: SupportTicket(
                id=oid,
                ticket_reference=f"TKT-DEMO-{ti:03d}",
                user_id=demo_customers[(ti - 1) % 6].id,
                assigned_admin_id=system_admin.id if ti > 2 else None,
                subject=f"[Demo] Support inquiry #{ti:02d}",
                description="[Demo] Customer assistance request for Davao event booking.",
                priority=p,
                status=s,
                resolution_notes=(
                    "[Demo] Resolved by System Admin."
                    if s in {TicketStatus.RESOLVED, TicketStatus.CLOSED}
                    else None
                ),
                resolved_at=(
                    now - timedelta(days=1)
                    if s in {TicketStatus.RESOLVED, TicketStatus.CLOSED}
                    else None
                ),
                is_seed_data=True,
            ),
            stats,
        )

    comp_statuses = [
        ComplaintStatus.SUBMITTED,
        ComplaintStatus.UNDER_INVESTIGATION,
        ComplaintStatus.RESOLVED,
        ComplaintStatus.DISMISSED,
        ComplaintStatus.RESOLVED,
    ]
    for c_idx in range(1, 6):
        cs = comp_statuses[c_idx - 1]
        bk = demo_bookings[c_idx - 1]
        _get_or_create_by_id(
            session,
            Complaint,
            _demo_id(f"complaint:{c_idx}"),
            lambda oid, ci=c_idx, s=cs, b=bk: Complaint(
                id=oid,
                booking_id=b.id,
                complainant_id=b.customer_id,
                against_user_id=session.get(VendorProfile, b.vendor_id).user_id,
                assigned_admin_id=system_admin.id,
                subject=f"[Demo] Service Quality Complaint #{ci:02d}",
                description=f"[Demo] Sample complaint #{ci:02d} regarding schedule timing.",
                status=s,
                resolution_notes=(
                    "[Demo] Reviewed and resolved."
                    if s in {ComplaintStatus.RESOLVED, ComplaintStatus.DISMISSED}
                    else None
                ),
                resolved_at=(
                    now - timedelta(days=1)
                    if s in {ComplaintStatus.RESOLVED, ComplaintStatus.DISMISSED}
                    else None
                ),
                is_seed_data=True,
            ),
            stats,
        )

    # ------------------------------------------------------------------
    # I. Conversations (10), Messages (40+), Notifications (30+)
    # ------------------------------------------------------------------
    for cv_idx in range(1, 11):
        bk = demo_bookings[cv_idx - 1]
        conv_id = _demo_id(f"conv:{cv_idx}")
        if session.get(Conversation, conv_id) is not None:
            stats.skipped += 1
            continue
        conv = Conversation(
            id=conv_id,
            customer_id=bk.customer_id,
            vendor_id=bk.vendor_id,
            booking_id=bk.id,
            subject=f"[Demo] Chat for {bk.booking_reference}",
            last_message_at=now - timedelta(hours=cv_idx),
            is_seed_data=True,
        )
        session.add(conv)
        session.flush()
        v_prof = session.get(VendorProfile, bk.vendor_id)
        for m_idx in range(1, 5):
            sender_id = bk.customer_id if m_idx % 2 == 1 else v_prof.user_id
            session.add(
                Message(
                    id=_demo_id(f"msg:{cv_idx}:{m_idx}"),
                    conversation_id=conv.id,
                    sender_user_id=sender_id,
                    body=f"[Demo] Message #{m_idx} regarding {bk.booking_reference}.",
                    attachment_references=[],
                    is_read=(m_idx < 4),
                    sent_at=now - timedelta(hours=cv_idx * 4 - m_idx),
                    is_seed_data=True,
                )
            )
        stats.created += 5

    notif_types = [
        NotificationType.BOOKING_UPDATE,
        NotificationType.INQUIRY_RESPONSE,
        NotificationType.QUOTATION_RECEIVED,
        NotificationType.PAYMENT_UPDATE,
        NotificationType.NEW_MESSAGE,
        NotificationType.REVIEW_RECEIVED,
    ]
    for n_idx in range(1, 31):
        nt = notif_types[(n_idx - 1) % len(notif_types)]
        _get_or_create_by_id(
            session,
            Notification,
            _demo_id(f"notif:{n_idx}"),
            lambda oid, ni=n_idx, t=nt: Notification(
                id=oid,
                user_id=demo_customers[(ni - 1) % 6].id,
                notification_type=t,
                title=f"[Demo] {t.value.replace('_', ' ').title()}",
                body=f"[Demo] Automated notification #{ni:02d} for sample activity.",
                is_read=(ni % 2 == 0),
                read_at=(now - timedelta(hours=ni) if ni % 2 == 0 else None),
                is_seed_data=True,
            ),
            stats,
        )

    # ------------------------------------------------------------------
    # J. Audit Trails (35 append-only rows -> 58+ total)
    # ------------------------------------------------------------------
    audit_actions = [
        AuditActionType.AUTHENTICATION,
        AuditActionType.ACCOUNT_MANAGEMENT,
        AuditActionType.ACCOUNT_VERIFICATION,
        AuditActionType.VENDOR_MANAGEMENT,
        AuditActionType.SERVICE_MANAGEMENT,
        AuditActionType.BOOKING_MANAGEMENT,
        AuditActionType.PAYMENT_MANAGEMENT,
        AuditActionType.REFUND_MANAGEMENT,
        AuditActionType.PAYOUT_MANAGEMENT,
        AuditActionType.ADMINISTRATIVE_ACTION,
    ]
    for a_idx in range(1, 36):
        aid = _demo_id(f"audit:{a_idx}")
        if session.get(AuditTrail, aid) is not None:
            stats.skipped += 1
            continue
        act = audit_actions[(a_idx - 1) % len(audit_actions)]
        session.add(
            AuditTrail(
                id=aid,
                user_id=str(super_admin.id if a_idx % 2 == 0 else system_admin.id),
                user_name="superadmin@handaan.local" if a_idx % 2 == 0 else "admin@handaan.local",
                actor_role="super_admin" if a_idx % 2 == 0 else "system_admin",
                date_time=now - timedelta(hours=a_idx),
                action_type=act,
                severity=AuditSeverity.INFO,
                status=AuditStatus.SUCCESS,
                description=f"[Demo] Seeded audit event #{a_idx:02d} ({act.value}).",
                target_entity="demo_record",
                target_id=f"DEMO-{a_idx:03d}",
                event_metadata={"demo": True, "sequence": a_idx},
                created_at=now - timedelta(hours=a_idx),
                updated_at=now - timedelta(hours=a_idx),
                is_seed_data=True,
            )
        )
        stats.created += 1

    return stats


def main() -> None:
    ensure_safe_seed_environment()
    with session_scope() as session:
        summary = seed_demo_expansion(session)
        summary.print_summary()


if __name__ == "__main__":
    main()
