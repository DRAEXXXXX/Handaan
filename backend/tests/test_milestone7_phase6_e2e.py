from __future__ import annotations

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
    ServiceStatus,
    VerificationStatus,
)
from app.models.bookings import Booking
from app.models.communications import DeviceToken, Notification, Rating
from app.models.events import Event
from app.models.identity import Administrator, CustomerProfile, Role, User
from app.models.inquiries import InquiryService, ServiceInquiry
from app.models.marketplace import Service, ServiceCategory
from app.models.vendors import VendorProfile
from app.services.push_notification_adapter import PushDeliveryResult
from main import app


class _MockPushAdapter:
    """Injectable FCM adapter capturing post-commit dispatches across M7 workflows."""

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
def phase6_e2e_env(tmp_path: Path):
    db_path = tmp_path / "milestone7_phase6_e2e.db"
    engine = create_db_engine(f"sqlite:///{db_path}")
    create_all_tables_for_tests(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    push_adapter = _MockPushAdapter()

    with SessionLocal() as db:
        customer = User(
            firebase_uid="m7-p6-customer",
            email="customer.p6@example.com",
            username="m7_p6_customer",
            first_name="Carla",
            last_name="Santos",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        other_customer = User(
            firebase_uid="m7-p6-other-cust",
            email="other.p6@example.com",
            username="m7_p6_other_cust",
            first_name="Dan",
            last_name="Ramos",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        vendor_user = User(
            firebase_uid="m7-p6-vendor",
            email="vendor.p6@example.com",
            username="m7_p6_vendor",
            first_name="Victor",
            last_name="Lim",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        other_vendor_user = User(
            firebase_uid="m7-p6-other-vendor",
            email="other.vendor.p6@example.com",
            username="m7_p6_other_vendor",
            first_name="Vera",
            last_name="Cruz",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        admin_user = User(
            firebase_uid="m7-p6-admin",
            email="admin.p6@example.com",
            username="m7_p6_admin",
            first_name="Sys",
            last_name="Admin",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        db.add_all(
            [customer, other_customer, vendor_user, other_vendor_user, admin_user]
        )
        db.flush()

        role = Role(
            name="sys_admin_m7_p6",
            display_name="System Admin",
            description="M7 P6 E2E",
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

        for cust in (customer, other_customer):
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
            service_coverage="Davao Region",
            is_active=True,
        )
        other_vendor = VendorProfile(
            user_id=other_vendor_user.id,
            business_name="Unrelated Events",
            business_entity_type="Partnership",
            operating_address="Davao City",
            service_coverage="Davao Region",
            is_active=True,
        )
        db.add_all([vendor, other_vendor])
        db.flush()

        category = ServiceCategory(
            name="Catering",
            slug="catering-m7-p6",
            description="Catering",
        )
        db.add(category)
        db.flush()

        service = Service(
            vendor_id=vendor.id,
            category_id=category.id,
            name="Fiesta Banquet",
            description="Full catering service",
            specialty="Davao Buffet",
            pricing_method=PricingMethod.FIXED,
            starting_price=Decimal("50000.00"),
            status=ServiceStatus.ACTIVE,
            service_coverage="Davao City",
        )
        db.add(service)
        db.flush()

        event = Event(
            owner_id=customer.id,
            event_name="Santos Anniversary",
            event_type=EventType.ANNIVERSARY,
            event_date=date.today() - timedelta(days=2),
            expected_attendees=80,
        )
        db.add(event)
        db.flush()

        inquiry = ServiceInquiry(
            customer_id=customer.id,
            event_id=event.id,
            event_type=EventType.ANNIVERSARY,
            requested_categories=["catering"],
            event_date=event.event_date,
            event_location_summary="Davao City",
            budget_amount=Decimal("55000.00"),
            description="Anniversary banquet",
            status=InquiryStatus.SUBMITTED,
            submitted_at=datetime.now(timezone.utc),
        )
        db.add(inquiry)
        db.flush()
        db.add(
            InquiryService(
                inquiry_id=inquiry.id,
                service_id=service.id,
                service_category_name="Catering",
            )
        )

        booking = Booking(
            booking_reference="HB-M7P6-001",
            booking_type=BookingType.DIRECT,
            customer_id=customer.id,
            vendor_id=vendor.id,
            service_id=service.id,
            event_id=event.id,
            service_date=event.event_date,
            agreed_amount=Decimal("50000.00"),
            booking_status=BookingStatus.COMPLETED,
            payment_status=PaymentStatus.PAID,
        )
        db.add(booking)
        db.flush()

        db.add_all(
            [
                DeviceToken(
                    user_id=customer.id,
                    token="fcm-p6-customer",
                    platform="android",
                    is_active=True,
                ),
                DeviceToken(
                    user_id=vendor_user.id,
                    token="fcm-p6-vendor",
                    platform="android",
                    is_active=True,
                ),
            ]
        )
        db.commit()

        ids = {
            "customer_id": customer.id,
            "customer_uid": customer.firebase_uid,
            "other_cust_uid": other_customer.firebase_uid,
            "vendor_id": vendor.id,
            "vendor_user_id": vendor_user.id,
            "vendor_uid": vendor_user.firebase_uid,
            "other_vendor_uid": other_vendor_user.firebase_uid,
            "admin_uid": admin_user.firebase_uid,
            "inquiry_id": inquiry.id,
            "booking_id": booking.id,
        }

    active_uid = {"uid": ids["customer_uid"]}

    def override_get_db():
        with SessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[verify_firebase_bearer_token] = lambda: active_uid["uid"]
    app.dependency_overrides[get_push_notification_adapter] = lambda: push_adapter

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


def test_cross_feature_workflow_a_communication_and_notifications(phase6_e2e_env):
    client = phase6_e2e_env["client"]
    ids = phase6_e2e_env["ids"]
    active_uid = phase6_e2e_env["active_uid"]
    push_adapter = phase6_e2e_env["push_adapter"]

    # Customer opens booking conversation & sends message
    conv = client.post(
        "/api/conversations",
        json={"booking_id": str(ids["booking_id"])},
    ).json()
    conv_id = conv["id"]

    msg = client.post(
        f"/api/conversations/{conv_id}/messages",
        json={"body": "Thank you for catering our anniversary!"},
    )
    assert msg.status_code == 201

    # Vendor sees unread count, notification, and FCM push; marks read and replies
    active_uid["uid"] = ids["vendor_uid"]
    assert client.get("/api/notifications/unread-count").json()["unread_count"] == 1
    assert client.get("/api/conversations").json()["items"][0]["unread_count"] == 1
    assert len(push_adapter.calls) == 1
    assert push_adapter.calls[0]["data"]["notification_type"] == "new_message"

    assert client.patch(f"/api/conversations/{conv_id}/read").json()["updated_count"] == 1
    assert (
        client.post(
            f"/api/conversations/{conv_id}/messages",
            json={"body": "Our pleasure! Hope to serve you again."},
        ).status_code
        == 201
    )

    # Customer sees reply notification and unread count
    active_uid["uid"] = ids["customer_uid"]
    assert client.get("/api/notifications/unread-count").json()["unread_count"] == 1

    # Unauthorized user gets 403 on conversation
    active_uid["uid"] = ids["other_cust_uid"]
    assert client.get(f"/api/conversations/{conv_id}").status_code == 403


def test_cross_feature_workflow_b_review_aggregation_moderation_and_response(
    phase6_e2e_env,
):
    client = phase6_e2e_env["client"]
    ids = phase6_e2e_env["ids"]
    active_uid = phase6_e2e_env["active_uid"]
    SessionLocal = phase6_e2e_env["SessionLocal"]

    # Customer submits 5-star review on COMPLETED booking
    rev = client.post(
        f"/api/bookings/{ids['booking_id']}/review",
        json={"rating_score": 5, "title": "Superb", "comment": "Everything was great!"},
    )
    assert rev.status_code == 201
    review_id = rev.json()["id"]

    # Vendor receives REVIEW_RECEIVED notification & responds
    active_uid["uid"] = ids["vendor_uid"]
    notifs = client.get("/api/notifications").json()["items"]
    assert any(n["notification_type"] == "review_received" for n in notifs)

    # Unrelated vendor cannot respond
    active_uid["uid"] = ids["other_vendor_uid"]
    assert (
        client.post(
            f"/api/reviews/{review_id}/response",
            json={"response": "Wrong vendor"},
        ).status_code
        == 403
    )

    active_uid["uid"] = ids["vendor_uid"]
    reply = client.post(
        f"/api/reviews/{review_id}/response",
        json={"response": "Thank you so much, Carla!"},
    )
    assert reply.status_code == 200
    assert reply.json()["vendor_response"] == "Thank you so much, Carla!"

    # Customer receives VENDOR_UPDATE notification and sees response in /api/reviews/my
    active_uid["uid"] = ids["customer_uid"]
    my_reviews = client.get("/api/reviews/my").json()["items"]
    assert my_reviews[0]["vendor_response"] == "Thank you so much, Carla!"
    cust_notifs = client.get("/api/notifications").json()["items"]
    assert any(n["notification_type"] == "vendor_update" for n in cust_notifs)

    # Admin hides then republishes review; Rating aggregate tracks accurately
    active_uid["uid"] = ids["admin_uid"]
    assert (
        client.patch(
            f"/api/admin/reviews/{review_id}",
            json={"is_published": False, "reason": "Temporary audit"},
        ).status_code
        == 200
    )
    with SessionLocal() as db:
        rating = db.scalar(select(Rating).where(Rating.vendor_id == ids["vendor_id"]))
        assert rating is not None and rating.total_reviews == 0

    assert (
        client.patch(
            f"/api/admin/reviews/{review_id}",
            json={"is_published": True, "reason": "Verified genuine"},
        ).status_code
        == 200
    )
    pub = client.get(f"/api/marketplace/vendors/{ids['vendor_id']}/reviews").json()
    assert pub["rating_summary"]["total_reviews"] == 1
    assert pub["items"][0]["vendor_response"] == "Thank you so much, Carla!"


def test_cross_feature_workflow_c_support_complaint_and_admin_resolution(
    phase6_e2e_env,
):
    client = phase6_e2e_env["client"]
    ids = phase6_e2e_env["ids"]
    active_uid = phase6_e2e_env["active_uid"]

    # Customer files support ticket and booking-linked complaint
    tkt_id = client.post(
        "/api/support-tickets",
        json={"subject": "Tax invoice", "description": "Need official receipt PDF."},
    ).json()["id"]
    comp_id = client.post(
        "/api/complaints",
        json={
            "booking_id": str(ids["booking_id"]),
            "subject": "Missing serving spoon",
            "description": "One chafing dish lacked a serving spoon.",
        },
    ).json()["id"]

    # Other customer cannot access either record (403 IDOR)
    active_uid["uid"] = ids["other_cust_uid"]
    assert client.get(f"/api/support-tickets/{tkt_id}").status_code == 403
    assert client.get(f"/api/complaints/{comp_id}").status_code == 403

    # Admin resolves both; customer sees updates & ADMIN_NOTICE notifications
    active_uid["uid"] = ids["admin_uid"]
    assert (
        client.patch(
            f"/api/admin/support-tickets/{tkt_id}",
            json={"status": "resolved", "resolution_notes": "Invoice emailed."},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/admin/complaints/{comp_id}",
            json={"status": "resolved", "resolution_notes": "Vendor apologized."},
        ).status_code
        == 200
    )

    active_uid["uid"] = ids["customer_uid"]
    assert client.get(f"/api/support-tickets/{tkt_id}").json()["status"] == "resolved"
    assert client.get(f"/api/complaints/{comp_id}").json()["status"] == "resolved"
    notifs = client.get("/api/notifications").json()["items"]
    admin_notices = [n for n in notifs if n["notification_type"] == "admin_notice"]
    assert len(admin_notices) == 2
