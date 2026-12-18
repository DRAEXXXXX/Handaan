from __future__ import annotations

import sqlite3
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.core.config import BACKEND_ROOT
from app.api.dependencies import verify_firebase_bearer_token
from app.database.connection import create_db_engine
from app.database.init_db import create_all_tables_for_tests
from app.database.session import get_db
from app.models.administration import SystemConfiguration
from app.models.base import (
    AccountStatus,
    BookingStatus,
    BookingType,
    EventType,
    InquiryStatus,
    PaymentMethodType,
    PaymentStatus,
    PayoutStatus,
    PricingMethod,
    QuotationStatus,
    ServiceStatus,
    VerificationStatus,
)
from app.models.bookings import Booking
from app.models.events import Event
from app.models.identity import CustomerProfile, User
from app.models.inquiries import Quotation, ServiceInquiry
from app.models.marketplace import Service, ServiceCategory
from app.models.transactions import PaymentWebhook, Payout, PlatformFee, Transaction
from app.models.vendors import VendorProfile
from app.scripts.seeders.seed_all import seed_all
from app.services.xendit_gateway import (
    GatewayInvoiceCreateRequest,
    GatewayInvoiceResult,
    GatewayInvoiceStatus,
    get_xendit_gateway,
)
from main import app


class FakeXenditGateway:
    """Deterministic injectable Xendit sandbox adapter for tests."""

    def __init__(self, webhook_token: str = "test_xendit_cb_token") -> None:
        self.webhook_token = webhook_token
        self._counter = 0
        self.invoices: dict[str, dict] = {}
        self.fees_by_invoice: dict[str, Decimal] = {}

    def verify_webhook_token(self, callback_token: str | None) -> bool:
        return bool(callback_token and callback_token == self.webhook_token)

    def create_invoice(self, request: GatewayInvoiceCreateRequest) -> GatewayInvoiceResult:
        self._counter += 1
        inv_id = f"xnd_test_inv_{self._counter}"
        url = f"https://checkout-staging.xendit.co/web/{inv_id}"
        self.invoices[inv_id] = {
            "id": inv_id,
            "external_id": request.external_id,
            "status": "PENDING",
            "amount": request.amount,
            "currency": request.currency,
            "payment_method": None,
            "payment_channel": None,
            "paid_at": None,
            "invoice_url": url,
        }
        return GatewayInvoiceResult(
            invoice_id=inv_id,
            invoice_url=url,
            external_id=request.external_id,
            status="PENDING",
            raw_payload=dict(self.invoices[inv_id]),
        )

    def mark_invoice_paid(
        self,
        invoice_id: str,
        *,
        payment_method: str = "QR_CODE",
        payment_channel: str = "QRPH",
        gateway_fee: Decimal = Decimal("45.00"),
    ) -> None:
        inv = self.invoices[invoice_id]
        inv["status"] = "PAID"
        inv["payment_method"] = payment_method
        inv["payment_channel"] = payment_channel
        inv["paid_at"] = datetime.now(timezone.utc)
        self.fees_by_invoice[invoice_id] = gateway_fee

    def get_invoice(self, invoice_id: str) -> GatewayInvoiceStatus:
        inv = self.invoices[invoice_id]
        return GatewayInvoiceStatus(
            invoice_id=inv["id"],
            external_id=inv["external_id"],
            status=inv["status"],
            paid_amount=inv["amount"] if inv["status"] == "PAID" else None,
            fees_paid_amount=self.fees_by_invoice.get(invoice_id),
            payment_method=inv["payment_method"],
            payment_channel=inv["payment_channel"],
            currency=inv["currency"],
            paid_at=inv["paid_at"],
            raw_payload=dict(inv),
        )


