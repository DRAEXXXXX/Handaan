from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi import Header, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.api.dependencies import verify_firebase_bearer_token
from app.database.connection import create_db_engine
from app.database.init_db import create_all_tables_for_tests
from app.database.session import get_db
from app.models.base import (
    AccountStatus,
    AdminRoleType,
    AdminStatus,
    BookingStatus,
    BookingType,
    EventType,
    PaymentStatus,
    PayoutStatus,
    PricingMethod,
    RefundStatus,
    ServiceStatus,
    VerificationStatus,
)
from app.models.bookings import Booking
from app.models.events import Event
from app.models.identity import Administrator, CustomerProfile, Role, User
from app.models.marketplace import Service, ServiceCategory
from app.models.transactions import Payout
from app.models.vendors import VendorProfile
from app.services.xendit_gateway import (
    GatewayInvoiceCreateRequest,
    GatewayInvoiceResult,
    GatewayInvoiceStatus,
    GatewayRefundCreateRequest,
    GatewayRefundResult,
    get_xendit_gateway,
)
from main import app


class Phase5E2EXenditGateway:
    """Deterministic Xendit sandbox adapter for full Phase 1-4 E2E acceptance."""

    def __init__(self) -> None:
        self.webhook_token = "phase5_xendit_cb_token"
        self.invoices: dict[str, dict] = {}
        self.refunds: list[GatewayRefundCreateRequest] = []
        self._counter = 0

    def verify_webhook_token(self, callback_token: str | None) -> bool:
        return bool(callback_token and callback_token == self.webhook_token)

    def create_invoice(self, request: GatewayInvoiceCreateRequest) -> GatewayInvoiceResult:
        self._counter += 1
        inv_id = f"inv_p5_{self._counter}"
        url = f"https://checkout-staging.xendit.co/web/{inv_id}"
        self.invoices[inv_id] = {
            "id": inv_id,
            "external_id": request.external_id,
            "status": "PENDING",
            "amount": request.amount,
            "currency": request.currency,
            "fees_paid_amount": Decimal("250.00"),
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

    def mark_paid(self, inv_id: str) -> None:
        inv = self.invoices[inv_id]
        inv["status"] = "PAID"
        inv["payment_method"] = "QR_CODE"
        inv["payment_channel"] = "QRPH"
        inv["paid_at"] = datetime.now(timezone.utc)

    def get_invoice(self, invoice_id: str) -> GatewayInvoiceStatus:
        inv = self.invoices[invoice_id]
        return GatewayInvoiceStatus(
            invoice_id=invoice_id,
            external_id=inv["external_id"],
            status=inv["status"],
            paid_amount=inv["amount"] if inv["status"] == "PAID" else None,
            fees_paid_amount=inv["fees_paid_amount"] if inv["status"] == "PAID" else None,
            payment_method=inv["payment_method"],
            payment_channel=inv["payment_channel"],
            currency=inv["currency"],
            paid_at=inv["paid_at"],
            raw_payload=dict(inv),
        )

    def create_refund(self, request: GatewayRefundCreateRequest) -> GatewayRefundResult:
        self.refunds.append(request)
        return GatewayRefundResult(
            refund_id=f"rfd_p5_{len(self.refunds)}",
            reference_id=request.reference_id,
            status="SUCCEEDED",
            amount=request.amount,
            currency=request.currency,
        )

    def get_refund(self, refund_id: str) -> GatewayRefundResult:
        return GatewayRefundResult(
            refund_id=refund_id,
            reference_id="REF-P5",
            status="SUCCEEDED",
        )


@pytest.fixture()
def e2e_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "phase5_e2e_acceptance.db"
    engine = create_db_engine(f"sqlite:///{db_file}")
    create_all_tables_for_tests(engine)
    SessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    gateway = Phase5E2EXenditGateway()

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    def override_bearer(authorization: str | None = Header(default=None)):
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing bearer token")
        return authorization.removeprefix("Bearer ").strip()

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
            email="super@handaan.test",
            username="super_p5",
            first_name="Super",
            last_name="Admin",
            email_verified=True,
            account_status=AccountStatus.ACTIVE,
        )
        sys_user = User(
            firebase_uid="sys-admin-uid",
            email="sys@handaan.test",
            username="sys_p5",
            first_name="System",
            last_name="Admin",
            email_verified=True,
            account_status=AccountStatus.ACTIVE,
        )
        cust_user = User(
            firebase_uid="cust-uid-1",
            email="cust@handaan.test",
            username="cust_p5",
            first_name="Maria",
            last_name="Santos",
            email_verified=True,
            account_status=AccountStatus.ACTIVE,
        )
        vendor_user = User(
            firebase_uid="vendor-uid-1",
            email="vendor@handaan.test",
            username="vendor_p5",
            first_name="Davao",
            last_name="Caterer",
            email_verified=True,
            account_status=AccountStatus.ACTIVE,
        )
        db.add_all([super_role, sys_role, super_user, sys_user, cust_user, vendor_user])
        db.flush()

        db.add_all(
            [
                Administrator(
                    user_id=super_user.id,
                    role_id=super_role.id,
                    admin_role=AdminRoleType.SUPER_ADMIN,
                    status=AdminStatus.ACTIVE,
                ),
                Administrator(
                    user_id=sys_user.id,
                    role_id=sys_role.id,
                    admin_role=AdminRoleType.SYSTEM_ADMIN,
                    status=AdminStatus.ACTIVE,
                ),
                CustomerProfile(
                    user_id=cust_user.id,
                    display_name="Maria Santos",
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

        cat = ServiceCategory(name="Catering", slug="catering-p5", description="Catering")
        db.add(cat)
        db.flush()
        svc = Service(
            vendor_id=vendor.id,
            category_id=cat.id,
            name="Grand Fiesta Buffet",
            description="Full event buffet",
            specialty="Filipino Buffet",
            starting_price=Decimal("20000.00"),
            pricing_method=PricingMethod.FIXED,
            service_coverage="Davao City",
            status=ServiceStatus.ACTIVE,
        )
        db.add(svc)
        db.flush()
        evt = Event(
            owner_id=cust_user.id,
            event_name="Santos Wedding",
            event_type=EventType.WEDDING,
            event_date=date(2027, 6, 20),
            expected_attendees=100,
        )
        db.add(evt)
        db.flush()

        b1 = Booking(
            booking_reference="BK-P5-1",
            booking_type=BookingType.DIRECT,
            customer_id=cust_user.id,
            vendor_id=vendor.id,
            service_id=svc.id,
            event_id=evt.id,
            service_date=date(2027, 6, 20),
            agreed_amount=Decimal("20000.00"),
            currency="PHP",
            payment_status=PaymentStatus.PENDING,
            booking_status=BookingStatus.AWAITING_PAYMENT,
        )
        b2 = Booking(
            booking_reference="BK-P5-2",
            booking_type=BookingType.DIRECT,
            customer_id=cust_user.id,
            vendor_id=vendor.id,
            service_id=svc.id,
            event_id=evt.id,
            service_date=date(2027, 6, 21),
            agreed_amount=Decimal("10000.00"),
            currency="PHP",
            payment_status=PaymentStatus.PENDING,
            booking_status=BookingStatus.AWAITING_PAYMENT,
        )
        db.add_all([b1, b2])
        db.commit()
        ids = {"b1": str(b1.id), "b2": str(b2.id), "vendor_id": str(vendor.id)}

    with TestClient(app) as client:
        yield client, SessionLocal, gateway, ids

    app.dependency_overrides.clear()
    engine.dispose()


def test_full_cross_phase_payment_lifecycle_and_rbac_matrix(e2e_env) -> None:
    client, SessionLocal, gateway, ids = e2e_env

    # --- Workflow A: Customer initiates payment for B1 + pending invoice reuse ---
    p1 = client.post(
        f"/api/bookings/{ids['b1']}/payments/xendit",
        headers={"Authorization": "Bearer cust-uid-1"},
        json={"payment_method": "xendit_qrph"},
    )
    assert p1.status_code == 201, p1.text
    p1_data = p1.json()
    inv1 = p1_data["gateway_transaction_reference"]
    assert p1_data["checkout_url"].startswith("https://checkout-staging.xendit.co/")

    p1_reuse = client.post(
        f"/api/bookings/{ids['b1']}/payments/xendit",
        headers={"Authorization": "Bearer cust-uid-1"},
        json={"payment_method": "xendit_qrph"},
    )
    assert p1_reuse.status_code == 201
    assert p1_reuse.json()["payment_id"] == p1_data["payment_id"]

    # --- Workflow B: Xendit Webhook (invalid auth, unknown invoice, valid settlement, duplicate) ---
    bad_wh = client.post(
        "/api/webhooks/xendit",
        headers={"x-callback-token": "wrong_token"},
        json={"id": "evt_bad", "external_id": p1_data["payment_reference"], "status": "PAID"},
    )
    assert bad_wh.status_code in {401, 403}

    unknown_wh = client.post(
        "/api/webhooks/xendit",
        headers={"x-callback-token": gateway.webhook_token},
        json={"id": "evt_unk", "external_id": "PAY-NONEXISTENT", "status": "PAID"},
    )
    assert unknown_wh.status_code in {200, 404}

    gateway.mark_paid(inv1)
    ok_wh = client.post(
        "/api/webhooks/xendit",
        headers={"x-callback-token": gateway.webhook_token, "webhook-id": "wh_p5_1"},
        json={
            "id": inv1,
            "external_id": p1_data["payment_reference"],
            "status": "PAID",
        },
    )
    assert ok_wh.status_code == 200, ok_wh.text

    # Duplicate webhook delivery does not duplicate payouts
    dup_wh = client.post(
        "/api/webhooks/xendit",
        headers={"x-callback-token": gateway.webhook_token, "webhook-id": "wh_p5_1"},
        json={
            "id": inv1,
            "external_id": p1_data["payment_reference"],
            "status": "PAID",
        },
    )
    assert dup_wh.status_code == 200

    # --- Workflow C: Exactly 1 pending payout created for B1 (20,000 - 2,000 = 18,000) ---
    v_sum = client.get(
        "/api/vendor/payouts/summary",
        headers={"Authorization": "Bearer vendor-uid-1"},
    )
    assert v_sum.status_code == 200
    assert Decimal(v_sum.json()["total_gross_earnings"]) == Decimal("20000.00")
    assert Decimal(v_sum.json()["total_platform_commission"]) == Decimal("2000.00")
    assert Decimal(v_sum.json()["total_net_earnings"]) == Decimal("18000.00")
    assert Decimal(v_sum.json()["pending_payout_amount"]) == Decimal("18000.00")
    assert v_sum.json()["payout_count"] == 1

    # --- Settle B2 via server-side verify so we have 1 refunded (B1) and 1 manually paid (B2) ---
    p2 = client.post(
        f"/api/bookings/{ids['b2']}/payments/xendit",
        headers={"Authorization": "Bearer cust-uid-1"},
        json={"payment_method": "xendit_qrph"},
    )
    assert p2.status_code == 201
    p2_data = p2.json()
    gateway.mark_paid(p2_data["gateway_transaction_reference"])
    ver2 = client.post(
        f"/api/payments/{p2_data['payment_id']}/verify",
        headers={"Authorization": "Bearer cust-uid-1"},
    )
    assert ver2.status_code == 200
    assert ver2.json()["status"] == "paid"

    # --- Workflow D: Super Admin manually completes payout for B2 ---
    payouts_resp = client.get(
        "/api/super-admin/payouts?payoutStatus=pending",
        headers={"Authorization": "Bearer super-admin-uid"},
    )
    assert payouts_resp.status_code == 200
    b2_payout = next(
        p for p in payouts_resp.json()["items"] if p["bookingReference"] == "BK-P5-2"
    )
    comp_resp = client.post(
        f"/api/super-admin/payouts/{b2_payout['id']}/complete",
        headers={"Authorization": "Bearer super-admin-uid"},
        json={
            "payoutReference": "GCASH-P5-002",
            "disbursedAt": "2026-12-14T03:00:00Z",
            "adminNotes": "Manual GCash disbursement verified.",
            "confirmed": True,
        },
    )
    assert comp_resp.status_code == 200
    assert comp_resp.json()["status"] == "paid"

    # --- Workflow E: Customer requests refund for B1 -> Super Admin approves -> Xendit refund ---
    ref_req = client.post(
        f"/api/bookings/{ids['b1']}/refund-requests",
        headers={"Authorization": "Bearer cust-uid-1"},
        json={"reason": "Customer requested cancellation for B1."},
    )
    assert ref_req.status_code == 201
    ref_id = ref_req.json()["id"]

    ref_dec = client.post(
        f"/api/super-admin/refunds/{ref_id}/decision",
        headers={"Authorization": "Bearer super-admin-uid"},
        json={"approve": True, "decisionReason": "Approved full refund for B1."},
    )
    assert ref_dec.status_code == 200
    assert ref_dec.json()["status"] == "completed"
    assert ref_dec.json()["payoutStatus"] == "cancelled"

    # --- Workflow F: Financial Overview reconciles B2 (paid, 10k) and excludes B1 (refunded, 20k) ---
    fin = client.get(
        "/api/super-admin/financial-overview",
        headers={"Authorization": "Bearer super-admin-uid"},
    )
    assert fin.status_code == 200
    fin_data = fin.json()
    assert Decimal(fin_data["totalGrossPaymentVolume"]) == Decimal("10000.00")
    assert Decimal(fin_data["totalPlatformCommissionsEarned"]) == Decimal("1000.00")
    assert Decimal(fin_data["totalNetVendorEarnings"]) == Decimal("9000.00")
    assert Decimal(fin_data["totalCompletedRefunds"]) == Decimal("20000.00")
    assert Decimal(fin_data["totalCompletedPayouts"]) == Decimal("9000.00")
    assert Decimal(fin_data["totalCancelledPayouts"]) == Decimal("18000.00")

    # --- RBAC Regression Matrix ---
    # Vendor, System Admin cannot view customer transactions; Customer, Vendor, System Admin cannot view Super Admin endpoints
    for token in ("vendor-uid-1", "sys-admin-uid"):
        assert (
            client.post(
                f"/api/bookings/{ids['b1']}/payments/xendit",
                headers={"Authorization": f"Bearer {token}"},
                json={"payment_method": "xendit_qrph"},
            ).status_code
            == 403
        )
    for token in ("cust-uid-1", "vendor-uid-1", "sys-admin-uid"):
        assert (
            client.get(
                "/api/super-admin/financial-overview",
                headers={"Authorization": f"Bearer {token}"},
            ).status_code
            == 403
        )
        assert (
            client.get(
                "/api/super-admin/financial-overview/export.csv",
                headers={"Authorization": f"Bearer {token}"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/super-admin/refunds/{ref_id}/decision",
                headers={"Authorization": f"Bearer {token}"},
                json={"approve": True, "decisionReason": "Unauthorized"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/super-admin/payouts/{b2_payout['id']}/complete",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "payoutReference": "UNAUTH",
                    "disbursedAt": "2026-12-14T03:00:00Z",
                    "adminNotes": "Unauthorized",
                    "confirmed": True,
                },
            ).status_code
            == 403
        )

    # Confirm DB has exactly 2 payouts total (1 cancelled, 1 paid)
    with SessionLocal() as db:
        all_payouts = db.scalars(select(Payout)).all()
        assert len(all_payouts) == 2
        statuses = {p.status for p in all_payouts}
        assert statuses == {PayoutStatus.CANCELLED, PayoutStatus.PAID}


def test_cancelled_booking_cannot_initiate_payment_and_creates_no_records(
    e2e_env,
) -> None:
    client, SessionLocal, _, ids = e2e_env

    # Cancel booking B1 before any payment
    cancel_resp = client.post(
        f"/api/bookings/{ids['b1']}/cancel",
        headers={"Authorization": "Bearer cust-uid-1"},
        json={"reason": "Customer cancelled before payment."},
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["booking_status"] == "cancelled"

    # Attempt to initiate Xendit payment on cancelled booking -> 409 Conflict
    pay_resp = client.post(
        f"/api/bookings/{ids['b1']}/payments/xendit",
        headers={"Authorization": "Bearer cust-uid-1"},
        json={"payment_method": "xendit_qrph"},
    )
    assert pay_resp.status_code == 409
    assert "Cancelled bookings cannot initiate payment." in pay_resp.json()["detail"]

    with SessionLocal() as db:
        from app.models.transactions import Payment, Transaction

        assert db.scalars(select(Payment)).all() == []
        assert db.scalars(select(Transaction)).all() == []
