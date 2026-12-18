from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi import Header, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError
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
    ServiceStatus,
    TransactionType,
    VerificationStatus,
)
from app.models.bookings import Booking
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
from app.models.transactions import Payment, Payout, PlatformFee, Transaction
from app.models.vendors import VendorPayout, VendorProfile
from app.repositories.transaction_repository import TransactionRepository
from main import app


@pytest.fixture()
def payout_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "payout_phase3_test.db"
    engine = create_db_engine(f"sqlite:///{db_file}")
    create_all_tables_for_tests(engine)
    SessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )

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

    with SessionLocal() as db:
        super_role = Role(name="super_admin", display_name="Super Admin")
        sys_role = Role(name="system_admin", display_name="System Admin")
        super_user = User(
            firebase_uid="super-admin-uid",
            email="superadmin@handaan.test",
            username="superadmin_p3",
            first_name="Super",
            last_name="Admin",
            email_verified=True,
            account_status=AccountStatus.ACTIVE,
        )
        sys_user = User(
            firebase_uid="sys-admin-uid",
            email="sysadmin@handaan.test",
            username="sysadmin_p3",
            first_name="System",
            last_name="Admin",
            email_verified=True,
            account_status=AccountStatus.ACTIVE,
        )
        cust_user = User(
            firebase_uid="cust-uid-1",
            email="cust1@handaan.test",
            username="cust_p3",
            first_name="Maria",
            last_name="Santos",
            email_verified=True,
            account_status=AccountStatus.ACTIVE,
        )
        vendor1_user = User(
            firebase_uid="vendor-uid-1",
            email="vendor1@handaan.test",
            username="vendor_p3_1",
            first_name="Davao",
            last_name="Caterer",
            email_verified=True,
            account_status=AccountStatus.ACTIVE,
        )
        vendor2_user = User(
            firebase_uid="vendor-uid-2",
            email="vendor2@handaan.test",
            username="vendor_p3_2",
            first_name="Cebu",
            last_name="Lights",
            email_verified=True,
            account_status=AccountStatus.ACTIVE,
        )
        db.add_all(
            [super_role, sys_role, super_user, sys_user, cust_user, vendor1_user, vendor2_user]
        )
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
        db.add_all(
            [
                super_admin,
                system_admin,
                CustomerProfile(
                    user_id=cust_user.id,
                    display_name="Maria Santos",
                    verification_status=VerificationStatus.APPROVED,
                ),
            ]
        )

        vendor1 = VendorProfile(
            user_id=vendor1_user.id,
            business_name="Davao Feast Catering",
            business_entity_type="Sole Proprietorship",
            operating_address="123 Roxas Ave, Davao City",
            service_coverage="Davao City",
        )
        vendor2 = VendorProfile(
            user_id=vendor2_user.id,
            business_name="Mindanao Lights & Sound",
            business_entity_type="Sole Proprietorship",
            operating_address="456 Bolton St, Davao City",
            service_coverage="Davao City",
        )
        db.add_all([vendor1, vendor2])
        db.flush()

        category = ServiceCategory(
            name="Catering",
            slug="catering-p3",
            description="Event catering",
        )
        db.add(category)
        db.flush()

        service = Service(
            vendor_id=vendor1.id,
            category_id=category.id,
            name="Grand Fiesta Buffet",
            description="Full event buffet service",
            specialty="Filipino Buffet",
            starting_price=Decimal("20000.00"),
            pricing_method=PricingMethod.FIXED,
            service_coverage="Davao City",
            status=ServiceStatus.ACTIVE,
        )
        db.add(service)
        db.flush()

        event = Event(
            owner_id=cust_user.id,
            event_name="Santos Wedding",
            event_type=EventType.WEDDING,
            event_date=date(2027, 5, 15),
            expected_attendees=120,
        )
        db.add(event)
        db.flush()

        # Booking 1: Paid -> Pending Payout (Gross 20,000, Fee 2,000, Net 18,000)
        b_paid = Booking(
            booking_reference="BK-P3-PAID",
            booking_type=BookingType.DIRECT,
            customer_id=cust_user.id,
            vendor_id=vendor1.id,
            service_id=service.id,
            event_id=event.id,
            service_date=date(2027, 5, 15),
            agreed_amount=Decimal("20000.00"),
            currency="PHP",
            payment_status=PaymentStatus.PAID,
            booking_status=BookingStatus.CONFIRMED,
        )
        # Booking 2: Failed payment -> must NOT contribute to earnings
        b_failed = Booking(
            booking_reference="BK-P3-FAIL",
            booking_type=BookingType.DIRECT,
            customer_id=cust_user.id,
            vendor_id=vendor1.id,
            service_id=service.id,
            event_id=event.id,
            service_date=date(2027, 5, 16),
            agreed_amount=Decimal("10000.00"),
            currency="PHP",
            payment_status=PaymentStatus.FAILED,
            booking_status=BookingStatus.AWAITING_PAYMENT,
        )
        # Booking 3: Refunded -> Cancelled Payout -> must NOT contribute to payable earnings
        b_refunded = Booking(
            booking_reference="BK-P3-REFUNDED",
            booking_type=BookingType.DIRECT,
            customer_id=cust_user.id,
            vendor_id=vendor1.id,
            service_id=service.id,
            event_id=event.id,
            service_date=date(2027, 5, 17),
            agreed_amount=Decimal("15000.00"),
            currency="PHP",
            payment_status=PaymentStatus.REFUNDED,
            booking_status=BookingStatus.CANCELLED,
        )
        db.add_all([b_paid, b_failed, b_refunded])
        db.flush()

        tx_paid = Transaction(
            booking_id=b_paid.id,
            customer_id=cust_user.id,
            vendor_id=vendor1.id,
            transaction_reference="TX-P3-PAID",
            transaction_type=TransactionType.BOOKING_PAYMENT,
            gross_amount=Decimal("20000.00"),
            platform_fee_amount=Decimal("2000.00"),
            vendor_payable_amount=Decimal("18000.00"),
            currency="PHP",
            payment_status=PaymentStatus.PAID,
            financial_snapshot={"fee_rate_percent": "10.00"},
        )
        tx_failed = Transaction(
            booking_id=b_failed.id,
            customer_id=cust_user.id,
            vendor_id=vendor1.id,
            transaction_reference="TX-P3-FAIL",
            transaction_type=TransactionType.BOOKING_PAYMENT,
            gross_amount=Decimal("10000.00"),
            platform_fee_amount=Decimal("1000.00"),
            vendor_payable_amount=Decimal("9000.00"),
            currency="PHP",
            payment_status=PaymentStatus.FAILED,
            financial_snapshot={"fee_rate_percent": "10.00"},
        )
        tx_refunded = Transaction(
            booking_id=b_refunded.id,
            customer_id=cust_user.id,
            vendor_id=vendor1.id,
            transaction_reference="TX-P3-REF",
            transaction_type=TransactionType.BOOKING_PAYMENT,
            gross_amount=Decimal("15000.00"),
            platform_fee_amount=Decimal("1500.00"),
            vendor_payable_amount=Decimal("13500.00"),
            currency="PHP",
            payment_status=PaymentStatus.REFUNDED,
            financial_snapshot={"fee_rate_percent": "10.00"},
        )
        db.add_all([tx_paid, tx_failed, tx_refunded])
        db.flush()

        db.add(
            PlatformFee(
                transaction_id=tx_paid.id,
                fee_rate_percent=Decimal("10.00"),
                fee_amount=Decimal("2000.00"),
                currency="PHP",
            )
        )
        p_paid = Payment(
            transaction_id=tx_paid.id,
            booking_id=b_paid.id,
            payment_reference="PAY-P3-1",
            payment_method=PaymentMethodType.XENDIT_QRPH,
            gateway_name="Xendit",
            gateway_transaction_reference="inv_p3_1",
            amount=Decimal("20000.00"),
            currency="PHP",
            status=PaymentStatus.PAID,
            paid_at=datetime.now(timezone.utc),
        )
        payout_pending = Payout(
            vendor_id=vendor1.id,
            transaction_id=tx_paid.id,
            payout_reference="PO-P3-PENDING",
            amount=Decimal("18000.00"),
            currency="PHP",
            status=PayoutStatus.PENDING,
        )
        payout_cancelled = Payout(
            vendor_id=vendor1.id,
            transaction_id=tx_refunded.id,
            payout_reference="PO-P3-CANCELLED",
            amount=Decimal("13500.00"),
            currency="PHP",
            status=PayoutStatus.CANCELLED,
        )
        db.add_all([p_paid, payout_pending, payout_cancelled])
        db.commit()

        ids = {
            "vendor1_id": str(vendor1.id),
            "vendor2_id": str(vendor2.id),
            "vendor1_user_id": str(vendor1_user.id),
            "tx_paid_id": str(tx_paid.id),
            "payout_pending_id": str(payout_pending.id),
            "payout_cancelled_id": str(payout_cancelled.id),
            "super_admin_id": str(super_admin.id),
        }

    with TestClient(app) as client:
        yield client, SessionLocal, ids

    app.dependency_overrides.clear()
    engine.dispose()


