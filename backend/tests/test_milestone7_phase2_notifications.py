from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import firebase_admin
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.api.dependencies import (
    get_push_notification_adapter,
    verify_firebase_bearer_token,
)
from app.database.connection import create_db_engine
from app.database.init_db import create_all_tables_for_tests
from app.database.session import get_db
from app.models.administration import AccountRestriction
from app.models.base import (
    AccountStatus,
    AdminRoleType,
    AdminStatus,
    BookingStatus,
    EventType,
    NotificationType,
    PaymentMethodType,
    PaymentStatus,
    PricingMethod,
    RestrictionType,
    ServiceStatus,
    VerificationStatus,
)
from app.models.bookings import Booking
from app.models.communications import DeviceToken, Notification
from app.models.identity import Administrator, CustomerProfile, Role, User
from app.models.marketplace import Service, ServiceCategory
from app.models.vendors import VendorProfile
from app.schemas.milestone3 import (
    BookingStatusUpdateRequest,
    DirectBookingCreateRequest,
    EventInlineCreate,
    InquiryCreateRequest,
    InquiryServiceRequestInput,
    PaymentInitiateRequest,
    QuotationCreateRequest,
    QuotationItemInput,
)
from app.services.marketplace_workflow_service import MarketplaceWorkflowService
from app.services.notification_service import NotificationService
from app.services.payment_service import PaymentService
from app.services.push_notification_adapter import (
    FirebaseMessagingAdapter,
    PushDeliveryResult,
)
from app.services.xendit_gateway import (
    GatewayInvoiceCreateRequest,
    GatewayInvoiceResult,
    GatewayInvoiceStatus,
    get_xendit_gateway,
)
from main import app


class _MockPushAdapter:
    """Deterministic injectable FCM adapter for automated tests."""

    def __init__(
        self,
        *,
        invalid_tokens: set[str] | None = None,
        should_raise: bool = False,
    ) -> None:
        self.calls: list[dict] = []
        self.invalid_tokens = invalid_tokens or set()
        self.should_raise = should_raise

    def send_to_tokens(
        self,
        tokens: list[str],
        *,
        title: str,
        body: str,
        data: dict[str, str] | None = None,
    ) -> PushDeliveryResult:
        self.calls.append(
            {
                "tokens": list(tokens),
                "title": title,
                "body": body,
                "data": dict(data or {}),
            }
        )
        if self.should_raise:
            raise RuntimeError("Simulated FCM outage")

        bad = [t for t in tokens if t in self.invalid_tokens]
        sent = len(tokens) - len(bad)
        return PushDeliveryResult(
            attempted_count=len(tokens),
            sent_count=sent,
            failed_count=len(bad),
            invalid_tokens=tuple(bad),
        )


class _MockXenditGateway:
    def __init__(self, *, target_status: str = "PAID") -> None:
        self.target_status = target_status
        self._counter = 0
        self.amounts: dict[str, Decimal] = {}
        self.external_ids: dict[str, str] = {}

    def verify_webhook_token(self, callback_token: str | None) -> bool:
        return callback_token == "test-webhook-token"

    def create_invoice(self, request: GatewayInvoiceCreateRequest) -> GatewayInvoiceResult:
        self._counter += 1
        inv_id = f"xnd_m7_{self._counter}"
        self.amounts[inv_id] = request.amount
        self.external_ids[inv_id] = request.external_id
        return GatewayInvoiceResult(
            invoice_id=inv_id,
            external_id=request.external_id,
            invoice_url=f"https://checkout-staging.xendit.co/web/{inv_id}",
            status="PENDING",
            raw_payload={"id": inv_id},
        )

    def get_invoice(self, invoice_id: str) -> GatewayInvoiceStatus:
        paid_amt = self.amounts.get(invoice_id, Decimal("50000.00"))
        return GatewayInvoiceStatus(
            invoice_id=invoice_id,
            external_id=self.external_ids.get(invoice_id, invoice_id),
            status=self.target_status,
            paid_amount=paid_amt if self.target_status == "PAID" else None,
            payment_method="GCASH" if self.target_status == "PAID" else None,
            payment_channel="GCASH" if self.target_status == "PAID" else None,
            fees_paid_amount=Decimal("500.00") if self.target_status == "PAID" else None,
            paid_at=datetime.now(timezone.utc) if self.target_status == "PAID" else None,
            raw_payload={"id": invoice_id, "status": self.target_status},
        )


