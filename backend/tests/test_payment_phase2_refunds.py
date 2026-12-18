from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select
from sqlalchemy.orm import sessionmaker

from app.api.dependencies import verify_firebase_bearer_token
from app.core.config import BACKEND_ROOT
from app.database.connection import create_db_engine
from app.database.init_db import create_all_tables_for_tests
from app.database.session import get_db
from app.models.base import (
    AccountStatus,
    AdminRoleType,
    AdminStatus,
    AuditActionType,
    BookingStatus,
    BookingType,
    EventType,
    PaymentMethodType,
    PaymentStatus,
    PayoutStatus,
    PricingMethod,
    RefundStatus,
    ServiceStatus,
    TransactionType,
    VerificationStatus,
)
from app.models.bookings import Booking, BookingStatusHistory
from app.models.communications import Notification
from app.models.events import Event
from app.models.identity import (
    Administrator,
    AuditTrail,
    CustomerProfile,
    Role,
    User,
)
from app.models.marketplace import Service, ServiceCategory
from app.models.transactions import Payment, Payout, PlatformFee, Refund, Transaction
from app.models.vendors import VendorProfile
from app.services.errors import ProviderError
from app.services.xendit_gateway import (
    GatewayInvoiceCreateRequest,
    GatewayInvoiceResult,
    GatewayInvoiceStatus,
    GatewayRefundCreateRequest,
    GatewayRefundResult,
    get_xendit_gateway,
)
from main import app


class FakeRefundXenditGateway:
    """Deterministic Xendit gateway adapter supporting invoices and refunds."""

    def __init__(self) -> None:
        self.refund_calls: list[GatewayRefundCreateRequest] = []
        self.next_refund_error: ProviderError | None = None
        self.next_refund_status: str = "SUCCEEDED"
        self.next_failure_code: str | None = None

    def verify_webhook_token(self, callback_token: str | None) -> bool:
        return callback_token == "test_token"

    def create_invoice(self, request: GatewayInvoiceCreateRequest) -> GatewayInvoiceResult:
        return GatewayInvoiceResult(
            invoice_id="inv_test_1",
            invoice_url="https://checkout-staging.xendit.co/web/inv_test_1",
            external_id=request.external_id,
            status="PENDING",
        )

    def get_invoice(self, invoice_id: str) -> GatewayInvoiceStatus:
        return GatewayInvoiceStatus(
            invoice_id=invoice_id,
            external_id="PAY-TEST",
            status="PAID",
        )

    def create_refund(self, request: GatewayRefundCreateRequest) -> GatewayRefundResult:
        self.refund_calls.append(request)
        if self.next_refund_error is not None:
            raise self.next_refund_error
        return GatewayRefundResult(
            refund_id=f"rfd_xnd_{len(self.refund_calls)}",
            reference_id=request.reference_id,
            status=self.next_refund_status,
            amount=request.amount,
            currency=request.currency,
            failure_code=self.next_failure_code,
            raw_payload={"id": f"rfd_xnd_{len(self.refund_calls)}", "status": self.next_refund_status},
        )

    def get_refund(self, refund_id: str) -> GatewayRefundResult:
        return GatewayRefundResult(
            refund_id=refund_id,
            reference_id="REF-TEST",
            status=self.next_refund_status,
        )


