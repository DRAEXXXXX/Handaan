from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.database.connection import create_db_engine
from app.database.init_db import create_all_tables_for_tests
from app.models.base import (
    AccountStatus,
    BookingStatus,
    BookingType,
    EventType,
    PaymentMethodType,
    PaymentStatus,
    PricingMethod,
    ServiceStatus,
    VerificationStatus,
)
from app.models.bookings import Booking
from app.models.events import Event
from app.models.identity import CustomerProfile, User
from app.models.marketplace import Service, ServiceCategory
from app.models.transactions import Payment, Payout
from app.models.vendors import VendorProfile
from app.schemas.milestone3 import PaymentInitiateRequest
from app.services.errors import ConflictError, ProviderError
from app.services.payment_service import PaymentService
from app.services.xendit_gateway import (
    GatewayInvoiceCreateRequest,
    GatewayInvoiceResult,
    GatewayInvoiceStatus,
    XenditHttpGatewayAdapter,
)


def test_xendit_http_gateway_adapter_create_get_errors_and_webhook_token():
    # Missing credentials -> sanitized ProviderError
    empty_adapter = XenditHttpGatewayAdapter(
        settings=Settings(xendit_secret_key=None, xendit_webhook_token=None)
    )
    with pytest.raises(ProviderError, match="not configured"):
        empty_adapter.create_invoice(
            GatewayInvoiceCreateRequest(
                external_id="PAY-1",
                amount=Decimal("1000.00"),
                currency="PHP",
                description="Test",
                payer_email="cust@example.com",
                customer_name="Cust",
            )
        )
    assert empty_adapter.verify_webhook_token("anything") is False

    # Valid credentials + mocked HTTP transport
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path == "/v2/invoices":
            return httpx.Response(
                200,
                json={
                    "id": "xnd_inv_123",
                    "external_id": "PAY-1",
                    "invoice_url": "https://checkout-staging.xendit.co/web/xnd_inv_123",
                    "status": "PENDING",
                },
            )
        if request.method == "GET" and request.url.path == "/v2/invoices/xnd_inv_123":
            return httpx.Response(
                200,
                json={
                    "id": "xnd_inv_123",
                    "external_id": "PAY-1",
                    "status": "PAID",
                    "paid_amount": 1000,
                    "fees_paid_amount": 25,
                    "payment_method": "QRPH",
                    "payment_channel": "QRPH",
                },
            )
        return httpx.Response(401, json={"message": "Invalid API key"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    adapter = XenditHttpGatewayAdapter(
        settings=Settings(
            xendit_secret_key="xnd_development_mock",
            xendit_webhook_token="mock_token",
        ),
        http_client=client,
    )
    created = adapter.create_invoice(
        GatewayInvoiceCreateRequest(
            external_id="PAY-1",
            amount=Decimal("1000.00"),
            currency="PHP",
            description="Test",
            payer_email="cust@example.com",
            customer_name="Cust",
        )
    )
    assert created.invoice_id == "xnd_inv_123"
    assert created.invoice_url.startswith("https://")

    fetched = adapter.get_invoice("xnd_inv_123")
    assert fetched.status == "PAID"
    assert fetched.paid_amount == Decimal("1000")

    assert adapter.verify_webhook_token("mock_token") is True
    assert adapter.verify_webhook_token("wrong_token") is False

    with pytest.raises(ProviderError, match="401"):
        adapter.get_invoice("xnd_invalid")

    # Timeout -> ProviderError
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Timed out", request=request)

    timeout_adapter = XenditHttpGatewayAdapter(
        settings=Settings(xendit_secret_key="xnd_development_mock"),
        http_client=httpx.Client(transport=httpx.MockTransport(timeout_handler)),
    )
    with pytest.raises(ProviderError, match="Unable to reach Xendit"):
        timeout_adapter.get_invoice("xnd_inv_123")


class _MethodAwareMockGateway:
    def __init__(self) -> None:
        self.counter = 0
        self.next_status = "PENDING"
        self.next_paid_amount: Decimal | None = None

    def verify_webhook_token(self, callback_token: str | None) -> bool:
        return callback_token == "valid-token"

    def create_invoice(self, request: GatewayInvoiceCreateRequest) -> GatewayInvoiceResult:
        self.counter += 1
        inv_id = f"xnd_p1_{self.counter}"
        return GatewayInvoiceResult(
            invoice_id=inv_id,
            external_id=request.external_id,
            invoice_url=f"https://checkout-staging.xendit.co/web/{inv_id}",
            status="PENDING",
        )

    def get_invoice(self, invoice_id: str) -> GatewayInvoiceStatus:
        return GatewayInvoiceStatus(
            invoice_id=invoice_id,
            external_id=invoice_id,
            status=self.next_status,
            paid_amount=self.next_paid_amount,
            payment_method="EWALLET" if self.next_status == "PAID" else None,
        )


def test_payment_service_method_switch_expired_failed_and_underpaid(tmp_path: Path):
    engine = create_db_engine(f"sqlite:///{tmp_path / 'xendit_p1.db'}")
    create_all_tables_for_tests(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    gw = _MethodAwareMockGateway()

    with SessionLocal() as db:
        cust = User(
            firebase_uid="xnd-p1-cust",
            email="cust.xnd@example.com",
            username="xnd_p1_cust",
            first_name="Ana",
            last_name="Cruz",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        vend_user = User(
            firebase_uid="xnd-p1-vend",
            email="vend.xnd@example.com",
            username="xnd_p1_vend",
            first_name="Ben",
            last_name="Lim",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        db.add_all([cust, vend_user])
        db.flush()
        db.add(
            CustomerProfile(
                user_id=cust.id,
                display_name=cust.full_name,
                verification_status=VerificationStatus.APPROVED,
            )
        )
        vendor = VendorProfile(
            user_id=vend_user.id,
            business_name="Catering Co",
            business_entity_type="Sole Proprietorship",
            operating_address="Davao City",
            service_coverage="Davao City",
            is_active=True,
        )
        db.add(vendor)
        db.flush()
        cat = ServiceCategory(name="Catering", slug="catering-xnd")
        db.add(cat)
        db.flush()
        svc = Service(
            vendor_id=vendor.id,
            category_id=cat.id,
            name="Buffet",
            description="Buffet",
            specialty="Buffet",
            pricing_method=PricingMethod.FIXED,
            starting_price=Decimal("10000.00"),
            status=ServiceStatus.ACTIVE,
            service_coverage="Davao City",
        )
        db.add(svc)
        db.flush()
        ev = Event(
            owner_id=cust.id,
            event_name="Birthday",
            event_type=EventType.BIRTHDAY,
            event_date=date.today() + timedelta(days=20),
            expected_attendees=50,
        )
        db.add(ev)
        db.flush()
        booking = Booking(
            booking_reference="HB-XND-01",
            booking_type=BookingType.DIRECT,
            customer_id=cust.id,
            vendor_id=vendor.id,
            service_id=svc.id,
            event_id=ev.id,
            service_date=ev.event_date,
            agreed_amount=Decimal("10000.00"),
            booking_status=BookingStatus.AWAITING_PAYMENT,
            payment_status=PaymentStatus.PENDING,
        )
        db.add(booking)
        db.commit()

        svc_layer = PaymentService(db, gateway=gw)
        # Same method reuses pending invoice
        s1 = svc_layer.initiate_booking_payment(
            cust,
            booking.id,
            PaymentInitiateRequest(payment_method=PaymentMethodType.XENDIT_QRPH),
        )
        s2 = svc_layer.initiate_booking_payment(
            cust,
            booking.id,
            PaymentInitiateRequest(payment_method=PaymentMethodType.XENDIT_QRPH),
        )
        assert s1.payment_id == s2.payment_id

        # Switching payment method cancels superseded pending invoice and creates a new one
        s3 = svc_layer.initiate_booking_payment(
            cust,
            booking.id,
            PaymentInitiateRequest(payment_method=PaymentMethodType.XENDIT_EWALLET),
        )
        assert s3.payment_id != s1.payment_id
        p1_row = db.scalar(select(Payment).where(Payment.id == s1.payment_id))
        assert p1_row is not None and p1_row.status == PaymentStatus.CANCELLED

        # Expired status maps to CANCELLED
        gw.next_status = "EXPIRED"
        exp = svc_layer.verify_payment_status(cust, s3.payment_id)
        assert exp.status == PaymentStatus.CANCELLED

        # New attempt -> underpaid raises ConflictError; full PAID creates single Payout
        s4 = svc_layer.initiate_booking_payment(
            cust,
            booking.id,
            PaymentInitiateRequest(payment_method=PaymentMethodType.XENDIT_CARD),
        )
        gw.next_status = "PAID"
        gw.next_paid_amount = Decimal("5000.00")
        with pytest.raises(ConflictError, match="less than"):
            svc_layer.verify_payment_status(cust, s4.payment_id)

        gw.next_paid_amount = Decimal("10000.00")
        paid = svc_layer.verify_payment_status(cust, s4.payment_id)
        assert paid.status == PaymentStatus.PAID

        # Duplicate webhook does not create duplicate Payout
        dup = svc_layer.process_xendit_webhook(
            callback_token="valid-token",
            payload={"id": s4.gateway_transaction_reference, "status": "PAID"},
            header_event_id="evt-dup-1",
        )
        assert dup.status == "processed"
        payouts = db.scalars(select(Payout)).all()
        assert len(payouts) == 1
    engine.dispose()
