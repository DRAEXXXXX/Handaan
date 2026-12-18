from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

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
    BookingType,
    EventType,
    InquiryStatus,
    NotificationType,
    PaymentStatus,
    PricingMethod,
    RestrictionType,
    ServiceStatus,
    VerificationStatus,
)
from app.models.bookings import Booking
from app.models.communications import (
    Conversation,
    DeviceToken,
    Message,
    Notification,
    NotificationPreference,
)
from app.models.events import Event
from app.models.identity import Administrator, CustomerProfile, Role, User
from app.models.inquiries import InquiryService, ServiceInquiry
from app.models.marketplace import Service, ServiceCategory
from app.models.vendors import VendorProfile
from app.services.push_notification_adapter import PushDeliveryResult
from main import app


class _MockPushAdapter:
    """Deterministic injectable FCM adapter for Phase 3 messaging tests."""

    def __init__(self) -> None:
        self.calls: list[dict] = []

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
        return PushDeliveryResult(
            attempted_count=len(tokens),
            success_count=len(tokens),
            failure_count=0,
            invalid_tokens=[],
        )


@pytest.fixture()
def phase3_env(tmp_path: Path):
    db_path = tmp_path / "milestone7_phase3.db"
    engine = create_db_engine(f"sqlite:///{db_path}")
    create_all_tables_for_tests(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    push_adapter = _MockPushAdapter()

    with SessionLocal() as db:
        cust_a = User(
            firebase_uid="m7-p3-cust-a",
            email="cust.a.p3@example.com",
            username="m7_p3_cust_a",
            first_name="Alice",
            last_name="Reyes",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        cust_b = User(
            firebase_uid="m7-p3-cust-b",
            email="cust.b.p3@example.com",
            username="m7_p3_cust_b",
            first_name="Bob",
            last_name="Tan",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        cust_hold = User(
            firebase_uid="m7-p3-cust-hold",
            email="cust.hold.p3@example.com",
            username="m7_p3_cust_hold",
            first_name="Hold",
            last_name="Customer",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        suspended = User(
            firebase_uid="m7-p3-suspended",
            email="suspended.p3@example.com",
            username="m7_p3_suspended",
            first_name="Sus",
            last_name="User",
            account_status=AccountStatus.SUSPENDED,
            email_verified=True,
        )
        deactivated = User(
            firebase_uid="m7-p3-deactivated",
            email="deactivated.p3@example.com",
            username="m7_p3_deactivated",
            first_name="Deact",
            last_name="User",
            account_status=AccountStatus.DEACTIVATED,
            email_verified=True,
        )
        soft_deleted = User(
            firebase_uid="m7-p3-deleted",
            email="deleted.p3@example.com",
            username="m7_p3_deleted",
            first_name="Del",
            last_name="User",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
            deleted_at=datetime.now(timezone.utc),
        )
        vendor_a_user = User(
            firebase_uid="m7-p3-vendor-a",
            email="vendor.a.p3@example.com",
            username="m7_p3_vendor_a",
            first_name="Victor",
            last_name="Lim",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        vendor_b_user = User(
            firebase_uid="m7-p3-vendor-b",
            email="vendor.b.p3@example.com",
            username="m7_p3_vendor_b",
            first_name="Vera",
            last_name="Cruz",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        admin_user = User(
            firebase_uid="m7-p3-admin",
            email="admin.p3@example.com",
            username="m7_p3_admin",
            first_name="Sys",
            last_name="Admin",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        db.add_all(
            [
                cust_a,
                cust_b,
                cust_hold,
                suspended,
                deactivated,
                soft_deleted,
                vendor_a_user,
                vendor_b_user,
                admin_user,
            ]
        )
        db.flush()

        role = Role(
            name="sys_admin_m7_p3",
            display_name="System Admin",
            description="M7 P3",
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

        for cust in [cust_a, cust_b, cust_hold]:
            db.add(
                CustomerProfile(
                    user_id=cust.id,
                    display_name=cust.full_name,
                    verification_status=VerificationStatus.APPROVED,
                )
            )

        vendor_a = VendorProfile(
            user_id=vendor_a_user.id,
            business_name="Davao Gourmet Catering",
            business_entity_type="Sole Proprietorship",
            operating_address="Davao City",
            service_coverage="Davao Region",
            is_active=True,
        )
        vendor_b = VendorProfile(
            user_id=vendor_b_user.id,
            business_name="Unrelated Events Co",
            business_entity_type="Partnership",
            operating_address="Davao City",
            service_coverage="Davao Region",
            is_active=True,
        )
        db.add_all([vendor_a, vendor_b])
        db.flush()

        category = ServiceCategory(
            name="Catering",
            slug="catering-m7-p3",
            description="Catering services",
        )
        db.add(category)
        db.flush()

        service_a = Service(
            vendor_id=vendor_a.id,
            category_id=category.id,
            name="Grand Buffet Package",
            description="Full catering package",
            specialty="Filipino Buffet",
            pricing_method=PricingMethod.FIXED,
            starting_price=Decimal("45000.00"),
            status=ServiceStatus.ACTIVE,
            service_coverage="Davao City",
        )
        service_b = Service(
            vendor_id=vendor_b.id,
            category_id=category.id,
            name="Other Vendor Package",
            description="Other package",
            specialty="Events",
            pricing_method=PricingMethod.FIXED,
            starting_price=Decimal("30000.00"),
            status=ServiceStatus.ACTIVE,
            service_coverage="Davao City",
        )
        db.add_all([service_a, service_b])
        db.flush()

        event_a = Event(
            owner_id=cust_a.id,
            event_name="Alice Wedding",
            event_type=EventType.WEDDING,
            event_date=date.today() + timedelta(days=30),
            expected_attendees=120,
        )
        event_hold = Event(
            owner_id=cust_hold.id,
            event_name="Hold Birthday",
            event_type=EventType.BIRTHDAY,
            event_date=date.today() + timedelta(days=40),
            expected_attendees=50,
        )
        db.add_all([event_a, event_hold])
        db.flush()

        inquiry_a = ServiceInquiry(
            customer_id=cust_a.id,
            event_id=event_a.id,
            event_type=EventType.WEDDING,
            requested_categories=["catering"],
            event_date=event_a.event_date,
            event_location_summary="Davao City",
            budget_amount=Decimal("60000.00"),
            description="Need buffet catering for 120 guests",
            status=InquiryStatus.SUBMITTED,
            submitted_at=datetime.now(timezone.utc),
        )
        inquiry_hold = ServiceInquiry(
            customer_id=cust_hold.id,
            event_id=event_hold.id,
            event_type=EventType.BIRTHDAY,
            requested_categories=["catering"],
            event_date=event_hold.event_date,
            event_location_summary="Davao City",
            budget_amount=Decimal("40000.00"),
            description="Birthday catering inquiry",
            status=InquiryStatus.SUBMITTED,
            submitted_at=datetime.now(timezone.utc),
        )
        db.add_all([inquiry_a, inquiry_hold])
        db.flush()

        db.add_all(
            [
                InquiryService(
                    inquiry_id=inquiry_a.id,
                    service_id=service_a.id,
                    service_category_name="Catering",
                ),
                InquiryService(
                    inquiry_id=inquiry_hold.id,
                    service_id=service_a.id,
                    service_category_name="Catering",
                ),
            ]
        )

        booking_a = Booking(
            booking_reference="HB-M7P3-001",
            booking_type=BookingType.DIRECT,
            customer_id=cust_a.id,
            vendor_id=vendor_a.id,
            service_id=service_a.id,
            event_id=event_a.id,
            service_date=event_a.event_date,
            agreed_amount=Decimal("45000.00"),
            booking_status=BookingStatus.AWAITING_PAYMENT,
            payment_status=PaymentStatus.PENDING,
        )
        db.add(booking_a)
        db.flush()

        db.add(
            AccountRestriction(
                user_id=cust_hold.id,
                restriction_type=RestrictionType.BOOKING_HOLD,
                reason="Pending verification review",
                starts_at=datetime.now(timezone.utc) - timedelta(hours=1),
                ends_at=datetime.now(timezone.utc) + timedelta(days=2),
                is_active=True,
                issued_by_admin_id=admin.id,
            )
        )
        db.add(
            DeviceToken(
                user_id=vendor_a_user.id,
                token="fcm-vendor-a-token-p3",
                platform="android",
                is_active=True,
            )
        )
        db.commit()

        ids = {
            "cust_a_id": cust_a.id,
            "cust_a_uid": cust_a.firebase_uid,
            "cust_b_uid": cust_b.firebase_uid,
            "cust_hold_uid": cust_hold.firebase_uid,
            "suspended_uid": suspended.firebase_uid,
            "deactivated_uid": deactivated.firebase_uid,
            "deleted_uid": soft_deleted.firebase_uid,
            "vendor_a_id": vendor_a.id,
            "vendor_a_user_id": vendor_a_user.id,
            "vendor_a_uid": vendor_a_user.firebase_uid,
            "vendor_b_id": vendor_b.id,
            "vendor_b_uid": vendor_b_user.firebase_uid,
            "inquiry_a_id": inquiry_a.id,
            "inquiry_hold_id": inquiry_hold.id,
            "booking_a_id": booking_a.id,
        }

    active_uid = {"uid": ids["cust_a_uid"]}

    def override_get_db():
        with SessionLocal() as db:
            yield db

    def override_verify_token():
        return active_uid["uid"]

    def override_push_adapter():
        return push_adapter

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[verify_firebase_bearer_token] = override_verify_token
    app.dependency_overrides[get_push_notification_adapter] = override_push_adapter

    try:
        yield {
            "client": TestClient(app),
            "SessionLocal": SessionLocal,
            "active_uid": active_uid,
            "push_adapter": push_adapter,
            "ids": ids,
        }
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_inquiry_and_booking_conversation_creation_and_idempotency(phase3_env):
    client = phase3_env["client"]
    ids = phase3_env["ids"]
    active_uid = phase3_env["active_uid"]
    SessionLocal = phase3_env["SessionLocal"]

    # Customer creates conversation for inquiry
    r1 = client.post(
        "/api/conversations",
        json={"inquiry_id": str(ids["inquiry_a_id"])},
    )
    assert r1.status_code == 200, r1.text
    conv_inq = r1.json()
    assert conv_inq["inquiry_id"] == str(ids["inquiry_a_id"])
    assert conv_inq["vendor_id"] == str(ids["vendor_a_id"])
    assert conv_inq["vendor_name"] == "Davao Gourmet Catering"

    # Vendor retrieving/creating the same inquiry conversation returns the exact same record
    active_uid["uid"] = ids["vendor_a_uid"]
    r2 = client.post(
        "/api/conversations",
        json={"inquiry_id": str(ids["inquiry_a_id"])},
    )
    assert r2.status_code == 200
    assert r2.json()["id"] == conv_inq["id"]

    # Customer creates conversation for booking (separate from inquiry conversation)
    active_uid["uid"] = ids["cust_a_uid"]
    r3 = client.post(
        "/api/conversations",
        json={"booking_id": str(ids["booking_a_id"])},
    )
    assert r3.status_code == 200
    conv_book = r3.json()
    assert conv_book["booking_id"] == str(ids["booking_a_id"])
    assert conv_book["id"] != conv_inq["id"]

    # Repeated booking conversation creation is idempotent
    r4 = client.post(
        "/api/conversations",
        json={"booking_id": str(ids["booking_a_id"])},
    )
    assert r4.status_code == 200
    assert r4.json()["id"] == conv_book["id"]

    with SessionLocal() as db:
        convs = db.scalars(select(Conversation)).all()
        assert len(convs) == 2


def test_messaging_send_read_pagination_and_notifications(phase3_env):
    client = phase3_env["client"]
    ids = phase3_env["ids"]
    active_uid = phase3_env["active_uid"]
    push_adapter = phase3_env["push_adapter"]
    SessionLocal = phase3_env["SessionLocal"]

    conv = client.post(
        "/api/conversations",
        json={"booking_id": str(ids["booking_a_id"])},
    ).json()
    conv_id = conv["id"]

    # Customer sends 2 messages
    m1 = client.post(
        f"/api/conversations/{conv_id}/messages",
        json={"body": "Hello! Can we confirm the setup time?"},
    )
    assert m1.status_code == 201, m1.text
    assert m1.json()["sender_role"] == "customer"
    assert m1.json()["is_read"] is False

    m2 = client.post(
        f"/api/conversations/{conv_id}/messages",
        json={"body": "We plan to open doors at 4:00 PM."},
    )
    assert m2.status_code == 201

    # Vendor sees unread_count == 2 and NEW_MESSAGE notifications + FCM pushes
    active_uid["uid"] = ids["vendor_a_uid"]
    vendor_list = client.get("/api/conversations").json()
    assert vendor_list["total"] == 1
    assert vendor_list["items"][0]["unread_count"] == 2
    assert "4:00 PM" in vendor_list["items"][0]["last_message_preview"]

    assert len(push_adapter.calls) == 2
    assert push_adapter.calls[0]["tokens"] == ["fcm-vendor-a-token-p3"]
    assert push_adapter.calls[0]["data"]["notification_type"] == "new_message"

    with SessionLocal() as db:
        notifs = db.scalars(
            select(Notification).where(
                Notification.user_id == ids["vendor_a_user_id"],
                Notification.notification_type == NotificationType.NEW_MESSAGE,
            )
        ).all()
        assert len(notifs) == 2

    # Vendor marks incoming messages as read
    read_resp = client.patch(f"/api/conversations/{conv_id}/read")
    assert read_resp.status_code == 200
    assert read_resp.json()["updated_count"] == 2

    # Vendor unread_count is now 0
    vendor_detail = client.get(f"/api/conversations/{conv_id}").json()
    assert vendor_detail["unread_count"] == 0

    # Vendor replies; Customer preference has messages_enabled=False -> message succeeds, no notification
    with SessionLocal() as db:
        db.add(
            NotificationPreference(
                user_id=ids["cust_a_id"],
                push_enabled=True,
                booking_updates_enabled=True,
                messages_enabled=False,
                reviews_enabled=True,
            )
        )
        db.commit()

    m3 = client.post(
        f"/api/conversations/{conv_id}/messages",
        json={"body": "Setup starts at 2:00 PM sharp!"},
    )
    assert m3.status_code == 201
    assert m3.json()["sender_role"] == "vendor"

    with SessionLocal() as db:
        cust_notifs = db.scalars(
            select(Notification).where(
                Notification.user_id == ids["cust_a_id"],
                Notification.notification_type == NotificationType.NEW_MESSAGE,
            )
        ).all()
        assert len(cust_notifs) == 0

    # Customer checks message pagination (page_size=2 -> page 1 has 2 latest, page 2 has oldest)
    active_uid["uid"] = ids["cust_a_uid"]
    page1 = client.get(
        f"/api/conversations/{conv_id}/messages?page=1&page_size=2"
    ).json()
    assert page1["total"] == 3
    assert page1["has_more"] is True
    assert len(page1["items"]) == 2
    assert page1["items"][0]["body"] == "We plan to open doors at 4:00 PM."
    assert page1["items"][1]["body"] == "Setup starts at 2:00 PM sharp!"

    page2 = client.get(
        f"/api/conversations/{conv_id}/messages?page=2&page_size=2"
    ).json()
    assert page2["has_more"] is False
    assert len(page2["items"]) == 1
    assert page2["items"][0]["body"] == "Hello! Can we confirm the setup time?"


def test_authorization_idor_account_status_and_booking_hold(phase3_env):
    client = phase3_env["client"]
    ids = phase3_env["ids"]
    active_uid = phase3_env["active_uid"]

    # Create legitimate conversation for Alice & Vendor A
    conv_id = client.post(
        "/api/conversations",
        json={"booking_id": str(ids["booking_a_id"])},
    ).json()["id"]

    # Customer cannot create conversation with unrelated Vendor B on Inquiry A
    bad_vendor = client.post(
        "/api/conversations",
        json={
            "inquiry_id": str(ids["inquiry_a_id"]),
            "vendor_id": str(ids["vendor_b_id"]),
        },
    )
    assert bad_vendor.status_code == 403

    # Unrelated Customer B cannot access Alice's conversation or send messages (IDOR protection)
    active_uid["uid"] = ids["cust_b_uid"]
    assert client.get(f"/api/conversations/{conv_id}").status_code == 403
    assert client.get(f"/api/conversations/{conv_id}/messages").status_code == 403
    assert (
        client.post(
            f"/api/conversations/{conv_id}/messages",
            json={"body": "Snooping"},
        ).status_code
        == 403
    )
    assert client.patch(f"/api/conversations/{conv_id}/read").status_code == 403
    assert (
        client.post(
            "/api/conversations",
            json={"booking_id": str(ids["booking_a_id"])},
        ).status_code
        == 403
    )

    # Unrelated Vendor B cannot create conversation for Inquiry A
    active_uid["uid"] = ids["vendor_b_uid"]
    assert (
        client.post(
            "/api/conversations",
            json={"inquiry_id": str(ids["inquiry_a_id"])},
        ).status_code
        == 403
    )

    # Suspended, Deactivated, Soft-deleted accounts are blocked (403)
    for blocked_uid in [
        ids["suspended_uid"],
        ids["deactivated_uid"],
        ids["deleted_uid"],
    ]:
        active_uid["uid"] = blocked_uid
        assert client.get("/api/conversations").status_code == 403

    # Anonymous guest without auth token gets 401
    app.dependency_overrides.pop(verify_firebase_bearer_token, None)
    assert client.get("/api/conversations").status_code == 401
    app.dependency_overrides[verify_firebase_bearer_token] = lambda: active_uid["uid"]

    # BOOKING_HOLD customer CAN still access and message on their existing legitimate inquiry
    active_uid["uid"] = ids["cust_hold_uid"]
    hold_conv = client.post(
        "/api/conversations",
        json={"inquiry_id": str(ids["inquiry_hold_id"])},
    )
    assert hold_conv.status_code == 200
    hold_conv_id = hold_conv.json()["id"]
    hold_msg = client.post(
        f"/api/conversations/{hold_conv_id}/messages",
        json={"body": "Checking on my existing inquiry while on hold."},
    )
    assert hold_msg.status_code == 201


def test_message_and_conversation_input_validation(phase3_env):
    client = phase3_env["client"]
    ids = phase3_env["ids"]

    # Missing both booking_id and inquiry_id -> 422
    assert client.post("/api/conversations", json={}).status_code == 422

    conv_id = client.post(
        "/api/conversations",
        json={"booking_id": str(ids["booking_a_id"])},
    ).json()["id"]

    # Empty / whitespace-only body -> 422
    assert (
        client.post(
            f"/api/conversations/{conv_id}/messages",
            json={"body": "   "},
        ).status_code
        == 422
    )
    # Over 2000 chars -> 422
    assert (
        client.post(
            f"/api/conversations/{conv_id}/messages",
            json={"body": "x" * 2001},
        ).status_code
        == 422
    )
