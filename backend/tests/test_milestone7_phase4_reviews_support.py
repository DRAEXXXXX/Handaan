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
from app.models.administration import AccountRestriction
from app.models.base import (
    AccountStatus,
    AdminRoleType,
    AdminStatus,
    BookingStatus,
    BookingType,
    EventType,
    NotificationType,
    PaymentStatus,
    PricingMethod,
    RestrictionType,
    ServiceStatus,
    VerificationStatus,
)
from app.models.bookings import Booking
from app.models.communications import DeviceToken, Notification, Rating, Review
from app.models.events import Event
from app.models.identity import Administrator, CustomerProfile, Role, User
from app.models.marketplace import Service, ServiceCategory
from app.models.vendors import VendorProfile
from app.services.push_notification_adapter import PushDeliveryResult
from main import app


class _MockPushAdapter:
    """Deterministic injectable FCM adapter for Phase 4 tests."""

    def __init__(self, *, should_raise: bool = False) -> None:
        self.calls: list[dict] = []
        self.should_raise = should_raise

    def send_to_tokens(
        self,
        tokens: list[str],
        *,
        title: str,
        body: str,
        data: dict[str, str] | None = None,
    ) -> PushDeliveryResult:
        if self.should_raise:
            raise RuntimeError("Simulated FCM outage")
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
def phase4_env(tmp_path: Path):
    db_path = tmp_path / "milestone7_phase4.db"
    engine = create_db_engine(f"sqlite:///{db_path}")
    create_all_tables_for_tests(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    push_adapter = _MockPushAdapter()

    with SessionLocal() as db:
        cust_a = User(
            firebase_uid="m7-p4-cust-a",
            email="cust.a.p4@example.com",
            username="m7_p4_cust_a",
            first_name="Alice",
            last_name="Reyes",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        cust_b = User(
            firebase_uid="m7-p4-cust-b",
            email="cust.b.p4@example.com",
            username="m7_p4_cust_b",
            first_name="Bob",
            last_name="Tan",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        cust_hold = User(
            firebase_uid="m7-p4-cust-hold",
            email="cust.hold.p4@example.com",
            username="m7_p4_cust_hold",
            first_name="Hold",
            last_name="Customer",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        suspended = User(
            firebase_uid="m7-p4-suspended",
            email="suspended.p4@example.com",
            username="m7_p4_suspended",
            first_name="Sus",
            last_name="User",
            account_status=AccountStatus.SUSPENDED,
            email_verified=True,
        )
        deactivated = User(
            firebase_uid="m7-p4-deactivated",
            email="deactivated.p4@example.com",
            username="m7_p4_deactivated",
            first_name="Deact",
            last_name="User",
            account_status=AccountStatus.DEACTIVATED,
            email_verified=True,
        )
        soft_deleted = User(
            firebase_uid="m7-p4-deleted",
            email="deleted.p4@example.com",
            username="m7_p4_deleted",
            first_name="Del",
            last_name="User",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
            deleted_at=datetime.now(timezone.utc),
        )
        vendor_a_user = User(
            firebase_uid="m7-p4-vendor-a",
            email="vendor.a.p4@example.com",
            username="m7_p4_vendor_a",
            first_name="Victor",
            last_name="Lim",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        vendor_b_user = User(
            firebase_uid="m7-p4-vendor-b",
            email="vendor.b.p4@example.com",
            username="m7_p4_vendor_b",
            first_name="Vera",
            last_name="Cruz",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        admin_user = User(
            firebase_uid="m7-p4-admin",
            email="admin.p4@example.com",
            username="m7_p4_admin",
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
            name="sys_admin_m7_p4",
            display_name="System Admin",
            description="M7 P4",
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
            business_name="Other Events Co",
            business_entity_type="Partnership",
            operating_address="Davao City",
            service_coverage="Davao Region",
            is_active=True,
        )
        db.add_all([vendor_a, vendor_b])
        db.flush()

        category = ServiceCategory(
            name="Catering",
            slug="catering-m7-p4",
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
        db.add(service_a)
        db.flush()

        event_a = Event(
            owner_id=cust_a.id,
            event_name="Alice Wedding",
            event_type=EventType.WEDDING,
            event_date=date.today() - timedelta(days=5),
            expected_attendees=120,
        )
        event_hold = Event(
            owner_id=cust_hold.id,
            event_name="Hold Anniversary",
            event_type=EventType.ANNIVERSARY,
            event_date=date.today() - timedelta(days=3),
            expected_attendees=40,
        )
        db.add_all([event_a, event_hold])
        db.flush()

        booking_completed = Booking(
            booking_reference="HB-M7P4-COMP",
            booking_type=BookingType.DIRECT,
            customer_id=cust_a.id,
            vendor_id=vendor_a.id,
            service_id=service_a.id,
            event_id=event_a.id,
            service_date=event_a.event_date,
            agreed_amount=Decimal("45000.00"),
            booking_status=BookingStatus.COMPLETED,
            payment_status=PaymentStatus.PAID,
        )
        booking_pending = Booking(
            booking_reference="HB-M7P4-PEND",
            booking_type=BookingType.DIRECT,
            customer_id=cust_a.id,
            vendor_id=vendor_a.id,
            service_id=service_a.id,
            event_id=event_a.id,
            service_date=date.today() + timedelta(days=20),
            agreed_amount=Decimal("45000.00"),
            booking_status=BookingStatus.CONFIRMED,
            payment_status=PaymentStatus.PAID,
        )
        booking_hold_completed = Booking(
            booking_reference="HB-M7P4-HOLD",
            booking_type=BookingType.DIRECT,
            customer_id=cust_hold.id,
            vendor_id=vendor_a.id,
            service_id=service_a.id,
            event_id=event_hold.id,
            service_date=event_hold.event_date,
            agreed_amount=Decimal("25000.00"),
            booking_status=BookingStatus.COMPLETED,
            payment_status=PaymentStatus.PAID,
        )
        db.add_all([booking_completed, booking_pending, booking_hold_completed])
        db.flush()

        db.add(
            AccountRestriction(
                user_id=cust_hold.id,
                restriction_type=RestrictionType.BOOKING_HOLD,
                reason="Pending verification check",
                starts_at=datetime.now(timezone.utc) - timedelta(hours=1),
                ends_at=datetime.now(timezone.utc) + timedelta(days=2),
                is_active=True,
                issued_by_admin_id=admin.id,
            )
        )
        db.add_all(
            [
                DeviceToken(
                    user_id=vendor_a_user.id,
                    token="fcm-vendor-a-p4",
                    platform="android",
                    is_active=True,
                ),
                DeviceToken(
                    user_id=cust_a.id,
                    token="fcm-cust-a-p4",
                    platform="android",
                    is_active=True,
                ),
            ]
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
            "vendor_b_uid": vendor_b_user.firebase_uid,
            "admin_uid": admin_user.firebase_uid,
            "booking_completed_id": booking_completed.id,
            "booking_pending_id": booking_pending.id,
            "booking_hold_completed_id": booking_hold_completed.id,
        }

    active_uid = {"uid": ids["cust_a_uid"]}

    def override_get_db():
        with SessionLocal() as db:
            yield db

    def override_verify_token():
        return active_uid["uid"]

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[verify_firebase_bearer_token] = override_verify_token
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


def test_review_submission_rating_aggregation_and_moderation(phase4_env):
    client = phase4_env["client"]
    ids = phase4_env["ids"]
    active_uid = phase4_env["active_uid"]
    push_adapter = phase4_env["push_adapter"]
    SessionLocal = phase4_env["SessionLocal"]

    # Ineligible non-completed booking rejected
    ineligible = client.post(
        f"/api/bookings/{ids['booking_pending_id']}/review",
        json={"rating_score": 5, "comment": "Not completed yet"},
    )
    assert ineligible.status_code == 400

    # Invalid rating score / empty comment rejected (422)
    assert (
        client.post(
            f"/api/bookings/{ids['booking_completed_id']}/review",
            json={"rating_score": 6, "comment": "Too high"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/bookings/{ids['booking_completed_id']}/review",
            json={"rating_score": 5, "comment": "   "},
        ).status_code
        == 422
    )

    # Another customer cannot review Alice's booking
    active_uid["uid"] = ids["cust_b_uid"]
    assert (
        client.post(
            f"/api/bookings/{ids['booking_completed_id']}/review",
            json={"rating_score": 5, "comment": "Not my booking"},
        ).status_code
        == 403
    )

    # Alice submits valid 5-star review
    active_uid["uid"] = ids["cust_a_uid"]
    r1 = client.post(
        f"/api/bookings/{ids['booking_completed_id']}/review",
        json={
            "rating_score": 5,
            "title": "Outstanding service",
            "comment": "Food was hot and setup was on time.",
        },
    )
    assert r1.status_code == 201, r1.text
    review_id = r1.json()["id"]
    assert r1.json()["rating_score"] == 5
    assert r1.json()["is_published"] is True

    # Duplicate review for same booking rejected (409)
    dup = client.post(
        f"/api/bookings/{ids['booking_completed_id']}/review",
        json={"rating_score": 4, "comment": "Duplicate attempt"},
    )
    assert dup.status_code == 409

    # Vendor received REVIEW_RECEIVED notification + FCM push
    assert len(push_adapter.calls) == 1
    assert push_adapter.calls[0]["data"]["notification_type"] == "review_received"
    with SessionLocal() as db:
        rating = db.scalar(
            select(Rating).where(Rating.vendor_id == ids["vendor_a_id"])
        )
        assert rating is not None
        assert rating.average_score == Decimal("5.00")
        assert rating.total_reviews == 1
        assert rating.five_star_count == 1

    # Public feed returns published review without auth
    app.dependency_overrides.pop(verify_firebase_bearer_token, None)
    pub = client.get(f"/api/marketplace/vendors/{ids['vendor_a_id']}/reviews")
    assert pub.status_code == 200
    assert pub.json()["rating_summary"]["total_reviews"] == 1
    assert len(pub.json()["items"]) == 1
    app.dependency_overrides[verify_firebase_bearer_token] = lambda: active_uid["uid"]

    # Admin hides review -> RatingAggregationService resets summary to 0
    active_uid["uid"] = ids["admin_uid"]
    mod = client.patch(
        f"/api/admin/reviews/{review_id}",
        json={"is_published": False, "reason": "Flagged for check"},
    )
    assert mod.status_code == 200, mod.text
    pub_after_hide = client.get(
        f"/api/marketplace/vendors/{ids['vendor_a_id']}/reviews"
    ).json()
    assert pub_after_hide["rating_summary"]["total_reviews"] == 0
    assert pub_after_hide["items"] == []


def test_vendor_review_response_authorization_and_fcm_failure_safety(phase4_env):
    client = phase4_env["client"]
    ids = phase4_env["ids"]
    active_uid = phase4_env["active_uid"]
    push_adapter = phase4_env["push_adapter"]
    SessionLocal = phase4_env["SessionLocal"]

    review_id = client.post(
        f"/api/bookings/{ids['booking_completed_id']}/review",
        json={"rating_score": 4, "comment": "Great buffet!"},
    ).json()["id"]

    # Unrelated Vendor B cannot respond (403)
    active_uid["uid"] = ids["vendor_b_uid"]
    assert (
        client.post(
            f"/api/reviews/{review_id}/response",
            json={"response": "Wrong vendor"},
        ).status_code
        == 403
    )

    # Customer cannot respond (403)
    active_uid["uid"] = ids["cust_a_uid"]
    assert (
        client.post(
            f"/api/reviews/{review_id}/response",
            json={"response": "Customer reply"},
        ).status_code
        == 403
    )

    # Vendor A responds even if FCM throws -> DB write still succeeds
    active_uid["uid"] = ids["vendor_a_uid"]
    push_adapter.should_raise = True
    resp = client.post(
        f"/api/reviews/{review_id}/response",
        json={"response": "Thank you for trusting Davao Gourmet Catering!"},
    )
    assert resp.status_code == 200, resp.text
    assert (
        resp.json()["vendor_response"]
        == "Thank you for trusting Davao Gourmet Catering!"
    )
    assert resp.json()["vendor_responded_at"] is not None

    # Duplicate response rejected (409)
    assert (
        client.post(
            f"/api/reviews/{review_id}/response",
            json={"response": "Second reply"},
        ).status_code
        == 409
    )

    with SessionLocal() as db:
        cust_notif = db.scalar(
            select(Notification).where(
                Notification.user_id == ids["cust_a_id"],
                Notification.notification_type == NotificationType.VENDOR_UPDATE,
            )
        )
        assert cust_notif is not None


def test_support_tickets_complaints_idor_and_admin_updates(phase4_env):
    client = phase4_env["client"]
    ids = phase4_env["ids"]
    active_uid = phase4_env["active_uid"]

    # Customer submits support ticket
    t_resp = client.post(
        "/api/support-tickets",
        json={
            "subject": "Need invoice copy",
            "description": "Please send a PDF copy of my booking receipt.",
            "priority": "medium",
        },
    )
    assert t_resp.status_code == 201, t_resp.text
    ticket_id = t_resp.json()["id"]
    assert t_resp.json()["ticket_reference"].startswith("TKT-")

    # Customer submits complaint tied to their booking
    c_resp = client.post(
        "/api/complaints",
        json={
            "booking_id": str(ids["booking_completed_id"]),
            "subject": "Late arrival by 20 mins",
            "description": "Setup team arrived slightly after agreed call time.",
        },
    )
    assert c_resp.status_code == 201, c_resp.text
    complaint_id = c_resp.json()["id"]
    assert c_resp.json()["against_user_id"] == str(ids["vendor_a_user_id"])

    # Arbitrary against_user_id without booking_id rejected (400)
    assert (
        client.post(
            "/api/complaints",
            json={
                "against_user_id": str(ids["vendor_a_user_id"]),
                "subject": "Random complaint",
                "description": "No booking attached here.",
            },
        ).status_code
        == 400
    )

    # Customer B cannot read Alice's ticket or complaint (IDOR 403), nor file on Alice's booking
    active_uid["uid"] = ids["cust_b_uid"]
    assert client.get(f"/api/support-tickets/{ticket_id}").status_code == 403
    assert client.get(f"/api/complaints/{complaint_id}").status_code == 403
    assert (
        client.post(
            "/api/complaints",
            json={
                "booking_id": str(ids["booking_completed_id"]),
                "subject": "Fake dispute",
                "description": "Trying to file on someone else's booking.",
            },
        ).status_code
        == 403
    )

    # Non-admin cannot access admin support endpoints
    assert client.get("/api/admin/support-tickets").status_code == 403

    # Admin updates ticket status & resolution notes
    active_uid["uid"] = ids["admin_uid"]
    upd = client.patch(
        f"/api/admin/support-tickets/{ticket_id}",
        json={
            "assign_to_me": True,
            "status": "resolved",
            "resolution_notes": "Receipt sent to your verified email.",
        },
    )
    assert upd.status_code == 200, upd.text

    # Alice sees resolved status & resolution notes
    active_uid["uid"] = ids["cust_a_uid"]
    alice_ticket = client.get(f"/api/support-tickets/{ticket_id}").json()
    assert alice_ticket["status"] == "resolved"
    assert alice_ticket["resolution_notes"] == "Receipt sent to your verified email."


def test_account_status_restrictions_and_booking_hold_preservation(phase4_env):
    client = phase4_env["client"]
    ids = phase4_env["ids"]
    active_uid = phase4_env["active_uid"]

    # Blocked accounts cannot submit or read private tickets/reviews
    for blocked_uid in [
        ids["suspended_uid"],
        ids["deactivated_uid"],
        ids["deleted_uid"],
    ]:
        active_uid["uid"] = blocked_uid
        assert client.get("/api/support-tickets").status_code == 403
        assert client.get("/api/reviews/my").status_code == 403

    # Anonymous guest gets 401 on private endpoints
    app.dependency_overrides.pop(verify_firebase_bearer_token, None)
    assert client.get("/api/support-tickets").status_code == 401
    assert client.get("/api/reviews/my").status_code == 401
    app.dependency_overrides[verify_firebase_bearer_token] = lambda: active_uid["uid"]

    # BOOKING_HOLD customer CAN review completed booking and file support ticket
    active_uid["uid"] = ids["cust_hold_uid"]
    hold_rev = client.post(
        f"/api/bookings/{ids['booking_hold_completed_id']}/review",
        json={"rating_score": 5, "comment": "Completed before hold."},
    )
    assert hold_rev.status_code == 201
    hold_tkt = client.post(
        "/api/support-tickets",
        json={
            "subject": "Appeal booking hold",
            "description": "Submitted updated verification document.",
        },
    )
    assert hold_tkt.status_code == 201