@pytest.fixture()
def phase2_env(tmp_path: Path):
    db_path = tmp_path / "milestone7_phase2.db"
    engine = create_db_engine(f"sqlite:///{db_path}")
    create_all_tables_for_tests(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    push_adapter = _MockPushAdapter()
    gateway = _MockXenditGateway(target_status="PAID")

    with SessionLocal() as db:
        cust_a = User(
            firebase_uid="m7-p2-cust-a",
            email="custa@example.com",
            username="m7_p2_cust_a",
            first_name="Alice",
            last_name="Reyes",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        cust_b = User(
            firebase_uid="m7-p2-cust-b",
            email="custb@example.com",
            username="m7_p2_cust_b",
            first_name="Bob",
            last_name="Tan",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        suspended = User(
            firebase_uid="m7-p2-suspended",
            email="suspended.m7@example.com",
            username="m7_p2_suspended",
            first_name="Suspended",
            last_name="User",
            account_status=AccountStatus.SUSPENDED,
            email_verified=True,
        )
        vendor_user = User(
            firebase_uid="m7-p2-vendor",
            email="vendor.m7@example.com",
            username="m7_p2_vendor",
            first_name="Victor",
            last_name="Lim",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        admin_user = User(
            firebase_uid="m7-p2-admin",
            email="admin.m7p2@example.com",
            username="m7_p2_admin",
            first_name="Sys",
            last_name="Admin",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        db.add_all([cust_a, cust_b, suspended, vendor_user, admin_user])
        db.flush()

        role = Role(
            name="sys_admin_m7_p2",
            display_name="System Admin",
            description="M7 P2",
        )
        db.add(role)
        db.flush()
        admin = Administrator(
            user_id=admin_user.id,
            role_id=role.id,
            admin_role=AdminRoleType.SYSTEM_ADMIN,
            status=AdminStatus.ACTIVE,
        )
        db.add(admin)

        for cust in (cust_a, cust_b):
            db.add(
                CustomerProfile(
                    user_id=cust.id,
                    display_name=cust.full_name,
                    verification_status=VerificationStatus.APPROVED,
                )
            )
        vendor = VendorProfile(
            user_id=vendor_user.id,
            business_name="Davao Fiesta Catering",
            business_entity_type="Sole Proprietorship",
            operating_address="Davao City",
            service_coverage="Davao City",
            is_active=True,
        )
        cat = ServiceCategory(
            name="Catering",
            slug="catering-m7-p2",
            is_active=True,
        )
        db.add_all([vendor, cat])
        db.flush()

        service = Service(
            vendor_id=vendor.id,
            category_id=cat.id,
            name="Davao Signature Buffet",
            description="Complete buffet",
            specialty="Filipino Buffet",
            starting_price=Decimal("500.00"),
            pricing_method=PricingMethod.PER_PERSON,
            status=ServiceStatus.ACTIVE,
            service_coverage="Davao City",
        )
        db.add(service)
        db.commit()

        ids = {
            "cust_a_id": cust_a.id,
            "cust_a_uid": cust_a.firebase_uid,
            "cust_b_id": cust_b.id,
            "cust_b_uid": cust_b.firebase_uid,
            "suspended_uid": suspended.firebase_uid,
            "vendor_user_id": vendor_user.id,
            "vendor_uid": vendor_user.firebase_uid,
            "vendor_id": vendor.id,
            "service_id": service.id,
            "admin_id": admin.id,
        }

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_push_notification_adapter] = lambda: push_adapter
    app.dependency_overrides[get_xendit_gateway] = lambda: gateway

    try:
        with TestClient(app) as client:
            yield client, SessionLocal, ids, push_adapter, gateway
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_notification_apis_pagination_preferences_tokens_and_security_isolation(
    phase2_env,
) -> None:
    client, SessionLocal, ids, _, _ = phase2_env

    # Unauthenticated -> 401
    assert client.get("/api/notifications").status_code == 401

    # Suspended user -> 403
    app.dependency_overrides[verify_firebase_bearer_token] = lambda: ids["suspended_uid"]
    assert (
        client.get(
            "/api/notifications",
            headers={"Authorization": "Bearer suspended"},
        ).status_code
        == 403
    )

    # Seed notifications for cust_a (3) and cust_b (1), plus BOOKING_HOLD on cust_a
    with SessionLocal() as db:
        svc = NotificationService(db)
        n1 = svc.create_in_transaction(
            user_id=ids["cust_a_id"],
            notification_type=NotificationType.BOOKING_UPDATE,
            title="Booking 1",
            body="First notification",
            reference_entity="booking",
            reference_id="b1",
        )
        n2 = svc.create_in_transaction(
            user_id=ids["cust_a_id"],
            notification_type=NotificationType.PAYMENT_UPDATE,
            title="Payment 2",
            body="Second notification",
            reference_entity="payment",
            reference_id="p2",
        )
        n3 = svc.create_in_transaction(
            user_id=ids["cust_a_id"],
            notification_type=NotificationType.ADMIN_NOTICE,
            title="Notice 3",
            body="Third notification",
            reference_entity="notice",
            reference_id="n3",
        )
        nb = svc.create_in_transaction(
            user_id=ids["cust_b_id"],
            notification_type=NotificationType.BOOKING_UPDATE,
            title="Other User Notification",
            body="Private to cust_b",
            reference_entity="booking",
            reference_id="b-other",
        )
        # BOOKING_HOLD must NOT block reading notifications
        db.add(
            AccountRestriction(
                user_id=ids["cust_a_id"],
                issued_by_admin_id=ids["admin_id"],
                restriction_type=RestrictionType.BOOKING_HOLD,
                reason="Pending verification review",
                is_active=True,
                starts_at=datetime.now(timezone.utc) - timedelta(hours=1),
                ends_at=datetime.now(timezone.utc) + timedelta(days=2),
            )
        )
        db.commit()
        n1_id = n1.id
        nb_id = nb.id

    app.dependency_overrides[verify_firebase_bearer_token] = lambda: ids["cust_a_uid"]
    headers = {"Authorization": "Bearer cust-a"}

    # Paginated listing & unread count (with active BOOKING_HOLD allowed)
    page1 = client.get("/api/notifications?page=1&page_size=2", headers=headers)
    assert page1.status_code == 200, page1.text
    p1_data = page1.json()
    assert len(p1_data["items"]) == 2
    assert p1_data["total"] == 3
    assert p1_data["unread_count"] == 3
    assert p1_data["has_more"] is True

    unread_resp = client.get("/api/notifications/unread-count", headers=headers)
    assert unread_resp.status_code == 200
    assert unread_resp.json()["unread_count"] == 3

    # Cross-user IDOR check: cust_a cannot mark cust_b's notification read
    idor_resp = client.patch(f"/api/notifications/{nb_id}/read", headers=headers)
    assert idor_resp.status_code == 404

    # Mark one read
    mark1 = client.patch(f"/api/notifications/{n1_id}/read", headers=headers)
    assert mark1.status_code == 200
    assert mark1.json()["is_read"] is True
    assert mark1.json()["read_at"] is not None

    # Unread-only filter & mark-all-read
    unread_list = client.get("/api/notifications?unread_only=true", headers=headers)
    assert unread_list.status_code == 200
    assert unread_list.json()["total"] == 2

    mark_all = client.post("/api/notifications/read-all", headers=headers)
    assert mark_all.status_code == 200
    assert mark_all.json()["updated_count"] == 2
    assert (
        client.get("/api/notifications/unread-count", headers=headers).json()[
            "unread_count"
        ]
        == 0
    )

    # Preferences retrieval and update
    pref_get = client.get("/api/notifications/preferences", headers=headers)
    assert pref_get.status_code == 200
    assert pref_get.json()["push_enabled"] is True

    pref_put = client.put(
        "/api/notifications/preferences",
        headers=headers,
        json={"push_enabled": False, "messages_enabled": False},
    )
    assert pref_put.status_code == 200
    assert pref_put.json()["push_enabled"] is False
    assert pref_put.json()["messages_enabled"] is False
    assert pref_put.json()["booking_updates_enabled"] is True

    # Device token registration & deactivation (never exposes raw token)
    raw_token = "fcm-device-token-secret-xyz-123456"
    reg = client.post(
        "/api/notifications/device-tokens",
        headers=headers,
        json={"token": raw_token, "platform": "android"},
    )
    assert reg.status_code == 201
    assert raw_token not in reg.text
    assert reg.json()["registered"] is True
    assert reg.json()["is_active"] is True

    # Other user cannot deactivate cust_a's token
    app.dependency_overrides[verify_firebase_bearer_token] = lambda: ids["cust_b_uid"]
    other_del = client.request(
        "DELETE",
        "/api/notifications/device-tokens",
        headers={"Authorization": "Bearer cust-b"},
        json={"token": raw_token},
    )
    assert other_del.status_code == 404

    app.dependency_overrides[verify_firebase_bearer_token] = lambda: ids["cust_a_uid"]
    deact = client.request(
        "DELETE",
        "/api/notifications/device-tokens",
        headers=headers,
        json={"token": raw_token},
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False
    assert raw_token not in deact.text


def test_business_event_notifications_across_workflow_and_payment_services(
    phase2_env,
) -> None:
    _, SessionLocal, ids, push_adapter, gateway = phase2_env

    with SessionLocal() as db:
        # Register active device tokens for both cust_a (2 devices) and vendor (1 device)
        db.add_all(
            [
                DeviceToken(
                    user_id=ids["cust_a_id"],
                    token="cust-a-device-1-token-abcdef",
                    platform="android",
                ),
                DeviceToken(
                    user_id=ids["cust_a_id"],
                    token="cust-a-device-2-token-abcdef",
                    platform="ios",
                ),
                DeviceToken(
                    user_id=ids["vendor_user_id"],
                    token="vendor-device-1-token-abcdef",
                    platform="web",
                ),
            ]
        )
        db.commit()

        cust_a = db.get(User, ids["cust_a_id"])
        vendor_user = db.get(User, ids["vendor_user_id"])
        vendor = db.get(VendorProfile, ids["vendor_id"])
        assert cust_a and vendor_user and vendor

        wf = MarketplaceWorkflowService(db, push_adapter=push_adapter)
        pay = PaymentService(db, gateway=gateway, push_adapter=push_adapter)

        # 1. Inquiry -> vendor notified
        inq = wf.create_inquiry(
            cust_a,
            InquiryCreateRequest(
                event_type=EventType.WEDDING,
                event_date=date.today() + timedelta(days=30),
                event_location_summary="Davao City",
                requested_categories=["catering"],
                description="Need wedding catering",
                requested_services=[
                    InquiryServiceRequestInput(
                        service_id=ids["service_id"],
                        service_category_name="Catering",
                    )
                ],
                event=EventInlineCreate(
                    event_type=EventType.WEDDING,
                    event_name="Wedding Day",
                    event_date=date.today() + timedelta(days=30),
                    expected_attendees=100,
                ),
            ),
        )
        # 2. Quotation -> customer notified
        quote = wf.submit_quotation(
            vendor,
            inq.id,
            QuotationCreateRequest(
                valid_until=date.today() + timedelta(days=10),
                items=[
                    QuotationItemInput(
                        service_id=ids["service_id"],
                        item_name="Buffet",
                        quantity=100,
                        unit_price=Decimal("500.00"),
                    )
                ],
            ),
        )
        # 3. Quotation accepted -> vendor notified
        bk_quote = wf.accept_quotation(cust_a, quote.id)

        # 4. Payment verified (PAID) -> customer payment + vendor booking + vendor payout notifications
        session = pay.initiate_booking_payment(
            cust_a,
            bk_quote.id,
            PaymentInitiateRequest(payment_method=PaymentMethodType.XENDIT_QRPH),
        )
        pay.verify_payment_status(cust_a, session.payment_id)

        # 5. Booking completed -> customer notified
        wf.update_vendor_booking_status(
            vendor,
            vendor_user,
            bk_quote.id,
            BookingStatusUpdateRequest(new_status=BookingStatus.COMPLETED),
        )

        # 6. Direct booking + cancel -> vendor notified twice (created + cancelled)
        bk_direct = wf.create_direct_booking(
            cust_a,
            DirectBookingCreateRequest(
                service_id=ids["service_id"],
                service_date=date.today() + timedelta(days=40),
                quantity=100,
                event=EventInlineCreate(
                    event_type=EventType.BIRTHDAY,
                    event_name="Birthday Party",
                    event_date=date.today() + timedelta(days=40),
                    expected_attendees=100,
                ),
            ),
        )
        wf.cancel_customer_booking(
            cust_a,
            bk_direct.id,
            reason="Schedule changed",
        )

        # Verify duplicate prevention
        dup_check = NotificationService(db).create_in_transaction(
            user_id=ids["vendor_user_id"],
            notification_type=NotificationType.INQUIRY_RESPONSE,
            title="New Service Inquiry",
            body="Duplicate body",
            reference_entity="service_inquiry",
            reference_id=str(inq.id),
        )
        assert dup_check is None

        cust_a_titles = [
            n.title
            for n in db.scalars(
                select(Notification).where(Notification.user_id == ids["cust_a_id"])
            ).all()
        ]
        vendor_titles = [
            n.title
            for n in db.scalars(
                select(Notification).where(Notification.user_id == ids["vendor_user_id"])
            ).all()
        ]
        cust_b_count = len(
            list(
                db.scalars(
                    select(Notification).where(Notification.user_id == ids["cust_b_id"])
                ).all()
            )
        )

        assert "New Quotation Received" in cust_a_titles
        assert "Payment Verified & Booking Confirmed" in cust_a_titles
        assert "Booking Completed" in cust_a_titles
        assert "New Service Inquiry" in vendor_titles
        assert "Quotation Accepted & Booking Created" in vendor_titles
        assert "Booking Confirmed (Paid)" in vendor_titles
        assert "Vendor Payout Created" in vendor_titles
        assert "New Direct Booking Received" in vendor_titles
        assert "Booking Cancelled" in vendor_titles
        assert cust_b_count == 0
        # Push calls delivered across multiple registered devices
        assert any(len(c["tokens"]) == 2 for c in push_adapter.calls)


def test_fcm_failure_safety_preference_suppression_and_invalid_token_deactivation(
    phase2_env,
) -> None:
    _, SessionLocal, ids, _, gateway = phase2_env

    # 1. Failing push adapter must NOT roll back a direct booking or lose in-app notification
    failing_push = _MockPushAdapter(should_raise=True)
    with SessionLocal() as db:
        db.add(
            DeviceToken(
                user_id=ids["vendor_user_id"],
                token="vendor-failing-push-token-123",
                platform="android",
            )
        )
        db.commit()
        cust_a = db.get(User, ids["cust_a_id"])
        assert cust_a is not None
        wf = MarketplaceWorkflowService(db, push_adapter=failing_push)
        bk = wf.create_direct_booking(
            cust_a,
            DirectBookingCreateRequest(
                service_id=ids["service_id"],
                service_date=date.today() + timedelta(days=50),
                quantity=100,
                event=EventInlineCreate(
                    event_type=EventType.BIRTHDAY,
                    event_name="Team Dinner",
                    event_date=date.today() + timedelta(days=50),
                    expected_attendees=100,
                ),
            ),
        )
        assert db.get(Booking, bk.id) is not None
        vendor_notifs = list(
            db.scalars(
                select(Notification).where(
                    Notification.user_id == ids["vendor_user_id"],
                    Notification.reference_id == str(bk.id),
                )
            ).all()
        )
        assert len(vendor_notifs) == 1
        assert len(failing_push.calls) == 1

    # 2. Invalid token returned by FCM is deactivated; push_enabled=False suppresses push
    invalid_token = "vendor-stale-token-999999"
    deactivating_push = _MockPushAdapter(invalid_tokens={invalid_token})
    with SessionLocal() as db:
        db.add(
            DeviceToken(
                user_id=ids["vendor_user_id"],
                token=invalid_token,
                platform="ios",
            )
        )
        db.commit()
        notif_svc = NotificationService(db, push_adapter=deactivating_push)
        n = notif_svc.create_in_transaction(
            user_id=ids["vendor_user_id"],
            notification_type=NotificationType.BOOKING_UPDATE,
            title="Test Push Deactivation",
            body="Checking invalid token cleanup",
            reference_entity="booking",
            reference_id="test-bk",
        )
        db.commit()
        assert n is not None
        res = notif_svc.dispatch_push_for_notifications([n])
        assert invalid_token in res.invalid_tokens
        token_row = db.scalar(
            select(DeviceToken).where(DeviceToken.token == invalid_token)
        )
        assert token_row is not None and token_row.is_active is False

        # Disable push preference -> zero adapter calls
        from app.schemas.notifications import NotificationPreferenceUpdate

        notif_svc.update_preferences(
            ids["vendor_user_id"],
            NotificationPreferenceUpdate(push_enabled=False),
        )
        calls_before = len(deactivating_push.calls)
        n2 = notif_svc.create_in_transaction(
            user_id=ids["vendor_user_id"],
            notification_type=NotificationType.BOOKING_UPDATE,
            title="Suppressed Push",
            body="In-app still created, push skipped",
            reference_entity="booking",
            reference_id="test-bk-2",
        )
        db.commit()
        assert n2 is not None
        notif_svc.dispatch_push_for_notifications([n2])
        assert len(deactivating_push.calls) == calls_before

    # 3. FirebaseMessagingAdapter gracefully handles missing Firebase credentials/apps
    saved_apps = dict(firebase_admin._apps)
    try:
        firebase_admin._apps.clear()
        real_adapter = FirebaseMessagingAdapter()
        # Even if ensure_initialized fails or no creds exist in isolated test env, no crash
        out = real_adapter.send_to_tokens(
            ["dummy-token-1234567890"],
            title="Test",
            body="Graceful test",
        )
        assert out.attempted_count == 1
        assert out.failed_count == 1
    finally:
        firebase_admin._apps.clear()
        firebase_admin._apps.update(saved_apps)
