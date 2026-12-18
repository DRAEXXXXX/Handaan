from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi import Header, HTTPException
from fastapi.testclient import TestClient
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
    TransactionType,
    VerificationStatus,
)
from app.models.bookings import Booking
from app.models.events import Event
from app.models.identity import Administrator, CustomerProfile, Role, User
from app.models.marketplace import Service, ServiceCategory
from app.models.transactions import Payment, Payout, PlatformFee, Refund, Transaction
from app.models.vendors import VendorProfile
from main import app


@pytest.fixture()
def financial_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "financial_phase4_test.db"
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
            username="superadmin_p4",
            first_name="Super",
            last_name="Admin",
            email_verified=True,
            account_status=AccountStatus.ACTIVE,
        )
        sys_user = User(
            firebase_uid="sys-admin-uid",
            email="sysadmin@handaan.test",
            username="sysadmin_p4",
            first_name="System",
            last_name="Admin",
            email_verified=True,
            account_status=AccountStatus.ACTIVE,
        )
        cust_user = User(
            firebase_uid="cust-uid-1",
            email="cust1@handaan.test",
            username="cust_p4",
            first_name="Maria",
            last_name="Santos",
            email_verified=True,
            account_status=AccountStatus.ACTIVE,
        )
        vendor1_user = User(
            firebase_uid="vendor-uid-1",
            email="vendor1@handaan.test",
            username="vendor_p4_1",
            first_name="Davao",
            last_name="Caterer",
            email_verified=True,
            account_status=AccountStatus.ACTIVE,
        )
        vendor2_user = User(
            firebase_uid="vendor-uid-2",
            email="vendor2@handaan.test",
            username="vendor_p4_2",
            first_name="Mindanao",
            last_name="Lights",
            email_verified=True,
            account_status=AccountStatus.ACTIVE,
        )
        db.add_all(
            [super_role, sys_role, super_user, sys_user, cust_user, vendor1_user, vendor2_user]
        )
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

        vendor1 = VendorProfile(
            user_id=vendor1_user.id,
            business_name="Davao Feast Catering",
            business_entity_type="Sole Proprietorship",
            operating_address="123 Roxas Ave, Davao City",
            service_coverage="Davao City",
        )
        vendor2 = VendorProfile(
            user_id=vendor2_user.id,
            business_name="Mindanao Lights",
            business_entity_type="Sole Proprietorship",
            operating_address="456 Bolton St, Davao City",
            service_coverage="Davao City",
        )
        db.add_all([vendor1, vendor2])
        db.flush()

        category = ServiceCategory(
            name="Catering",
            slug="catering-p4",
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

        day1 = datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc)
        day2 = datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc)

        def _make_booking(ref: str, vendor_id: uuid.UUID, amount: Decimal, p_status: PaymentStatus, b_status: BookingStatus) -> Booking:
            b = Booking(
                booking_reference=ref,
                booking_type=BookingType.DIRECT,
                customer_id=cust_user.id,
                vendor_id=vendor_id,
                service_id=service.id,
                event_id=event.id,
                service_date=date(2027, 5, 15),
                agreed_amount=amount,
                currency="PHP",
                payment_status=p_status,
                booking_status=b_status,
            )
            db.add(b)
            db.flush()
            return b

        # 1. Paid Tx (Vendor 1, Day 1): Gross 20,000, Historical Fee 2,000 (10%), Net 18,000, Gateway fee 350, Completed Payout 18,000
        b1 = _make_booking("BK-P4-1", vendor1.id, Decimal("20000.00"), PaymentStatus.PAID, BookingStatus.CONFIRMED)
        tx1 = Transaction(
            booking_id=b1.id,
            customer_id=cust_user.id,
            vendor_id=vendor1.id,
            transaction_reference="TX-P4-1",
            transaction_type=TransactionType.BOOKING_PAYMENT,
            gross_amount=Decimal("20000.00"),
            platform_fee_amount=Decimal("2000.00"),
            vendor_payable_amount=Decimal("18000.00"),
            currency="PHP",
            payment_status=PaymentStatus.PAID,
            financial_snapshot={"gateway_fee_amount": "350.00"},
            created_at=day1,
            updated_at=day1,
        )
        db.add(tx1)
        db.flush()
        db.add(PlatformFee(transaction_id=tx1.id, fee_rate_percent=Decimal("10.00"), fee_amount=Decimal("2000.00"), currency="PHP"))
        db.add(Payout(vendor_id=vendor1.id, transaction_id=tx1.id, payout_reference="PO-P4-1", amount=Decimal("18000.00"), currency="PHP", status=PayoutStatus.PAID, disbursed_at=day1, created_at=day1, updated_at=day1))

        # 2. Paid Tx (Vendor 2, Day 2): Gross 10,000, Historical Fee 500 (5% historical rate!), Net 9,500, Pending Payout 9,500, Pending Refund 10,000
        b2 = _make_booking("BK-P4-2", vendor2.id, Decimal("10000.00"), PaymentStatus.PAID, BookingStatus.CONFIRMED)
        tx2 = Transaction(
            booking_id=b2.id,
            customer_id=cust_user.id,
            vendor_id=vendor2.id,
            transaction_reference="TX-P4-2",
            transaction_type=TransactionType.BOOKING_PAYMENT,
            gross_amount=Decimal("10000.00"),
            platform_fee_amount=Decimal("500.00"),
            vendor_payable_amount=Decimal("9500.00"),
            currency="PHP",
            payment_status=PaymentStatus.PAID,
            financial_snapshot={"gateway_fee_amount": "150.00"},
            created_at=day2,
            updated_at=day2,
        )
        db.add(tx2)
        db.flush()
        db.add(PlatformFee(transaction_id=tx2.id, fee_rate_percent=Decimal("5.00"), fee_amount=Decimal("500.00"), currency="PHP"))
        db.add(Payout(vendor_id=vendor2.id, transaction_id=tx2.id, payout_reference="PO-P4-2", amount=Decimal("9500.00"), currency="PHP", status=PayoutStatus.PENDING, created_at=day2, updated_at=day2))

        # 3. Pending Tx (Vendor 1, Day 2): 5,000
        b3 = _make_booking("BK-P4-3", vendor1.id, Decimal("5000.00"), PaymentStatus.PENDING, BookingStatus.AWAITING_PAYMENT)
        tx3 = Transaction(
            booking_id=b3.id,
            customer_id=cust_user.id,
            vendor_id=vendor1.id,
            transaction_reference="TX-P4-3",
            transaction_type=TransactionType.BOOKING_PAYMENT,
            gross_amount=Decimal("5000.00"),
            platform_fee_amount=Decimal("500.00"),
            vendor_payable_amount=Decimal("4500.00"),
            currency="PHP",
            payment_status=PaymentStatus.PENDING,
            created_at=day2,
            updated_at=day2,
        )
        db.add(tx3)

        # 4. Failed Tx (Vendor 1, Day 2): 8,000 -> excluded
        b4 = _make_booking("BK-P4-4", vendor1.id, Decimal("8000.00"), PaymentStatus.FAILED, BookingStatus.AWAITING_PAYMENT)
        tx4 = Transaction(
            booking_id=b4.id,
            customer_id=cust_user.id,
            vendor_id=vendor1.id,
            transaction_reference="TX-P4-4",
            transaction_type=TransactionType.BOOKING_PAYMENT,
            gross_amount=Decimal("8000.00"),
            platform_fee_amount=Decimal("800.00"),
            vendor_payable_amount=Decimal("7200.00"),
            currency="PHP",
            payment_status=PaymentStatus.FAILED,
            created_at=day2,
            updated_at=day2,
        )
        db.add(tx4)

        # 5. Refunded Tx (Vendor 1, Day 2): 15,000 -> excluded from revenue; Completed Refund 15,000; Cancelled Payout 13,500
        b5 = _make_booking("BK-P4-5", vendor1.id, Decimal("15000.00"), PaymentStatus.REFUNDED, BookingStatus.CANCELLED)
        tx5 = Transaction(
            booking_id=b5.id,
            customer_id=cust_user.id,
            vendor_id=vendor1.id,
            transaction_reference="TX-P4-5",
            transaction_type=TransactionType.BOOKING_PAYMENT,
            gross_amount=Decimal("15000.00"),
            platform_fee_amount=Decimal("1500.00"),
            vendor_payable_amount=Decimal("13500.00"),
            currency="PHP",
            payment_status=PaymentStatus.REFUNDED,
            created_at=day2,
            updated_at=day2,
        )
        db.add(tx5)
        db.flush()
        db.add(Payout(vendor_id=vendor1.id, transaction_id=tx5.id, payout_reference="PO-P4-5", amount=Decimal("13500.00"), currency="PHP", status=PayoutStatus.CANCELLED, created_at=day2, updated_at=day2))

        from app.models.base import PaymentMethodType

        p2 = Payment(transaction_id=tx2.id, booking_id=b2.id, payment_reference="PAY-P4-2", payment_method=PaymentMethodType.XENDIT_QRPH, gateway_name="Xendit", amount=Decimal("10000.00"), currency="PHP", status=PaymentStatus.PAID, created_at=day2, updated_at=day2)
        p5 = Payment(transaction_id=tx5.id, booking_id=b5.id, payment_reference="PAY-P4-5", payment_method=PaymentMethodType.XENDIT_QRPH, gateway_name="Xendit", amount=Decimal("15000.00"), currency="PHP", status=PaymentStatus.REFUNDED, created_at=day2, updated_at=day2)
        db.add_all([p2, p5])
        db.flush()

        db.add(Refund(payment_id=p2.id, transaction_id=tx2.id, refund_reference="REF-P4-PEND", amount=Decimal("10000.00"), reason="Pending review", status=RefundStatus.REQUESTED, created_at=day2, updated_at=day2))
        db.add(Refund(payment_id=p5.id, transaction_id=tx5.id, refund_reference="REF-P4-DONE", amount=Decimal("15000.00"), reason="Approved refund", status=RefundStatus.COMPLETED, processed_at=day2, created_at=day2, updated_at=day2))
        db.commit()

        ids = {"vendor1_id": str(vendor1.id), "vendor2_id": str(vendor2.id)}

    with TestClient(app) as client:
        yield client, ids

    app.dependency_overrides.clear()
    engine.dispose()


