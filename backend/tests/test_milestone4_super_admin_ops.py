from __future__ import annotations

import json
import uuid
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.api.dependencies import (
    get_payment_service,
    require_super_admin,
    verify_firebase_bearer_token,
)
from app.api.super_admin import get_current_super_admin
from app.database.connection import create_db_engine
from app.database.init_db import create_all_tables_for_tests
from app.database.session import get_db
from app.models.base import (
    AuditActionType,
    AuditStatus,
    PaymentMethodType,
    PayoutStatus,
    PricingMethod,
    TicketPriority,
    TicketStatus,
)
from app.models.communications import Notification
from app.models.identity import Administrator, AuditTrail, User
from app.models.marketplace import Service
from app.models.transactions import Payout, Transaction
from app.models.vendors import VendorPayout, VendorProfile
from app.scripts.seeders.seed_all import seed_all
from app.services.payment_service import PaymentService
from app.services.xendit_gateway import (
    GatewayInvoiceCreateRequest,
    GatewayInvoiceResult,
    GatewayInvoiceStatus,
)
from main import app


class FakeXenditAdapter:
    def __init__(self) -> None:
        self.statuses: dict[str, GatewayInvoiceStatus] = {}

    def verify_webhook_token(self, callback_token: str | None) -> bool:
        return callback_token == "valid-xendit-hook"

    def create_invoice(
        self, payload: GatewayInvoiceCreateRequest
    ) -> GatewayInvoiceResult:
        invoice_id = f"xnd_m4_{uuid.uuid4().hex[:8]}"
        self.statuses[invoice_id] = GatewayInvoiceStatus(
            invoice_id=invoice_id,
            external_id=payload.external_id,
            status="PENDING",
        )
        return GatewayInvoiceResult(
            invoice_id=invoice_id,
            external_id=payload.external_id,
            invoice_url=f"https://checkout.xendit.test/{invoice_id}",
            status="PENDING",
            raw_payload={"id": invoice_id},
        )

    def get_invoice(self, invoice_id: str) -> GatewayInvoiceStatus:
        return self.statuses[invoice_id]


@pytest.fixture()
def super_admin_ops_ctx(tmp_path: Path):
    db_file = tmp_path / "m4_super_ops.db"
    eng = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    create_all_tables_for_tests(eng)
    SessionFactory = sessionmaker(bind=eng, autoflush=False, autocommit=False)

    with SessionFactory() as session:
        seed_all(session)
        # Attach a seeded VendorPayout with sensitive fields to ensure monitoring NEVER leaks them.
        vendor = session.scalar(select(VendorProfile))
        assert vendor is not None
        if vendor.approved_application is not None:
            existing_payout_cfg = session.scalar(
                select(VendorPayout).where(
                    VendorPayout.application_id == vendor.approved_application.id
                )
            )
            if existing_payout_cfg is None:
                session.add(
                    VendorPayout(
                        application_id=vendor.approved_application.id,
                        vendor_profile_id=vendor.id,
                        payout_method="Bank Transfer (UnionBank)",
                        account_holder="Top Secret Holder",
                        secure_payout_reference="SECRET_XENDIT_TOK_9999",
                        masked_account_number="****1234",
                    )
                )
            else:
                existing_payout_cfg.account_holder = "Top Secret Holder"
                existing_payout_cfg.secure_payout_reference = "SECRET_XENDIT_TOK_9999"
                existing_payout_cfg.masked_account_number = "****1234"
            vendor.approved_application.tax_identification_masked = "123-456-***"
        session.commit()

    active_uid = {"value": ""}
    gateway = FakeXenditAdapter()

    def _override_db():
        db = SessionFactory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[verify_firebase_bearer_token] = lambda: active_uid["value"]
    app.dependency_overrides[get_current_super_admin] = (
        lambda db=Depends(get_db): require_super_admin(active_uid["value"], db)
    )
    app.dependency_overrides[get_payment_service] = (
        lambda db=Depends(get_db): PaymentService(db, gateway=gateway)
    )

    with TestClient(app) as client:
        yield client, SessionFactory, gateway, active_uid

    app.dependency_overrides.clear()
    eng.dispose()