@pytest.fixture()
def refund_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "refund_phase2_test.db"
    engine = create_db_engine(f"sqlite:///{db_file}")
    create_all_tables_for_tests(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    gateway = FakeRefundXenditGateway()

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    def override_verify_token(authorization: str | None = None):
        raise AssertionError("Should be overridden per-test via header")

    from fastapi import Header

    def override_bearer(authorization: str | None = Header(default=None)):
        if not authorization or not authorization.startswith("Bearer "):
            from fastapi import HTTPException

            raise HTTPException(status_code=401, detail="Missing bearer token")
        token = authorization.removeprefix("Bearer ").strip()
        return token

    monkeypatch.setattr(
        "app.api.super_admin.fb_auth.verify_id_token",
        lambda token: {"uid": token},
    )
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[verify_firebase_bearer_token] = override_bearer
    app.dependency_overrides[get_xendit_gateway] = lambda: gateway

    with SessionLocal() as db:
        super_role = Role(name="super_admin", display_name="Super Admin")
        sys_role = Role(name="system_admin", display_name="System Admin")
        super_user = User(
            firebase_uid="super-admin-uid",
            email="superadmin@handaan.test",
            username="superadmin_test",
            first_name="Super",
            last_name="Admin",
            email_verified=True,
            account_status=AccountStatus.ACTIVE,
        )
        sys_user = User(
            firebase_uid="sys-admin-uid",
            email="sysadmin@handaan.test",
            username="sysadmin_test",
            first_name="System",
            last_name="Admin",
            email_verified=True,
            account_status=AccountStatus.ACTIVE,
        )
        db.add_all([super_role, sys_role, super_user, sys_user])
        db.flush()

        super_admin = Administrator(
            user_id=super_user.id,
            role_id=super_role.id,
            admin_role=AdminRoleType.SUPER_ADMIN,
            status=AdminStatus.ACTIVE,
        )
        system_admin = Administrator(
            user_id=sys_user.id,
            role_id=sys_role.id,
            admin_role=AdminRoleType.SYSTEM_ADMIN,
            status=AdminStatus.ACTIVE,
        )
        customer_user = User(
            firebase_uid="cust-uid-1",
            email="customer1@handaan.test",
            username="cust_1",
            first_name="Maria",
            last_name="Santos",
            email_verified=True,
            account_status=AccountStatus.ACTIVE,
        )
        other_customer = User(
            firebase_uid="cust-uid-2",
            email="customer2@handaan.test",
            username="cust_2",
            first_name="Jose",
            last_name="Reyes",
            email_verified=True,
            account_status=AccountStatus.ACTIVE,
        )
        vendor_user = User(
            firebase_uid="vendor-uid-1",
            email="vendor1@handaan.test",
            username="vendor_1",
            first_name="Davao",
            last_name="Caterer",
            email_verified=True,
            account_status=AccountStatus.ACTIVE,
        )
        db.add_all([super_admin, system_admin, customer_user, other_customer, vendor_user])
        db.flush()

        db.add_all(
            [
                CustomerProfile(
                    user_id=customer_user.id,
                    display_name="Maria Santos",
                    verification_status=VerificationStatus.APPROVED,
                ),
                CustomerProfile(
                    user_id=other_customer.id,
                    display_name="Jose Reyes",
                    verification_status=VerificationStatus.APPROVED,
                ),
            ]
        )
        vendor = VendorProfile(
            user_id=vendor_user.id,
            business_name="Davao Feast Catering",
            business_entity_type="Sole Proprietorship",
            operating_address="123 Roxas Ave, Davao City",
            service_coverage="Davao City",
        )
        db.add(vendor)
        db.flush()

        category = ServiceCategory(
            name="Catering",
            slug="catering",
            description="Event catering",
        )
        db.add(category)
        db.flush()

        service = Service(
            vendor_id=vendor.id,
            category_id=category.id,
            name="Grand Fiesta Buffet",
            description="Full event buffet service",
            specialty="Filipino Buffet",
            starting_price=Decimal("25000.00"),
            pricing_method=PricingMethod.FIXED,
            service_coverage="Davao City",
            status=ServiceStatus.ACTIVE,
        )
        db.add(service)
        db.flush()

        event = Event(
            owner_id=customer_user.id,
            event_name="Santos Wedding",
            event_type=EventType.WEDDING,
            event_date=date(2027, 3, 20),
            expected_attendees=100,
        )
        db.add(event)
        db.flush()

        paid_booking = Booking(
            booking_reference="BK-PAID-001",
            booking_type=BookingType.DIRECT,
            customer_id=customer_user.id,
            vendor_id=vendor.id,
            service_id=service.id,
            event_id=event.id,
            service_date=date(2027, 3, 20),
            agreed_amount=Decimal("25000.00"),
            currency="PHP",
            payment_status=PaymentStatus.PAID,
            booking_status=BookingStatus.CONFIRMED,
        )
        unpaid_booking = Booking(
            booking_reference="BK-UNPAID-002",
            booking_type=BookingType.DIRECT,
            customer_id=customer_user.id,
            vendor_id=vendor.id,
            service_id=service.id,
            event_id=event.id,
            service_date=date(2027, 4, 10),
            agreed_amount=Decimal("15000.00"),
            currency="PHP",
            payment_status=PaymentStatus.PENDING,
            booking_status=BookingStatus.AWAITING_PAYMENT,
        )
        completed_booking = Booking(
            booking_reference="BK-DONE-003",
            booking_type=BookingType.DIRECT,
            customer_id=customer_user.id,
            vendor_id=vendor.id,
            service_id=service.id,
            event_id=event.id,
            service_date=date(2027, 1, 5),
            agreed_amount=Decimal("10000.00"),
            currency="PHP",
            payment_status=PaymentStatus.PAID,
            booking_status=BookingStatus.COMPLETED,
        )
        db.add_all([paid_booking, unpaid_booking, completed_booking])
        db.flush()

        tx = Transaction(
            booking_id=paid_booking.id,
            customer_id=customer_user.id,
            vendor_id=vendor.id,
            transaction_reference="TX-PAID-001",
            transaction_type=TransactionType.BOOKING_PAYMENT,
            gross_amount=Decimal("25000.00"),
            platform_fee_amount=Decimal("2500.00"),
            vendor_payable_amount=Decimal("22500.00"),
            currency="PHP",
            payment_status=PaymentStatus.PAID,
            financial_snapshot={"fee_rate_percent": "10.00", "invoice_id": "inv_xnd_001"},
        )
        db.add(tx)
        db.flush()

        db.add(
            PlatformFee(
                transaction_id=tx.id,
                fee_rate_percent=Decimal("10.00"),
                fee_amount=Decimal("2500.00"),
                currency="PHP",
            )
        )
        payment = Payment(
            transaction_id=tx.id,
            booking_id=paid_booking.id,
            payment_reference="PAY-001",
            payment_method=PaymentMethodType.XENDIT_QRPH,
            gateway_name="Xendit",
            gateway_transaction_reference="inv_xnd_001",
            amount=Decimal("25000.00"),
            currency="PHP",
            status=PaymentStatus.PAID,
            paid_at=datetime.now(timezone.utc),
        )
        payout = Payout(
            vendor_id=vendor.id,
            transaction_id=tx.id,
            payout_reference="PO-001",
            amount=Decimal("22500.00"),
            currency="PHP",
            status=PayoutStatus.PENDING,
        )
        db.add_all([payment, payout])
        db.commit()

        seed_ids = {
            "paid_booking_id": str(paid_booking.id),
            "unpaid_booking_id": str(unpaid_booking.id),
            "completed_booking_id": str(completed_booking.id),
            "payment_id": str(payment.id),
            "transaction_id": str(tx.id),
            "payout_id": str(payout.id),
            "customer_id": str(customer_user.id),
            "vendor_user_id": str(vendor_user.id),
        }

    with TestClient(app) as client:
        yield client, SessionLocal, gateway, seed_ids

    app.dependency_overrides.clear()
    engine.dispose()


def test_customer_refund_request_and_super_admin_approve_workflow(refund_env) -> None:
    client, SessionLocal, gateway, ids = refund_env

    # 1. Customer submits refund request on paid booking
    resp = client.post(
        f"/api/bookings/{ids['paid_booking_id']}/refund-requests",
        headers={"Authorization": "Bearer cust-uid-1"},
        json={"reason": "Venue rescheduled due to typhoon."},
    )
    assert resp.status_code == 201, resp.text
    refund_data = resp.json()
    assert refund_data["status"] == "requested"
    assert Decimal(refund_data["amount"]) == Decimal("25000.00")
    refund_id = refund_data["id"]

    # 2. Duplicate active refund request is rejected
    dup_resp = client.post(
        f"/api/bookings/{ids['paid_booking_id']}/refund-requests",
        headers={"Authorization": "Bearer cust-uid-1"},
        json={"reason": "Trying to submit a duplicate refund."},
    )
    assert dup_resp.status_code == 409

    # 3. Customer can list their refund requests
    my_resp = client.get(
        "/api/refunds/my",
        headers={"Authorization": "Bearer cust-uid-1"},
    )
    assert my_resp.status_code == 200
    assert len(my_resp.json()) == 1
    assert my_resp.json()[0]["id"] == refund_id

    # 4. Super Admin lists pending refund requests
    list_resp = client.get(
        "/api/super-admin/refunds",
        headers={"Authorization": "Bearer super-admin-uid"},
    )
    assert list_resp.status_code == 200, list_resp.text
    list_data = list_resp.json()
    assert list_data["total"] == 1
    assert list_data["pendingCount"] == 1
    assert list_data["items"][0]["id"] == refund_id

    # 5. Super Admin approves refund -> triggers Xendit & updates all records
    dec_resp = client.post(
        f"/api/super-admin/refunds/{refund_id}/decision",
        headers={"Authorization": "Bearer super-admin-uid"},
        json={
            "approve": True,
            "decisionReason": "Verified force majeure event; approved full refund.",
        },
    )
    assert dec_resp.status_code == 200, dec_resp.text
    dec_data = dec_resp.json()
    assert dec_data["status"] == "completed"
    assert dec_data["gatewayRefundReference"] == "rfd_xnd_1"
    assert dec_data["payoutStatus"] == "cancelled"
    assert len(gateway.refund_calls) == 1
    assert gateway.refund_calls[0].invoice_id == "inv_xnd_001"

    # 6. Duplicate decision on completed refund is blocked
    redecide_resp = client.post(
        f"/api/super-admin/refunds/{refund_id}/decision",
        headers={"Authorization": "Bearer super-admin-uid"},
        json={"approve": True, "decisionReason": "Second attempt"},
    )
    assert redecide_resp.status_code == 409

    # 7. Verify SQL state, booking status history, payout cancellation, audit trail, notifications
    with SessionLocal() as db:
        booking = db.get(Booking, uuid.UUID(ids["paid_booking_id"]))
        assert booking is not None
        assert booking.payment_status == PaymentStatus.REFUNDED
        assert booking.booking_status == BookingStatus.CANCELLED

        payment = db.get(Payment, uuid.UUID(ids["payment_id"]))
        assert payment is not None
        assert payment.status == PaymentStatus.REFUNDED

        tx = db.get(Transaction, uuid.UUID(ids["transaction_id"]))
        assert tx is not None
        assert tx.payment_status == PaymentStatus.REFUNDED

        payout = db.get(Payout, uuid.UUID(ids["payout_id"]))
        assert payout is not None
        assert payout.status == PayoutStatus.CANCELLED

        history = db.scalars(
            select(BookingStatusHistory).where(
                BookingStatusHistory.booking_id == booking.id
            )
        ).all()
        assert any(h.new_status == BookingStatus.CANCELLED for h in history)

        audits = db.scalars(
            select(AuditTrail).where(
                AuditTrail.action_type == AuditActionType.REFUND_MANAGEMENT
            )
        ).all()
        assert len(audits) >= 2

        cust_notifs = db.scalars(
            select(Notification).where(
                Notification.user_id == uuid.UUID(ids["customer_id"])
            )
        ).all()
        assert any("Refund Approved" in n.title for n in cust_notifs)


def test_refund_eligibility_and_rbac_boundaries(refund_env) -> None:
    client, _, _, ids = refund_env

    # Unpaid booking rejected
    unpaid_resp = client.post(
        f"/api/bookings/{ids['unpaid_booking_id']}/refund-requests",
        headers={"Authorization": "Bearer cust-uid-1"},
        json={"reason": "Want refund on unpaid booking."},
    )
    assert unpaid_resp.status_code == 409

    # Completed booking rejected
    done_resp = client.post(
        f"/api/bookings/{ids['completed_booking_id']}/refund-requests",
        headers={"Authorization": "Bearer cust-uid-1"},
        json={"reason": "Service was already completed."},
    )
    assert done_resp.status_code == 409

    # Non-owner customer rejected
    other_resp = client.post(
        f"/api/bookings/{ids['paid_booking_id']}/refund-requests",
        headers={"Authorization": "Bearer cust-uid-2"},
        json={"reason": "Unauthorized customer attempt."},
    )
    assert other_resp.status_code == 403

    # RBAC: Customer, Vendor, System Admin cannot access Super Admin refund endpoints
    for token in ("cust-uid-1", "vendor-uid-1", "sys-admin-uid"):
        r = client.get(
            "/api/super-admin/refunds",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 403


def test_super_admin_reject_refund_preserves_paid_booking(refund_env) -> None:
    client, SessionLocal, gateway, ids = refund_env

    req = client.post(
        f"/api/bookings/{ids['paid_booking_id']}/refund-requests",
        headers={"Authorization": "Bearer cust-uid-1"},
        json={"reason": "Changed my mind about the date."},
    )
    assert req.status_code == 201
    refund_id = req.json()["id"]

    dec = client.post(
        f"/api/super-admin/refunds/{refund_id}/decision",
        headers={"Authorization": "Bearer super-admin-uid"},
        json={
            "approve": False,
            "decisionReason": "Outside cancellation policy window.",
        },
    )
    assert dec.status_code == 200
    assert dec.json()["status"] == "rejected"
    assert dec.json()["decisionReason"] == "Outside cancellation policy window."
    assert len(gateway.refund_calls) == 0

    with SessionLocal() as db:
        booking = db.get(Booking, uuid.UUID(ids["paid_booking_id"]))
        assert booking is not None
        assert booking.payment_status == PaymentStatus.PAID
        assert booking.booking_status == BookingStatus.CONFIRMED


def test_xendit_gateway_failure_marks_refund_failed_without_false_refund(refund_env) -> None:
    client, SessionLocal, gateway, ids = refund_env
    gateway.next_refund_error = ProviderError(
        "Xendit API rejected the request (400): CHANNEL_UNSUPPORTED_REFUND"
    )

    req = client.post(
        f"/api/bookings/{ids['paid_booking_id']}/refund-requests",
        headers={"Authorization": "Bearer cust-uid-1"},
        json={"reason": "Need to cancel paid booking."},
    )
    assert req.status_code == 201
    refund_id = req.json()["id"]

    dec = client.post(
        f"/api/super-admin/refunds/{refund_id}/decision",
        headers={"Authorization": "Bearer super-admin-uid"},
        json={"approve": True, "decisionReason": "Approving refund attempt."},
    )
    assert dec.status_code == 200
    data = dec.json()
    assert data["status"] == "failed"
    assert "CHANNEL_UNSUPPORTED_REFUND" in (data["failureReason"] or "")

    with SessionLocal() as db:
        booking = db.get(Booking, uuid.UUID(ids["paid_booking_id"]))
        assert booking is not None
        assert booking.payment_status == PaymentStatus.PAID
        assert booking.booking_status == BookingStatus.CONFIRMED
        payout = db.get(Payout, uuid.UUID(ids["payout_id"]))
        assert payout is not None
        assert payout.status == PayoutStatus.PENDING


def test_already_disbursed_payout_adds_manual_adjustment_note(refund_env) -> None:
    client, SessionLocal, _, ids = refund_env

    with SessionLocal() as db:
        payout = db.get(Payout, uuid.UUID(ids["payout_id"]))
        assert payout is not None
        payout.status = PayoutStatus.PAID
        db.commit()

    req = client.post(
        f"/api/bookings/{ids['paid_booking_id']}/refund-requests",
        headers={"Authorization": "Bearer cust-uid-1"},
        json={"reason": "Event cancelled after payout."},
    )
    assert req.status_code == 201
    refund_id = req.json()["id"]

    dec = client.post(
        f"/api/super-admin/refunds/{refund_id}/decision",
        headers={"Authorization": "Bearer super-admin-uid"},
        json={"approve": True, "decisionReason": "Approved with manual settlement note."},
    )
    assert dec.status_code == 200
    data = dec.json()
    assert data["status"] == "completed"
    assert data["payoutStatus"] == "paid"
    assert "manual settlement adjustment required" in (data["failureReason"] or "").lower()


def test_alembic_refund_migration_round_trip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_path = tmp_path / "alembic_refund_roundtrip.db"
    db_url = f"sqlite:///{db_path}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_ROOT / "app" / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(cfg, "c9e5f2a4b610")
    engine = create_db_engine(db_url)
    cols = {c["name"] for c in inspect(engine).get_columns("refunds")}
    assert {
        "gateway_refund_reference",
        "decision_reason",
        "failure_reason",
        "reviewed_by_admin_id",
    }.issubset(cols)
    engine.dispose()

    command.downgrade(cfg, "b8d4e1f3a509")
    engine = create_db_engine(db_url)
    cols_after_down = {c["name"] for c in inspect(engine).get_columns("refunds")}
    assert "gateway_refund_reference" not in cols_after_down
    assert "decision_reason" not in cols_after_down
    engine.dispose()

    command.upgrade(cfg, "c9e5f2a4b610")
    engine = create_db_engine(db_url)
    cols_after_reup = {c["name"] for c in inspect(engine).get_columns("refunds")}
    assert "gateway_refund_reference" in cols_after_reup
    engine.dispose()