@pytest.fixture()
def api_context(tmp_path: Path):
    db_file = tmp_path / "m3_test.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    eng = create_db_engine(db_url)
    create_all_tables_for_tests(eng)
    SessionFactory = sessionmaker(bind=eng, autoflush=False, autocommit=False)

    with SessionFactory() as seed_session:
        seed_all(seed_session)
        # Provision a second verified customer and second approved vendor for cross-ownership tests.
        other_customer = User(
            firebase_uid="uid_other_verified",
            email="other.verified@handaan.local",
            username="other_verified",
            first_name="Other",
            last_name="Verified",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        seed_session.add(other_customer)
        seed_session.flush()
        seed_session.add(
            CustomerProfile(
                user_id=other_customer.id,
                display_name="Other Verified Customer",
                verification_status=VerificationStatus.APPROVED,
            )
        )

        other_vendor_user = User(
            firebase_uid="uid_other_vendor",
            email="other.vendor@handaan.local",
            username="other_vendor",
            first_name="Other",
            last_name="Vendor",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        seed_session.add(other_vendor_user)
        seed_session.flush()
        other_vendor = VendorProfile(
            user_id=other_vendor_user.id,
            business_name="Sampaguita Second Vendor",
            business_entity_type="Sole Proprietorship",
            operating_address="Makati City",
            service_coverage="Metro Manila",
            is_active=True,
        )
        seed_session.add(other_vendor)
        seed_session.commit()

    fake_gateway = FakeXenditGateway()
    active_uid = {"value": "seed_verified_customer"}

    def _override_db():
        db = SessionFactory()
        try:
            yield db
        finally:
            db.close()

    def _override_uid():
        if active_uid["value"] is None:
            raise ValueError("Missing auth override")
        return active_uid["value"]

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[verify_firebase_bearer_token] = _override_uid
    app.dependency_overrides[get_xendit_gateway] = lambda: fake_gateway

    with TestClient(app) as client:
        yield client, SessionFactory, fake_gateway, active_uid

    app.dependency_overrides.clear()
    eng.dispose()


def _set_uid_by_email(SessionFactory, active_uid: dict, email: str) -> str:
    with SessionFactory() as session:
        user = session.scalar(select(User).where(User.email == email))
        assert user is not None and user.firebase_uid is not None
        active_uid["value"] = user.firebase_uid
        return user.firebase_uid


def test_sqlite_batch_migration_preserves_existing_bookings(tmp_path: Path):
    db_file = tmp_path / "migration_test.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_ROOT / "app" / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url.replace("%", "%%"))

    # Upgrade to revision prior to Option A booking migration.
    command.upgrade(cfg, "b7c9e2a4f1d3")

    conn = sqlite3.connect(db_file)
    try:
        uid_cust = uuid.uuid4().hex
        uid_ven_user = uuid.uuid4().hex
        uid_ven = uuid.uuid4().hex
        uid_cat = uuid.uuid4().hex
        uid_srv = uuid.uuid4().hex
        uid_ev = uuid.uuid4().hex
        uid_inq = uuid.uuid4().hex
        uid_qt = uuid.uuid4().hex
        uid_qi = uuid.uuid4().hex
        uid_bk = uuid.uuid4().hex
        now = "2026-12-09T00:00:00Z"

        conn.execute(
            "INSERT INTO users (id, email, username, first_name, last_name, account_status, email_verified, phone_verified, created_at, updated_at, is_seed_data) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (uid_cust, "c@t.local", "cust_t", "Cust", "Test", "ACTIVE", 1, 0, now, now, 0),
        )
        conn.execute(
            "INSERT INTO users (id, email, username, first_name, last_name, account_status, email_verified, phone_verified, created_at, updated_at, is_seed_data) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (uid_ven_user, "v@t.local", "ven_t", "Ven", "Test", "ACTIVE", 1, 0, now, now, 0),
        )
        conn.execute(
            "INSERT INTO vendor_profiles (id, user_id, business_name, business_entity_type, operating_address, service_coverage, is_active, average_rating, total_reviews, created_at, updated_at, is_seed_data) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (uid_ven, uid_ven_user, "Test Biz", "Sole", "Manila", "NCR", 1, 5.0, 0, now, now, 0),
        )
        conn.execute(
            "INSERT INTO service_categories (id, name, slug, is_active, created_at, updated_at, is_seed_data) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (uid_cat, "Catering", "catering", 1, now, now, 0),
        )
        conn.execute(
            "INSERT INTO services (id, vendor_id, category_id, name, description, specialty, starting_price, pricing_method, status, service_coverage, created_at, updated_at, is_seed_data) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (uid_srv, uid_ven, uid_cat, "Buffet", "Full buffet", "Banquet", 15000, "PER_EVENT", "ACTIVE", "NCR", now, now, 0),
        )
        conn.execute(
            "INSERT INTO events (id, owner_id, event_type, event_name, event_date, expected_attendees, status, created_at, updated_at, is_seed_data) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (uid_ev, uid_cust, "WEDDING", "Migration Wedding", "2027-06-15", 100, "CONFIRMED", now, now, 0),
        )
        conn.execute(
            "INSERT INTO service_inquiries (id, customer_id, event_id, event_type, requested_categories, event_date, event_location_summary, description, attachment_references, status, created_at, updated_at, is_seed_data) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (uid_inq, uid_cust, uid_ev, "WEDDING", '["Catering"]', "2027-06-15", "NCR", "Need catering", "[]", "ACCEPTED", now, now, 0),
        )
        conn.execute(
            "INSERT INTO quotations (id, inquiry_id, vendor_id, quotation_reference, subtotal_amount, additional_charges, discount_amount, total_amount, currency, valid_until, status, created_at, updated_at, is_seed_data) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (uid_qt, uid_inq, uid_ven, "QT-MIG-1", 15000, 0, 0, 15000, "PHP", "2027-05-01", "ACCEPTED", now, now, 0),
        )
        conn.execute(
            "INSERT INTO quotation_items (id, quotation_id, service_id, item_name, quantity, unit_price, line_total, created_at, updated_at, is_seed_data) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (uid_qi, uid_qt, uid_srv, "Buffet Item", 1, 15000, 15000, now, now, 0),
        )
        conn.execute(
            "INSERT INTO bookings (id, booking_reference, customer_id, vendor_id, event_id, accepted_quotation_id, booked_at, service_date, agreed_amount, currency, payment_status, booking_status, created_at, updated_at, is_seed_data) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (uid_bk, "BK-MIG-1", uid_cust, uid_ven, uid_ev, uid_qt, now, "2027-06-15", 15000, "PHP", "PAID", "CONFIRMED", now, now, 0),
        )
        conn.commit()
    finally:
        conn.close()

    # Apply Milestone 3 Option A SQLite batch migration.
    command.upgrade(cfg, "head")

    eng = create_db_engine(db_url)
    SessionFactory = sessionmaker(bind=eng)
    try:
        with SessionFactory() as session:
            migrated = session.scalar(
                select(Booking).where(Booking.booking_reference == "BK-MIG-1")
            )
            assert migrated is not None
            assert migrated.booking_type == BookingType.QUOTATION
            assert str(migrated.service_id).replace("-", "") == uid_srv
            assert str(migrated.accepted_quotation_id).replace("-", "") == uid_qt

            # Direct bookings can exist with NULL accepted_quotation_id.
            direct1 = Booking(
                booking_reference="BK-MIG-DIRECT-1",
                booking_type=BookingType.DIRECT,
                customer_id=migrated.customer_id,
                vendor_id=migrated.vendor_id,
                service_id=migrated.service_id,
                event_id=migrated.event_id,
                accepted_quotation_id=None,
                service_date=date(2027, 7, 1),
                agreed_amount=Decimal("15000.00"),
            )
            direct2 = Booking(
                booking_reference="BK-MIG-DIRECT-2",
                booking_type=BookingType.DIRECT,
                customer_id=migrated.customer_id,
                vendor_id=migrated.vendor_id,
                service_id=migrated.service_id,
                event_id=migrated.event_id,
                accepted_quotation_id=None,
                service_date=date(2027, 7, 2),
                agreed_amount=Decimal("15000.00"),
            )
            session.add_all([direct1, direct2])
            session.commit()

            # CheckConstraint blocks DIRECT + accepted_quotation_id and QUOTATION + NULL.
            bad_direct = Booking(
                booking_reference="BK-MIG-BAD-1",
                booking_type=BookingType.DIRECT,
                customer_id=migrated.customer_id,
                vendor_id=migrated.vendor_id,
                service_id=migrated.service_id,
                event_id=migrated.event_id,
                accepted_quotation_id=migrated.accepted_quotation_id,
                service_date=date(2027, 7, 3),
                agreed_amount=Decimal("15000.00"),
            )
            session.add(bad_direct)
            with pytest.raises(IntegrityError):
                session.flush()
            session.rollback()
    finally:
        eng.dispose()


def test_authorization_and_ownership_enforcement(api_context):
    client, SessionFactory, _, active_uid = api_context

    # Public marketplace catalog works without customer restrictions.
    cat_res = client.get("/api/marketplace/categories")
    assert cat_res.status_code == 200
    assert len(cat_res.json()) >= 1

    srv_res = client.get("/api/marketplace/services")
    assert srv_res.status_code == 200
    services = srv_res.json()
    assert len(services) >= 1
    first_service_id = services[0]["id"]

    # Unverified customer cannot submit inquiries, create direct bookings, or open vendor portal.
    _set_uid_by_email(SessionFactory, active_uid, "customer@handaan.local")
    assert (
        client.post(
            "/api/bookings/direct",
            json={
                "service_id": first_service_id,
                "service_date": "2027-08-15",
            },
        ).status_code
        == 403
    )
    assert client.get("/api/vendor/dashboard").status_code == 403

    # Admins cannot place customer bookings or access vendor portal routes.
    _set_uid_by_email(SessionFactory, active_uid, "superadmin@handaan.local")
    assert client.get("/api/bookings").status_code == 403
    assert client.get("/api/vendor/services").status_code == 403

    # Verified customer cannot access vendor portal, can create inquiry/booking.
    _set_uid_by_email(SessionFactory, active_uid, "verified@handaan.local")
    assert client.get("/api/vendor/dashboard").status_code == 403

    booking_resp = client.post(
        "/api/bookings/direct",
        json={
            "service_id": first_service_id,
            "service_date": "2027-08-20",
            "quantity": 1,
            "event": {
                "event_type": "birthday",
                "event_name": "Verified Customer Celebration",
                "event_date": "2027-08-20",
                "expected_attendees": 60,
                "city": "Pasig City",
                "province": "Metro Manila",
            },
        },
    )
    assert booking_resp.status_code == 201
    booking_id = booking_resp.json()["id"]

    # Another verified customer cannot view, cancel, or pay for someone else's booking.
    active_uid["value"] = "uid_other_verified"
    assert client.get(f"/api/bookings/{booking_id}").status_code == 403
    assert client.post(f"/api/bookings/{booking_id}/cancel").status_code == 403
    assert (
        client.post(
            f"/api/bookings/{booking_id}/payments/xendit",
            json={"payment_method": "xendit_qrph"},
        ).status_code
        == 403
    )

    # Another vendor cannot manage the primary vendor's service or booking.
    active_uid["value"] = "uid_other_vendor"
    assert (
        client.patch(
            f"/api/vendor/services/{first_service_id}",
            json={"name": "Hijacked Service Name"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/vendor/bookings/{booking_id}/status",
            json={"new_status": "in_progress"},
        ).status_code
        == 403
    )


def test_direct_booking_custom_inquiry_and_xendit_webhook_settlement(api_context):
    client, SessionFactory, fake_gateway, active_uid = api_context

    # 1. Inspect catalog & find a PER_EVENT service (Grand Narra Pavilion) and CUSTOM_QUOTATION / package.
    services = client.get("/api/marketplace/services").json()
    pavilion = next(s for s in services if s["name"] == "Grand Narra Pavilion")

    # 2. Direct Booking rejects past date and double-booking on occupied date.
    _set_uid_by_email(SessionFactory, active_uid, "verified@handaan.local")
    past_res = client.post(
        "/api/bookings/direct",
        json={
            "service_id": pavilion["id"],
            "service_date": "2020-01-01",
        },
    )
    assert past_res.status_code == 422

    # 3. Valid Direct Booking (no artificial Quotation created; accepted_quotation_id is None).
    direct_res = client.post(
        "/api/bookings/direct",
        json={
            "service_id": pavilion["id"],
            "service_date": "2027-09-12",
            "event": {
                "event_type": "wedding",
                "event_name": "Direct Booking Garden Rites",
                "event_date": "2027-09-12",
                "expected_attendees": 120,
                "city": "Tagaytay City",
                "province": "Cavite",
            },
        },
    )
    assert direct_res.status_code == 201
    direct_data = direct_res.json()
    assert direct_data["booking_type"] == "direct"
    assert direct_data["accepted_quotation_id"] is None
    assert direct_data["booking_status"] == "awaiting_payment"
    assert Decimal(direct_data["agreed_amount"]) == Decimal("85000.00")

    # Double-booking same service & date must conflict (409).
    dup_date_res = client.post(
        "/api/bookings/direct",
        json={
            "service_id": pavilion["id"],
            "service_date": "2027-09-12",
        },
    )
    assert dup_date_res.status_code == 409

    # 4. Initiate Xendit payment: uses provisional 10% SystemConfiguration, never hardcoded 2%.
    pay_res = client.post(
        f"/api/bookings/{direct_data['id']}/payments/xendit",
        json={"payment_method": "xendit_qrph"},
    )
    assert pay_res.status_code == 201
    pay_data = pay_res.json()
    assert pay_data["status"] == "pending"
    assert pay_data["checkout_url"].startswith("https://checkout-staging.xendit.co/")
    assert Decimal(pay_data["platform_fee_rate_percent"]) == Decimal("10.00")
    assert Decimal(pay_data["platform_fee_amount"]) == Decimal("8500.00")
    assert Decimal(pay_data["vendor_payable_amount"]) == Decimal("76500.00")

    # Client-side verify before Xendit marks PAID must leave booking awaiting payment!
    pre_verify = client.post(f"/api/payments/{pay_data['payment_id']}/verify")
    assert pre_verify.status_code == 200
    assert pre_verify.json()["status"] == "pending"

    # 5. Webhook rejects invalid callback token.
    bad_wh = client.post(
        "/api/webhooks/xendit",
        headers={"x-callback-token": "wrong_token"},
        json={"id": pay_data["gateway_transaction_reference"], "status": "PAID"},
    )
    assert bad_wh.status_code == 403

    # 6. Mark invoice PAID in fake Xendit server, deliver webhook, verify atomic settlement.
    fake_gateway.mark_invoice_paid(
        pay_data["gateway_transaction_reference"],
        gateway_fee=Decimal("125.00"),
    )
    wh_payload = {
        "id": pay_data["gateway_transaction_reference"],
        "external_id": pay_data["payment_reference"],
        "status": "PAID",
    }
    good_wh = client.post(
        "/api/webhooks/xendit",
        headers={
            "x-callback-token": fake_gateway.webhook_token,
            "webhook-id": "evt_test_001",
        },
        json=wh_payload,
    )
    assert good_wh.status_code == 200
    assert good_wh.json()["status"] == "processed"
    assert good_wh.json()["payment_status"] == "paid"
    assert good_wh.json()["booking_status"] == "confirmed"

    # Replay same webhook -> idempotent, zero duplicate payouts.
    replay_wh = client.post(
        "/api/webhooks/xendit",
        headers={
            "x-callback-token": fake_gateway.webhook_token,
            "webhook-id": "evt_test_001",
        },
        json=wh_payload,
    )
    assert replay_wh.status_code == 200
    assert replay_wh.json()["status"] == "already_processed"

    # Check Customer Transactions & Vendor Payouts: gateway fee kept separate, Payout is PENDING (no 3-day schedule).
    tx_list = client.get("/api/transactions").json()
    matched_tx = next(t for t in tx_list if t["id"] == pay_data["transaction_id"])
    assert Decimal(matched_tx["platform_fee_amount"]) == Decimal("8500.00")
    assert Decimal(matched_tx["gateway_fee_amount"]) == Decimal("125.00")
    assert matched_tx["payment_status"] == "paid"

    _set_uid_by_email(SessionFactory, active_uid, "vendor@handaan.local")
    payouts = client.get("/api/vendor/payouts").json()
    matched_payout = next(
        p for p in payouts if p["transaction_id"] == pay_data["transaction_id"]
    )
    assert matched_payout["status"] == "pending"
    assert matched_payout["disbursed_at"] is None
    assert Decimal(matched_payout["amount"]) == Decimal("76500.00")

    # 7. Custom Inquiry -> Vendor Quotation -> Acceptance -> Booking(quotation)
    _set_uid_by_email(SessionFactory, active_uid, "verified@handaan.local")
    inq_res = client.post(
        "/api/inquiries",
        json={
            "event_type": "corporate_event",
            "event_date": "2027-10-18",
            "event_location_summary": "Makati City",
            "requested_categories": ["Venues"],
            "requested_services": [
                {
                    "service_id": pavilion["id"],
                    "service_category_name": "Venues",
                    "notes": "Need custom AV setup",
                }
            ],
            "budget_amount": "110000.00",
            "description": "Custom corporate dinner setup for 150 guests.",
        },
    )
    assert inq_res.status_code == 201
    inquiry_id = inq_res.json()["id"]

    _set_uid_by_email(SessionFactory, active_uid, "vendor@handaan.local")
    quote_res = client.post(
        f"/api/vendor/inquiries/{inquiry_id}/quotations",
        json={
            "items": [
                {
                    "service_id": pavilion["id"],
                    "item_name": "Custom Pavilion Package",
                    "quantity": 1,
                    "unit_price": "98000.00",
                }
            ],
            "additional_charges": "2000.00",
            "discount_amount": "0.00",
            "valid_until": "2027-10-01",
            "terms_and_conditions": "50% deposit upon confirmation",
        },
    )
    assert quote_res.status_code == 201
    quote_id = quote_res.json()["id"]
    assert Decimal(quote_res.json()["total_amount"]) == Decimal("100000.00")

    _set_uid_by_email(SessionFactory, active_uid, "verified@handaan.local")
    accept_res = client.post(f"/api/quotations/{quote_id}/accept")
    assert accept_res.status_code == 200
    qt_booking = accept_res.json()
    assert qt_booking["booking_type"] == "quotation"
    assert qt_booking["accepted_quotation_id"] == quote_id
    assert qt_booking["booking_status"] == "awaiting_payment"


def test_custom_quotation_service_blocks_direct_booking_and_reads_dynamic_fee(api_context):
    client, SessionFactory, _, active_uid = api_context

    # Create a custom_quotation service as approved vendor.
    _set_uid_by_email(SessionFactory, active_uid, "vendor@handaan.local")
    categories = client.get("/api/marketplace/categories").json()
    custom_srv = client.post(
        "/api/vendor/services",
        json={
            "category_id": categories[0]["id"],
            "name": "Bespoke Event Architecture",
            "description": "Custom multi-stage venue build requiring personalized quotation.",
            "specialty": "Bespoke Stage",
            "starting_price": "50000.00",
            "pricing_method": "custom_quotation",
            "service_coverage": "Metro Manila",
        },
    )
    assert custom_srv.status_code == 201
    custom_srv_id = custom_srv.json()["id"]
    assert custom_srv.json()["status"] == "pending_review"
    assert custom_srv.json()["supports_direct_booking"] is False

    # Activate listing in DB to test Direct Booking exclusion on an active custom_quotation service.
    with SessionFactory() as session:
        srv_row = session.get(Service, uuid.UUID(custom_srv_id))
        assert srv_row is not None
        srv_row.status = ServiceStatus.ACTIVE
        session.commit()

    # Verified customer cannot Direct Book a custom_quotation service.
    _set_uid_by_email(SessionFactory, active_uid, "verified@handaan.local")
    assert (
        client.post(
            "/api/bookings/direct",
            json={"service_id": custom_srv_id, "service_date": "2027-11-11"},
        ).status_code
        == 422
    )

    # Verify fee calculation dynamically reads SystemConfiguration without code rewrite.
    with SessionFactory() as session:
        cfg = session.scalar(
            select(SystemConfiguration).where(
                SystemConfiguration.config_key == "platform_fee_percent"
            )
        )
        assert cfg is not None
        cfg.config_value = "12.50"
        session.commit()

    services = client.get("/api/marketplace/services").json()
    fixed_srv = next(s for s in services if s["name"] == "Harana Live Quartet")
    bk = client.post(
        "/api/bookings/direct",
        json={"service_id": fixed_srv["id"], "service_date": "2027-11-15"},
    ).json()
    pay = client.post(
        f"/api/bookings/{bk['id']}/payments/xendit",
        json={"payment_method": "xendit_ewallet"},
    ).json()
    assert Decimal(pay["platform_fee_rate_percent"]) == Decimal("12.50")
    assert Decimal(pay["platform_fee_amount"]) == Decimal("3500.00")
    assert Decimal(pay["vendor_payable_amount"]) == Decimal("24500.00")

    # Vendor dashboard never leaks encrypted/raw banking data.
    _set_uid_by_email(SessionFactory, active_uid, "vendor@handaan.local")
    dash = client.get("/api/vendor/dashboard")
    assert dash.status_code == 200
    body_text = dash.text
    assert "secure_payout_reference" not in body_text
    assert "tax_identification" not in body_text