def _set_actor(SessionFactory, active_uid: dict[str, str], email: str) -> User:
    with SessionFactory() as session:
        user = session.scalar(select(User).where(User.email == email))
        assert user is not None and user.firebase_uid is not None
        active_uid["value"] = user.firebase_uid
        return user


def test_super_admin_overview_and_rbac_boundaries(super_admin_ops_ctx):
    client, SessionFactory, _, active_uid = super_admin_ops_ctx

    # Non-super-admins rejected
    for denied_email in ("admin@handaan.local", "verified@handaan.local", "vendor@handaan.local"):
        _set_actor(SessionFactory, active_uid, denied_email)
        assert client.get("/api/super-admin/overview").status_code == 403
        assert client.get("/api/super-admin/transactions").status_code == 403
        assert client.get("/api/super-admin/payouts").status_code == 403
        assert client.get("/api/super-admin/support-requests").status_code == 403

    _set_actor(SessionFactory, active_uid, "superadmin@handaan.local")
    resp = client.get("/api/super-admin/overview")
    assert resp.status_code == 200
    body = resp.json()
    assert body["totalCustomers"] >= 2
    assert body["activeVendors"] >= 1
    assert body["activeServices"] == 5
    assert body["totalServices"] == 5
    assert body["totalBookings"] >= 2
    assert body["totalTransactions"] >= 2


def test_sanitized_financial_and_payout_monitoring_never_leaks_secrets(super_admin_ops_ctx):
    client, SessionFactory, gateway, active_uid = super_admin_ops_ctx

    # Run a fresh verified customer M3 direct booking + settlement to create a pending payout too.
    _set_actor(SessionFactory, active_uid, "verified@handaan.local")
    with SessionFactory() as session:
        service = session.scalar(
            select(Service)
            .where(Service.pricing_method == PricingMethod.PER_EVENT)
            .limit(1)
        )
        assert service is not None
        service_id = str(service.id)

    event_day = (date.today() + timedelta(days=40)).isoformat()
    booking_resp = client.post(
        "/api/bookings/direct",
        json={
            "service_id": service_id,
            "service_date": event_day,
            "event": {
                "event_type": "birthday",
                "event_name": "Sanitized Monitoring Event",
                "event_date": event_day,
                "expected_attendees": 80,
                "city": "Taguig",
                "province": "Metro Manila",
            },
        },
    )
    assert booking_resp.status_code == 201
    booking_id = booking_resp.json()["id"]

    pay_resp = client.post(
        f"/api/bookings/{booking_id}/payments/xendit",
        json={"payment_method": PaymentMethodType.XENDIT_QRPH.value},
    )
    assert pay_resp.status_code == 201
    invoice_id = pay_resp.json()["gateway_transaction_reference"]
    gateway.statuses[invoice_id] = GatewayInvoiceStatus(
        invoice_id=invoice_id,
        external_id=pay_resp.json()["payment_reference"],
        status="PAID",
        paid_amount=Decimal(str(pay_resp.json()["amount"])),
        payment_method="EWALLET",
        payment_channel="GCASH",
        fees_paid_amount=Decimal("25.00"),
    )

    # First test invalid webhook attempt -> logged as FAILED HIGH severity in AuditTrail!
    bad_hook = client.post(
        "/api/webhooks/xendit",
        headers={"x-callback-token": "tampered"},
        json={"id": invoice_id, "status": "PAID"},
    )
    assert bad_hook.status_code == 403

    good_hook = client.post(
        "/api/webhooks/xendit",
        headers={"x-callback-token": "valid-xendit-hook"},
        json={"id": invoice_id, "status": "PAID"},
    )
    assert good_hook.status_code == 200

    # Now view transactions and payouts as Super Admin
    _set_actor(SessionFactory, active_uid, "superadmin@handaan.local")
    tx_resp = client.get("/api/super-admin/transactions")
    assert tx_resp.status_code == 200
    tx_data = tx_resp.json()
    assert tx_data["total"] >= 3
    tx_blob = json.dumps(tx_data)
    assert "SECRET_XENDIT_TOK_9999" not in tx_blob
    assert "****1234" not in tx_blob
    assert "Top Secret Holder" not in tx_blob
    assert "verified@handaan.local" not in tx_blob
    assert "123-456-***" not in tx_blob

    payout_resp = client.get("/api/super-admin/payouts")
    assert payout_resp.status_code == 200
    payout_data = payout_resp.json()
    assert payout_data["total"] >= 1
    assert Decimal(str(payout_data["totalPendingAmount"])) > Decimal("0.00")
    payout_blob = json.dumps(payout_data)
    assert "SECRET_XENDIT_TOK_9999" not in payout_blob
    assert "****1234" not in payout_blob
    assert "Top Secret Holder" not in payout_blob
    assert payout_data["items"][0]["payoutMethodLabel"] == "Bank Transfer (UnionBank)"
    assert payout_data["items"][0]["status"] == PayoutStatus.PENDING.value

    # Verify M3 & failed webhook audit entries exist cleanly in AuditTrail!
    audit_resp = client.get("/api/super-admin/audit-trail?pageSize=50")
    assert audit_resp.status_code == 200
    entries = audit_resp.json()["items"]
    action_types = {item["actionType"] for item in entries}
    assert AuditActionType.BOOKING_MANAGEMENT.value in action_types
    assert AuditActionType.PAYMENT_MANAGEMENT.value in action_types
    assert AuditActionType.PAYOUT_MANAGEMENT.value in action_types
    assert any(
        item["actionType"] == AuditActionType.PAYMENT_MANAGEMENT.value
        and item["status"] == AuditStatus.FAILED.value
        for item in entries
    )