def test_vendor_payout_summary_history_and_isolation(payout_env) -> None:
    client, _, ids = payout_env

    # Vendor 1 sees only their own summary (excludes failed & refunded payments)
    sum_resp = client.get(
        "/api/vendor/payouts/summary",
        headers={"Authorization": "Bearer vendor-uid-1"},
    )
    assert sum_resp.status_code == 200, sum_resp.text
    summary = sum_resp.json()
    assert Decimal(summary["total_gross_earnings"]) == Decimal("20000.00")
    assert Decimal(summary["total_platform_commission"]) == Decimal("2000.00")
    assert Decimal(summary["total_net_earnings"]) == Decimal("18000.00")
    assert Decimal(summary["pending_payout_amount"]) == Decimal("18000.00")
    assert Decimal(summary["completed_payout_amount"]) == Decimal("0.00")
    assert Decimal(summary["cancelled_payout_amount"]) == Decimal("13500.00")
    assert summary["payout_count"] == 2

    # Vendor 1 sees their own payout history with booking_reference
    hist_resp = client.get(
        "/api/vendor/payouts",
        headers={"Authorization": "Bearer vendor-uid-1"},
    )
    assert hist_resp.status_code == 200
    items = hist_resp.json()
    assert len(items) == 2
    assert any(i["booking_reference"] == "BK-P3-PAID" for i in items)

    # Vendor 2 cannot see Vendor 1's payouts or earnings
    v2_sum = client.get(
        "/api/vendor/payouts/summary",
        headers={"Authorization": "Bearer vendor-uid-2"},
    )
    assert v2_sum.status_code == 200
    assert Decimal(v2_sum.json()["total_gross_earnings"]) == Decimal("0.00")
    v2_hist = client.get(
        "/api/vendor/payouts",
        headers={"Authorization": "Bearer vendor-uid-2"},
    )
    assert v2_hist.status_code == 200
    assert v2_hist.json() == []