def test_super_admin_financial_overview_calculations_and_reports(financial_env) -> None:
    client, _ = financial_env

    resp = client.get(
        "/api/super-admin/financial-overview",
        headers={"Authorization": "Bearer super-admin-uid"},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()

    # Successful paid transactions only: tx1 (20,000) + tx2 (10,000) = 30,000
    assert Decimal(data["totalGrossPaymentVolume"]) == Decimal("30000.00")
    assert Decimal(data["totalPlatformCommissionsEarned"]) == Decimal("2500.00")  # 2,000 + 500 historical
    assert Decimal(data["totalNetVendorEarnings"]) == Decimal("27500.00")
    assert Decimal(data["totalGatewayFeesRecorded"]) == Decimal("500.00")  # 350 + 150 separate
    assert Decimal(data["totalSuccessfulPayments"]) == Decimal("30000.00")
    assert data["successfulPaymentCount"] == 2

    # Pending payment: tx3 (5,000); Failed (8,000) and Refunded (15,000) excluded
    assert Decimal(data["totalPendingPayments"]) == Decimal("5000.00")
    assert data["pendingPaymentCount"] == 1

    # Refunds
    assert Decimal(data["totalRefundedAmounts"]) == Decimal("15000.00")
    assert Decimal(data["totalPendingRefunds"]) == Decimal("10000.00")
    assert data["pendingRefundCount"] == 1
    assert Decimal(data["totalCompletedRefunds"]) == Decimal("15000.00")
    assert data["completedRefundCount"] == 1

    # Payouts
    assert Decimal(data["totalPendingPayouts"]) == Decimal("9500.00")
    assert data["pendingPayoutCount"] == 1
    assert Decimal(data["totalCompletedPayouts"]) == Decimal("18000.00")
    assert data["completedPayoutCount"] == 1
    assert Decimal(data["totalCancelledPayouts"]) == Decimal("13500.00")
    assert data["cancelledPayoutCount"] == 1

    # Daily & Monthly summaries
    assert len(data["dailySummaries"]) == 2
    assert len(data["monthlySummaries"]) == 1
    assert data["monthlySummaries"][0]["periodKey"] == "2026-12"

    # CSV Export
    csv_resp = client.get(
        "/api/super-admin/financial-overview/export.csv",
        headers={"Authorization": "Bearer super-admin-uid"},
    )
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert "2026-12" in csv_resp.text
    assert "30000.00" in csv_resp.text


def test_financial_overview_date_vendor_filters_and_empty_dataset(financial_env) -> None:
    client, ids = financial_env

    # Date range filter: Day 1 only (2026-12-10)
    d1 = client.get(
        "/api/super-admin/financial-overview?startDate=2026-12-10&endDate=2026-12-10",
        headers={"Authorization": "Bearer super-admin-uid"},
    )
    assert d1.status_code == 200
    assert Decimal(d1.json()["totalGrossPaymentVolume"]) == Decimal("20000.00")
    assert Decimal(d1.json()["totalCompletedPayouts"]) == Decimal("18000.00")

    # Vendor filter: Vendor 2 only
    v2 = client.get(
        f"/api/super-admin/financial-overview?vendorId={ids['vendor2_id']}",
        headers={"Authorization": "Bearer super-admin-uid"},
    )
    assert v2.status_code == 200
    assert Decimal(v2.json()["totalGrossPaymentVolume"]) == Decimal("10000.00")
    assert Decimal(v2.json()["totalPlatformCommissionsEarned"]) == Decimal("500.00")

    # Empty date range returns zeroed totals safely
    empty = client.get(
        "/api/super-admin/financial-overview?startDate=2025-01-01&endDate=2025-01-31",
        headers={"Authorization": "Bearer super-admin-uid"},
    )
    assert empty.status_code == 200
    assert Decimal(empty.json()["totalGrossPaymentVolume"]) == Decimal("0.00")
    assert empty.json()["dailySummaries"] == []

    # Invalid date range returns 422
    bad_range = client.get(
        "/api/super-admin/financial-overview?startDate=2026-12-15&endDate=2026-12-10",
        headers={"Authorization": "Bearer super-admin-uid"},
    )
    assert bad_range.status_code == 422


def test_financial_overview_rbac_blocks_non_super_admin(financial_env) -> None:
    client, _ = financial_env

    for token in ("cust-uid-1", "vendor-uid-1", "sys-admin-uid"):
        r1 = client.get(
            "/api/super-admin/financial-overview",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r1.status_code == 403
        r2 = client.get(
            "/api/super-admin/financial-overview/export.csv",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r2.status_code == 403
