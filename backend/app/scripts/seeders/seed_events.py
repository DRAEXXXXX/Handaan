from datetime import date, datetime, time, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.session import session_scope
from app.models.base import EventStatus, EventType, InquiryStatus, QuotationStatus
from app.models.events import Event, EventLocation, EventRequirement
from app.models.identity import User
from app.models.inquiries import InquiryService, Quotation, QuotationItem, ServiceInquiry
from app.models.marketplace import Service
from app.models.vendors import VendorProfile
from app.scripts.seeders.seeder_utils import (
    SeederStats,
    ensure_safe_seed_environment,
    get_or_create_by_id,
    get_or_create_by_unique,
    stable_seed_uuid,
)


def seed_events(session: Session) -> SeederStats:
    stats = SeederStats("seed_events")
    now = datetime.now(timezone.utc)

    verified_customer = session.scalar(
        select(User).where(User.email == "verified@handaan.local")
    )
    unverified_customer = session.scalar(
        select(User).where(User.email == "customer@handaan.local")
    )
    vendor = session.scalar(select(VendorProfile).limit(1))
    services = list(session.scalars(select(Service).limit(3)).all())

    if verified_customer is None or vendor is None or len(services) < 2:
        raise RuntimeError(
            "Prerequisites missing. Run seed_customers, seed_vendors, and seed_marketplace first."
        )

    events_spec = [
        (
            "bautista-wedding",
            verified_customer.id,
            EventType.WEDDING,
            "Bautista-Cruz Garden Wedding",
            date(2027, 2, 14),
            180,
            Decimal("150000.00"),
            Decimal("250000.00"),
            EventStatus.CONFIRMED,
            "Grand Narra Pavilion",
            "Tagaytay City",
            "Cavite",
        ),
        (
            "bautista-corporate-gala",
            verified_customer.id,
            EventType.CORPORATE_EVENT,
            "Handaan Year-End Appreciation Gala",
            date(2027, 3, 20),
            120,
            Decimal("90000.00"),
            Decimal("140000.00"),
            EventStatus.OPEN_FOR_INQUIRIES,
            "Ortigas Function Hall",
            "Pasig City",
            "Metro Manila",
        ),
        (
            "mendoza-debut",
            (unverified_customer or verified_customer).id,
            EventType.DEBUT,
            "Sophia's 18th Debut Celebration",
            date(2027, 4, 10),
            100,
            Decimal("80000.00"),
            Decimal("120000.00"),
            EventStatus.PLANNING,
            "Kapitolyo Garden Venue",
            "Pasig City",
            "Metro Manila",
        ),
    ]

    seeded_events: dict[str, Event] = {}
    for (
        key,
        owner_id,
        etype,
        ename,
        edate,
        attendees,
        bmin,
        bmax,
        estatus,
        venue_name,
        city,
        province,
    ) in events_spec:
        ev = get_or_create_by_id(
            session,
            Event,
            stable_seed_uuid(f"event:{key}"),
            lambda oid=owner_id, et=etype, en=ename, ed=edate, att=attendees, mn=bmin, mx=bmax, st=estatus: Event(
                owner_id=oid,
                event_type=et,
                event_name=en,
                event_date=ed,
                start_time=time(14, 0),
                end_time=time(22, 0),
                expected_attendees=att,
                budget_min=mn,
                budget_max=mx,
                description=f"Synthetic milestone event record for {en}.",
                status=st,
                is_seed_data=True,
            ),
            stats,
        )
        seeded_events[key] = ev

        get_or_create_by_unique(
            session,
            EventLocation,
            EventLocation.event_id == ev.id,
            stable_seed_uuid(f"event_loc:{key}"),
            lambda e=ev, vn=venue_name, ct=city, pv=province: EventLocation(
                event_id=e.id,
                venue_name=vn,
                street_line="100 Celebration Way",
                city=ct,
                province=pv,
                is_seed_data=True,
            ),
            stats,
        )
        get_or_create_by_id(
            session,
            EventRequirement,
            stable_seed_uuid(f"event_req:{key}"),
            lambda e=ev: EventRequirement(
                event_id=e.id,
                title="Backup Power & Ingress Access",
                details="Vendor setup starts 4 hours prior to guest arrival.",
                is_mandatory=True,
                is_seed_data=True,
            ),
            stats,
        )

    # Inquiries & Quotations
    inq_wedding = get_or_create_by_id(
        session,
        ServiceInquiry,
        stable_seed_uuid("inquiry:bautista-wedding"),
        lambda: ServiceInquiry(
            customer_id=verified_customer.id,
            event_id=seeded_events["bautista-wedding"].id,
            event_type=EventType.WEDDING,
            requested_categories=["Venues", "Catering"],
            event_date=date(2027, 2, 14),
            event_location_summary="Tagaytay City, Cavite",
            budget_amount=Decimal("220000.00"),
            description="Looking for venue pavilion + Filipino buffet for 180 guests.",
            status=InquiryStatus.ACCEPTED,
            submitted_at=now,
            is_seed_data=True,
        ),
        stats,
    )
    inq_gala = get_or_create_by_id(
        session,
        ServiceInquiry,
        stable_seed_uuid("inquiry:bautista-corporate-gala"),
        lambda: ServiceInquiry(
            customer_id=verified_customer.id,
            event_id=seeded_events["bautista-corporate-gala"].id,
            event_type=EventType.CORPORATE_EVENT,
            requested_categories=["Catering", "Entertainment"],
            event_date=date(2027, 3, 20),
            event_location_summary="Pasig City, Metro Manila",
            budget_amount=Decimal("130000.00"),
            description="Corporate banquet buffet and acoustic quartet for 120 guests.",
            status=InquiryStatus.QUOTED,
            submitted_at=now,
            is_seed_data=True,
        ),
        stats,
    )

    for key, inq, srv in [
        ("wedding:s0", inq_wedding, services[0]),
        ("wedding:s1", inq_wedding, services[1]),
        ("gala:s1", inq_gala, services[1]),
    ]:
        get_or_create_by_id(
            session,
            InquiryService,
            stable_seed_uuid(f"inq_srv:{key}"),
            lambda i=inq, s=srv: InquiryService(
                inquiry_id=i.id,
                service_id=s.id,
                service_category_name=s.name,
                notes="Seeded inquiry service request",
                is_seed_data=True,
            ),
            stats,
        )

    # Quotations (2 accepted quotations for 2 bookings + 1 sent quotation)
    q1 = get_or_create_by_unique(
        session,
        Quotation,
        Quotation.quotation_reference == "QT-2027-0001",
        stable_seed_uuid("quotation:QT-2027-0001"),
        lambda: Quotation(
            inquiry_id=inq_wedding.id,
            vendor_id=vendor.id,
            quotation_reference="QT-2027-0001",
            subtotal_amount=Decimal("200000.00"),
            additional_charges=Decimal("10000.00"),
            discount_amount=Decimal("5000.00"),
            total_amount=Decimal("205000.00"),
            currency="PHP",
            valid_until=date(2027, 1, 31),
            terms_and_conditions="50% down payment to lock event date.",
            status=QuotationStatus.ACCEPTED,
            is_seed_data=True,
        ),
        stats,
    )
    q2 = get_or_create_by_unique(
        session,
        Quotation,
        Quotation.quotation_reference == "QT-2027-0002",
        stable_seed_uuid("quotation:QT-2027-0002"),
        lambda: Quotation(
            inquiry_id=inq_gala.id,
            vendor_id=vendor.id,
            quotation_reference="QT-2027-0002",
            subtotal_amount=Decimal("114000.00"),
            additional_charges=Decimal("6000.00"),
            discount_amount=Decimal("0.00"),
            total_amount=Decimal("120000.00"),
            currency="PHP",
            valid_until=date(2027, 2, 28),
            terms_and_conditions="Full settlement 7 days before event date.",
            status=QuotationStatus.ACCEPTED,
            is_seed_data=True,
        ),
        stats,
    )
    get_or_create_by_unique(
        session,
        Quotation,
        Quotation.quotation_reference == "QT-2027-0003",
        stable_seed_uuid("quotation:QT-2027-0003"),
        lambda: Quotation(
            inquiry_id=inq_gala.id,
            vendor_id=vendor.id,
            quotation_reference="QT-2027-0003",
            subtotal_amount=Decimal("140000.00"),
            additional_charges=Decimal("0.00"),
            discount_amount=Decimal("5000.00"),
            total_amount=Decimal("135000.00"),
            currency="PHP",
            valid_until=date(2027, 2, 28),
            terms_and_conditions="Premium upgraded banquet option.",
            status=QuotationStatus.SENT,
            is_seed_data=True,
        ),
        stats,
    )

    for key, qt, srv, item_name, amt in [
        ("q1:pavilion", q1, services[0], "Grand Narra Pavilion Full-Day Rental", Decimal("85000.00")),
        ("q1:buffet", q1, services[1], "Kusina Heritage Buffet (180 pax)", Decimal("115000.00")),
        ("q2:buffet", q2, services[1], "Corporate Gala Buffet (120 pax)", Decimal("114000.00")),
    ]:
        get_or_create_by_id(
            session,
            QuotationItem,
            stable_seed_uuid(f"qitem:{key}"),
            lambda q=qt, s=srv, nm=item_name, a=amt: QuotationItem(
                quotation_id=q.id,
                service_id=s.id,
                item_name=nm,
                quantity=1,
                unit_price=a,
                line_total=a,
                is_seed_data=True,
            ),
            stats,
        )

    stats.details["events"] = session.scalar(select(func.count(Event.id))) or 0
    stats.details["inquiries"] = session.scalar(select(func.count(ServiceInquiry.id))) or 0
    stats.details["quotations"] = session.scalar(select(func.count(Quotation.id))) or 0
    return stats


def main() -> None:
    ensure_safe_seed_environment()
    with session_scope() as session:
        stats = seed_events(session)
        stats.print_summary()


if __name__ == "__main__":
    main()