def test_super_admin_manual_payout_completion_and_guards(payout_env) -> None:
    client, SessionLocal, ids = payout_env

    # 1. Super Admin lists pending payouts filtered by vendorId & status
    list_resp = client.get(
        f"/api/super-admin/payouts?payoutStatus=pending&vendorId={ids['vendor1_id']}",
        headers={"Authorization": "Bearer super-admin-uid"},
    )
    assert list_resp.status_code == 200, list_resp.text
    list_data = list_resp.json()
    assert list_data["total"] == 1
    assert list_data["items"][0]["id"] == ids["payout_pending_id"]
    assert Decimal(list_data["items"][0]["grossAmount"]) == Decimal("20000.00")
    assert Decimal(list_data["items"][0]["platformFeeAmount"]) == Decimal("2000.00")

    # 2. Unauthorized roles cannot complete payouts
    for token in ("cust-uid-1", "vendor-uid-1", "sys-admin-uid"):
        unauth = client.post(
            f"/api/super-admin/payouts/{ids['payout_pending_id']}/complete",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "payoutReference": "GCASH-998877",
                "disbursedAt": "2026-12-14T02:00:00Z",
                "adminNotes": "Attempted unauthorized payout",
                "confirmed": True,
            },
        )
        assert unauth.status_code == 403

    # 3. Missing explicit confirmation is rejected
    unconfirmed = client.post(
        f"/api/super-admin/payouts/{ids['payout_pending_id']}/complete",
        headers={"Authorization": "Bearer super-admin-uid"},
        json={
            "payoutReference": "GCASH-998877",
            "disbursedAt": "2026-12-14T02:00:00Z",
            "adminNotes": "Manual GCash transfer verified",
            "confirmed": False,
        },
    )
    assert unconfirmed.status_code == 422

    # 4. Cancelled / refunded payout cannot be disbursed
    cancelled_resp = client.post(
        f"/api/super-admin/payouts/{ids['payout_cancelled_id']}/complete",
        headers={"Authorization": "Bearer super-admin-uid"},
        json={
            "payoutReference": "GCASH-000",
            "disbursedAt": "2026-12-14T02:00:00Z",
            "adminNotes": "Trying cancelled payout",
            "confirmed": True,
        },
    )
    assert cancelled_resp.status_code == 409

    # 5. Super Admin completes pending payout manually
    ok_resp = client.post(
        f"/api/super-admin/payouts/{ids['payout_pending_id']}/complete",
        headers={"Authorization": "Bearer super-admin-uid"},
        json={
            "payoutReference": "GCASH-REF-20261214",
            "disbursedAt": "2026-12-14T02:30:00Z",
            "adminNotes": "Disbursed via GCash manual transfer and verified receipt.",
            "confirmed": True,
        },
    )
    assert ok_resp.status_code == 200, ok_resp.text
    ok_data = ok_resp.json()
    assert ok_data["status"] == "paid"
    assert ok_data["gatewayPayoutReference"] == "GCASH-REF-20261214"
    assert ok_data["disbursedByAdminId"] == ids["super_admin_id"]
    assert "Disbursed via GCash" in (ok_data["adminNotes"] or "")

    # 6. Duplicate completion on already-PAID payout is blocked
    dup_resp = client.post(
        f"/api/super-admin/payouts/{ids['payout_pending_id']}/complete",
        headers={"Authorization": "Bearer super-admin-uid"},
        json={
            "payoutReference": "GCASH-SECOND",
            "disbursedAt": "2026-12-14T03:00:00Z",
            "adminNotes": "Duplicate completion attempt",
            "confirmed": True,
        },
    )
    assert dup_resp.status_code == 409

    # 7. AuditTrail and Vendor Notification recorded
    with SessionLocal() as db:
        audits = db.scalars(
            select(AuditTrail).where(
                AuditTrail.action_type == AuditActionType.PAYOUT_MANAGEMENT
            )
        ).all()
        assert any("GCASH-REF-20261214" in (a.description or "") for a in audits)

        notifs = db.scalars(
            select(Notification).where(
                Notification.user_id == uuid.UUID(ids["vendor1_user_id"])
            )
        ).all()
        assert any("Vendor Payout Completed" in n.title for n in notifs)


