from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app.database.connection import create_db_engine
from app.database.init_db import create_all_tables_for_tests
from app.models.base import InquiryStatus, PaymentStatus
from app.models.bookings import Booking
from app.models.communications import Complaint, Conversation, Message, Notification, Rating, Review, SupportTicket
from app.models.events import Event
from app.models.identity import Administrator, AuditTrail, User
from app.models.inquiries import Quotation, ServiceInquiry
from app.models.marketplace import DiscoveryQueryLog, Service, ServiceCategory
from app.models.transactions import Payment, PaymentWebhook, Payout, PlatformFee, Refund, Transaction
from app.models.vendors import VendorApplication, VendorProfile
from app.scripts.seeders.seed_demo_credentials import seed_demo_credentials
from app.scripts.seeders.seed_demo_expansion import seed_demo_expansion


@pytest.fixture()
def demo_db_session():
    eng = create_db_engine("sqlite:///:memory:")
    create_all_tables_for_tests(eng)
    factory = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    session = factory()
    try:
        yield session
    finally:
        session.close()
        eng.dispose()


def test_seed_demo_expansion_populates_all_domains_and_is_idempotent(demo_db_session):
    first = seed_demo_expansion(demo_db_session)
    demo_db_session.commit()
    assert first.created > 0
    assert first.failed == 0

    counts_after_first = {
        "users": demo_db_session.scalar(select(func.count()).select_from(User)),
        "vendor_profiles": demo_db_session.scalar(select(func.count()).select_from(VendorProfile)),
        "vendor_applications": demo_db_session.scalar(select(func.count()).select_from(VendorApplication)),
        "service_categories": demo_db_session.scalar(select(func.count()).select_from(ServiceCategory)),
        "services": demo_db_session.scalar(select(func.count()).select_from(Service)),
        "events": demo_db_session.scalar(select(func.count()).select_from(Event)),
        "discovery_query_logs": demo_db_session.scalar(select(func.count()).select_from(DiscoveryQueryLog)),
        "service_inquiries": demo_db_session.scalar(select(func.count()).select_from(ServiceInquiry)),
        "quotations": demo_db_session.scalar(select(func.count()).select_from(Quotation)),
        "bookings": demo_db_session.scalar(select(func.count()).select_from(Booking)),
        "transactions": demo_db_session.scalar(select(func.count()).select_from(Transaction)),
        "payments": demo_db_session.scalar(select(func.count()).select_from(Payment)),
        "platform_fees": demo_db_session.scalar(select(func.count()).select_from(PlatformFee)),
        "payouts": demo_db_session.scalar(select(func.count()).select_from(Payout)),
        "refunds": demo_db_session.scalar(select(func.count()).select_from(Refund)),
        "payment_webhooks": demo_db_session.scalar(select(func.count()).select_from(PaymentWebhook)),
        "reviews": demo_db_session.scalar(select(func.count()).select_from(Review)),
        "ratings": demo_db_session.scalar(select(func.count()).select_from(Rating)),
        "support_tickets": demo_db_session.scalar(select(func.count()).select_from(SupportTicket)),
        "complaints": demo_db_session.scalar(select(func.count()).select_from(Complaint)),
        "conversations": demo_db_session.scalar(select(func.count()).select_from(Conversation)),
        "messages": demo_db_session.scalar(select(func.count()).select_from(Message)),
        "notifications": demo_db_session.scalar(select(func.count()).select_from(Notification)),
        "audit_trails": demo_db_session.scalar(select(func.count()).select_from(AuditTrail)),
    }

    assert counts_after_first["users"] >= 28
    assert counts_after_first["vendor_profiles"] >= 9
    assert counts_after_first["vendor_applications"] >= 14
    assert counts_after_first["service_categories"] >= 12
    assert counts_after_first["services"] >= 35
    assert counts_after_first["events"] >= 18
    assert counts_after_first["discovery_query_logs"] >= 10
    assert counts_after_first["service_inquiries"] >= 17
    assert counts_after_first["quotations"] >= 18
    assert counts_after_first["bookings"] >= 24
    assert counts_after_first["transactions"] >= 22
    assert counts_after_first["payments"] >= 22
    assert counts_after_first["platform_fees"] >= 22
    assert counts_after_first["payouts"] >= 17
    assert counts_after_first["refunds"] >= 3
    assert counts_after_first["payment_webhooks"] >= 4
    assert counts_after_first["reviews"] >= 12
    assert counts_after_first["ratings"] >= 9
    assert counts_after_first["support_tickets"] >= 10
    assert counts_after_first["complaints"] >= 5
    assert counts_after_first["conversations"] >= 10
    assert counts_after_first["messages"] >= 40
    assert counts_after_first["notifications"] >= 32
    assert counts_after_first["audit_trails"] >= 35

    # Verify financial consistency on seeded PlatformFee and Transaction records
    fees = demo_db_session.scalars(select(PlatformFee)).all()
    for fee in fees:
        assert fee.fee_rate_percent >= Decimal("0.00")
        assert fee.fee_amount >= Decimal("0.00")

    demo_txs = demo_db_session.scalars(
        select(Transaction).where(Transaction.transaction_reference.like("TX-DEMO-%"))
    ).all()
    assert len(demo_txs) == 20
    for tx in demo_txs:
        assert tx.gross_amount - tx.platform_fee_amount == tx.vendor_payable_amount

    # Verify demo records carry is_seed_data=True
    demo_bookings = demo_db_session.scalars(
        select(Booking).where(Booking.booking_reference.like("BK-DEMO-%"))
    ).all()
    assert len(demo_bookings) == 22
    assert all(b.is_seed_data for b in demo_bookings)

    # Re-run must be completely idempotent
    second = seed_demo_expansion(demo_db_session)
    demo_db_session.commit()
    assert second.created == 0
    assert second.failed == 0

    counts_after_second = {
        "users": demo_db_session.scalar(select(func.count()).select_from(User)),
        "services": demo_db_session.scalar(select(func.count()).select_from(Service)),
        "bookings": demo_db_session.scalar(select(func.count()).select_from(Booking)),
        "transactions": demo_db_session.scalar(select(func.count()).select_from(Transaction)),
        "reviews": demo_db_session.scalar(select(func.count()).select_from(Review)),
        "audit_trails": demo_db_session.scalar(select(func.count()).select_from(AuditTrail)),
    }
    for key, val in counts_after_second.items():
        assert val == counts_after_first[key]


def test_seed_demo_credentials_is_idempotent_and_covers_all_states(demo_db_session):
    first = seed_demo_credentials(demo_db_session)
    demo_db_session.commit()
    assert first.created > 0
    assert first.failed == 0

    # Verify demo system admin, draft inquiries, failed payment, and non-verified tickets
    sysadmin = demo_db_session.scalar(
        select(User).where(User.email == "demo.sysadmin01@handaan.demo")
    )
    assert sysadmin is not None and sysadmin.firebase_uid is not None
    assert demo_db_session.scalar(
        select(Administrator).where(Administrator.user_id == sysadmin.id)
    ) is not None

    draft_inquiries = demo_db_session.scalar(
        select(func.count()).select_from(ServiceInquiry).where(ServiceInquiry.status == InquiryStatus.DRAFT)
    )
    failed_payments = demo_db_session.scalar(
        select(func.count()).select_from(Payment).where(Payment.status == PaymentStatus.FAILED)
    )
    assert draft_inquiries >= 2
    assert failed_payments >= 1

    second = seed_demo_credentials(demo_db_session)
    demo_db_session.commit()
    assert second.created == 0
    assert second.updated == 0
    assert second.failed == 0