def test_admin_support_request_escalation_workflow(super_admin_ops_ctx):
    client, SessionFactory, _, active_uid = super_admin_ops_ctx

    # Super Admin cannot submit via System Admin endpoint
    _set_actor(SessionFactory, active_uid, "superadmin@handaan.local")
    assert (
        client.post(
            "/api/admin/support-requests",
            json={
                "subject": "Invalid role test",
                "description": "Super admin should not post here.",
            },
        ).status_code
        == 403
    )

    # System Admin submits support escalation to Super Admin
    sys_user = _set_actor(SessionFactory, active_uid, "admin@handaan.local")
    create_resp = client.post(
        "/api/admin/support-requests",
        json={
            "category": "dispute_escalation",
            "subject": "Refund Escalation Review Needed",
            "description": "Booking dispute has verified arrival delay over 90 minutes.",
            "priority": TicketPriority.HIGH.value,
        },
    )
    assert create_resp.status_code == 200
    created = create_resp.json()
    assert created["status"] == TicketStatus.OPEN.value
    req_id = created["id"]

    mine = client.get("/api/admin/support-requests")
    assert mine.status_code == 200
    assert mine.json()["total"] == 1

    # Super Admin sees it and receives notification
    sa_user = _set_actor(SessionFactory, active_uid, "superadmin@handaan.local")
    with SessionFactory() as session:
        sa_notifs = list(
            session.scalars(
                select(Notification).where(Notification.user_id == sa_user.id)
            ).all()
        )
        assert any(created["request_reference"] in n.title for n in sa_notifs)

    inbox = client.get("/api/super-admin/support-requests")
    assert inbox.status_code == 200
    assert inbox.json()["total"] == 1
    assert inbox.json()["items"][0]["submittedByEmail"] == "admin@handaan.local"

    # Cannot resolve without response notes
    bad_resolve = client.patch(
        f"/api/super-admin/support-requests/{req_id}",
        json={"status": TicketStatus.RESOLVED.value, "assignToSelf": True},
    )
    assert bad_resolve.status_code == 422

    resolved = client.patch(
        f"/api/super-admin/support-requests/{req_id}",
        json={
            "status": TicketStatus.RESOLVED.value,
            "assignToSelf": True,
            "responseNotes": "Reviewed dispute evidence; coordinated resolution guidance.",
        },
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == TicketStatus.RESOLVED.value
    assert resolved.json()["assignedSuperAdminName"] is not None
    assert resolved.json()["resolvedAt"] is not None

    with SessionFactory() as session:
        sys_notifs = list(
            session.scalars(
                select(Notification).where(Notification.user_id == sys_user.id)
            ).all()
        )
        assert any(created["request_reference"] in n.title for n in sys_notifs)