def test_duplicate_payout_and_concurrent_claim_protection(payout_env) -> None:
    _, SessionLocal, ids = payout_env

    with SessionLocal() as db:
        # DB unique constraint prevents duplicate payout for the same transaction
        db.add(
            Payout(
                vendor_id=uuid.UUID(ids["vendor1_id"]),
                transaction_id=uuid.UUID(ids["tx_paid_id"]),
                payout_reference="PO-DUP-001",
                amount=Decimal("18000.00"),
                currency="PHP",
                status=PayoutStatus.PENDING,
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        # Concurrent claim: first succeeds, second returns False
        repo = TransactionRepository(db)
        pid = uuid.UUID(ids["payout_pending_id"])
        assert repo.claim_payout_for_completion(pid) is True
        assert repo.claim_payout_for_completion(pid) is False
        db.commit()


def test_alembic_payout_migration_round_trip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_path = tmp_path / "alembic_payout_roundtrip.db"
    db_url = f"sqlite:///{db_path}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_ROOT / "app" / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(cfg, "d0f6a3b5c721")
    engine = create_db_engine(db_url)
    cols = {c["name"] for c in inspect(engine).get_columns("payouts")}
    assert {"admin_notes", "disbursed_by_admin_id"}.issubset(cols)
    engine.dispose()

    command.downgrade(cfg, "c9e5f2a4b610")
    engine = create_db_engine(db_url)
    cols_down = {c["name"] for c in inspect(engine).get_columns("payouts")}
    assert "admin_notes" not in cols_down
    assert "disbursed_by_admin_id" not in cols_down
    engine.dispose()

    command.upgrade(cfg, "d0f6a3b5c721")
    engine = create_db_engine(db_url)
    cols_reup = {c["name"] for c in inspect(engine).get_columns("payouts")}
    assert {"admin_notes", "disbursed_by_admin_id"}.issubset(cols_reup)
    engine.dispose()
