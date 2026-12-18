from datetime import date, datetime, time, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.session import session_scope
from app.models.base import BookingParticipantRole, BookingStatus, BookingType, PaymentStatus
from app.models.bookings import (
    Booking,
    BookingParticipant,
    BookingRequirement,
    BookingSchedule,
    BookingStatusHistory,
)
from app.models.events import Event
from app.models.identity import User
from app.models.inquiries import Quotation, QuotationItem
from app.models.marketplace import Service
from app.models.vendors import VendorProfile
from app.scripts.seeders.seeder_utils import (
    SeederStats,
    ensure_safe_seed_environment,
    get_or_create_by_id,
    get_or_create_by_unique,
    stable_seed_uuid,
)


def seed_bookings(session: Session) -> SeederStats:
    stats = SeederStats("seed_bookings")
    now = datetime.now(timezone.utc)

    customer = session.scalar(select(User).where(User.email == "verified@handaan.local"))
    vendor = session.scalar(select(VendorProfile).limit(1))
    q1 = session.scalar(select(Quotation).where(Quotation.quotation_reference == "QT-2027-0001"))
    q2 = session.scalar(select(Quotation).where(Quotation.quotation_reference == "QT-2027-0002"))
    ev1 = session.scalar(select(Event).where(Event.event_name == "Bautista-Cruz Garden Wedding"))
    ev2 = session.scalar(select(Event).where(Event.event_name == "Handaan Year-End Appreciation Gala"))
    s1 = (
        session.scalar(
            select(QuotationItem.service_id).where(
                QuotationItem.quotation_id == q1.id,
                QuotationItem.service_id.is_not(None),
            )
        )
        if q1 is not None
        else None
    )
    s2 = (
        session.scalar(
            select(QuotationItem.service_id).where(
                QuotationItem.quotation_id == q2.id,
                QuotationItem.service_id.is_not(None),
            )
        )
        if q2 is not None
        else None
    )
    fallback_service = session.scalar(select(Service).limit(1))
    s1_id = s1 or (fallback_service.id if fallback_service is not None else None)
    s2_id = s2 or (fallback_service.id if fallback_service is not None else None)

    if not all([customer, vendor, q1, q2, ev1, ev2, s1_id, s2_id]):
        raise RuntimeError("Missing prerequisites. Run seed_events first.")

    b1 = get_or_create_by_unique(
        session,
        Booking,
        Booking.booking_reference == "BK-2027-0001",
        stable_seed_uuid("booking:BK-2027-0001"),
        lambda: Booking(
            booking_reference="BK-2027-0001",
            booking_type=BookingType.QUOTATION,
            customer_id=customer.id,
            vendor_id=vendor.id,
            service_id=s1_id,
            event_id=ev1.id,
            accepted_quotation_id=q1.id,
            booked_at=now,
            service_date=date(2027, 2, 14),
            agreed_amount=Decimal("205000.00"),
            currency="PHP",
            payment_status=PaymentStatus.PAID,
            booking_status=BookingStatus.COMPLETED,
            contract_reference="https://res.cloudinary.com/dfqsud2z/raw/upload/v1/handaan/seed/contract_bk1.pdf",
            is_seed_data=True,
        ),
        stats,
    )

    b2 = get_or_create_by_unique(
        session,
        Booking,
        Booking.booking_reference == "BK-2027-0002",
        stable_seed_uuid("booking:BK-2027-0002"),
        lambda: Booking(
            booking_reference="BK-2027-0002",
            booking_type=BookingType.QUOTATION,
            customer_id=customer.id,
            vendor_id=vendor.id,
            service_id=s2_id,
            event_id=ev2.id,
            accepted_quotation_id=q2.id,
            booked_at=now,
            service_date=date(2027, 3, 20),
            agreed_amount=Decimal("120000.00"),
            currency="PHP",
            payment_status=PaymentStatus.PENDING,
            booking_status=BookingStatus.AWAITING_PAYMENT,
            contract_reference="https://res.cloudinary.com/dfqsud2z/raw/upload/v1/handaan/seed/contract_bk2.pdf",
            is_seed_data=True,
        ),
        stats,
    )

    for key, bk, sdate in [("b1", b1, date(2027, 2, 14)), ("b2", b2, date(2027, 3, 20))]:
        get_or_create_by_id(
            session,
            BookingParticipant,
            stable_seed_uuid(f"bpart:{key}:customer"),
            lambda b=bk: BookingParticipant(
                booking_id=b.id,
                user_id=customer.id,
                participant_role=BookingParticipantRole.CUSTOMER,
                full_name=customer.full_name,
                contact_number="+639171000001",
                email=customer.email,
                is_seed_data=True,
            ),
            stats,
        )
        get_or_create_by_id(
            session,
            BookingParticipant,
            stable_seed_uuid(f"bpart:{key}:coordinator"),
            lambda b=bk: BookingParticipant(
                booking_id=b.id,
                participant_role=BookingParticipantRole.ONSITE_COORDINATOR,
                full_name="Clarisse Ramos",
                contact_number="+639173000003",
                email="events@narraestate.local",
                is_seed_data=True,
            ),
            stats,
        )
        get_or_create_by_id(
            session,
            BookingSchedule,
            stable_seed_uuid(f"bsched:{key}:setup"),
            lambda b=bk, sd=sdate: BookingSchedule(
                booking_id=b.id,
                milestone_title="Ingress & Venue Setup",
                scheduled_date=sd,
                start_time=time(10, 0),
                end_time=time(14, 0),
                location_notes="Service entrance loading bay",
                is_seed_data=True,
            ),
            stats,
        )
        get_or_create_by_id(
            session,
            BookingRequirement,
            stable_seed_uuid(f"breq:{key}:power"),
            lambda b=bk: BookingRequirement(
                booking_id=b.id,
                requirement_text="Dedicated 30A power outlet for catering warmers",
                is_fulfilled=True,
                is_seed_data=True,
            ),
            stats,
        )

    for key, bk, prev_st, new_st, reason in [
        ("b1:1", b1, None, BookingStatus.PENDING_CONFIRMATION, "Booking created from QT-2027-0001"),
        ("b1:2", b1, BookingStatus.PENDING_CONFIRMATION, BookingStatus.CONFIRMED, "Payment verified"),
        ("b1:3", b1, BookingStatus.CONFIRMED, BookingStatus.COMPLETED, "Event concluded smoothly"),
        ("b2:1", b2, None, BookingStatus.AWAITING_PAYMENT, "Awaiting Xendit settlement"),
    ]:
        get_or_create_by_id(
            session,
            BookingStatusHistory,
            stable_seed_uuid(f"bhist:{key}"),
            lambda b=bk, p=prev_st, n=new_st, r=reason: BookingStatusHistory(
                booking_id=b.id,
                previous_status=p,
                new_status=n,
                changed_by_user_id=customer.id,
                reason=r,
                changed_at=now,
                is_seed_data=True,
            ),
            stats,
        )

    stats.details["bookings"] = session.scalar(select(func.count(Booking.id))) or 0
    return stats


def main() -> None:
    ensure_safe_seed_environment()
    with session_scope() as session:
        stats = seed_bookings(session)
        stats.print_summary()


if __name__ == "__main__":
    main()
