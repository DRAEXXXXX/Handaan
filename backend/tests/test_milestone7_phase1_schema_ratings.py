from __future__ import annotations

import io
import sqlite3
from contextlib import redirect_stdout
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.core.config import BACKEND_ROOT
from app.database.connection import create_db_engine
from app.database.init_db import create_all_tables_for_tests
from app.models.administration import Consent, Policy
from app.models.base import (
    AccountStatus,
    AdminRoleType,
    AdminStatus,
    BookingStatus,
    BookingType,
    EventStatus,
    EventType,
    InquiryStatus,
    NotificationType,
    PaymentStatus,
    PricingMethod,
    ServiceStatus,
)
from app.models.bookings import Booking
from app.models.communications import (
    Conversation,
    DeviceToken,
    Notification,
    NotificationPreference,
    Rating,
    Review,
)
from app.models.events import Event
from app.models.identity import Administrator, Permission, Role, RolePermission, User
from app.models.inquiries import ServiceInquiry
from app.models.marketplace import Service, ServiceCategory
from app.models.vendors import VendorProfile
from app.schemas.admin_operations import AdminReviewModerationRequest
from app.services.admin_authorization import actor_from_administrator
from app.services.rating_aggregation_service import RatingAggregationService
from app.services.system_admin_service import SystemAdminService


@pytest.fixture()
def phase1_db(tmp_path: Path):
    db_path = tmp_path / "milestone7_phase1.db"
    engine = create_db_engine(f"sqlite:///{db_path}")
    create_all_tables_for_tests(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    try:
        yield SessionLocal
    finally:
        engine.dispose()


def _create_base_actors(db):
    customer1 = User(
        firebase_uid="m7-p1-cust-1",
        email="cust1.m7@example.com",
        username="m7_cust_1",
        first_name="Ana",
        last_name="Reyes",
        account_status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    customer2 = User(
        firebase_uid="m7-p1-cust-2",
        email="cust2.m7@example.com",
        username="m7_cust_2",
        first_name="Ben",
        last_name="Cruz",
        account_status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    vendor_user = User(
        firebase_uid="m7-p1-vendor-1",
        email="vendor1.m7@example.com",
        username="m7_vendor_1",
        first_name="Carla",
        last_name="Dizon",
        account_status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    admin_user = User(
        firebase_uid="m7-p1-admin-1",
        email="sysadmin.m7@example.com",
        username="m7_sysadmin_1",
        first_name="System",
        last_name="Admin",
        account_status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    db.add_all([customer1, customer2, vendor_user, admin_user])
    db.flush()

    role = Role(
        name="system_admin_m7_p1",
        display_name="System Admin",
        description="System Admin M7 Phase 1",
    )
    perm = Permission(
        code="manage_support",
        name="Manage Support",
        description="Manage support and reviews",
    )
    db.add_all([role, perm])
    db.flush()
    db.add(RolePermission(role_id=role.id, permission_id=perm.id))

    admin = Administrator(
        user_id=admin_user.id,
        role_id=role.id,
        admin_role=AdminRoleType.SYSTEM_ADMIN,
        status=AdminStatus.ACTIVE,
    )
    vendor = VendorProfile(
        user_id=vendor_user.id,
        business_name="Davao Prime Events",
        business_entity_type="Sole Proprietorship",
        operating_address="Davao City",
        service_coverage="Davao City",
        is_active=True,
    )
    cat = ServiceCategory(
        name="Catering",
        slug="catering-m7-p1",
        is_active=True,
    )
    db.add_all([admin, vendor, cat])
    db.flush()

    service = Service(
        vendor_id=vendor.id,
        category_id=cat.id,
        name="Davao Fiesta Package",
        description="Complete banquet service",
        specialty="Buffet",
        starting_price=Decimal("500.00"),
        pricing_method=PricingMethod.PER_PERSON,
        status=ServiceStatus.ACTIVE,
        service_coverage="Davao City",
    )
    db.add(service)
    db.flush()

    event = Event(
        owner_id=customer1.id,
        event_name="Anniversary",
        event_type=EventType.WEDDING,
        event_date=date.today() + timedelta(days=20),
        expected_attendees=100,
        status=EventStatus.PLANNING,
    )
    db.add(event)
    db.flush()

    booking1 = Booking(
        booking_reference="BK-M7-01",
        booking_type=BookingType.DIRECT,
        customer_id=customer1.id,
        vendor_id=vendor.id,
        service_id=service.id,
        event_id=event.id,
        service_date=date.today() + timedelta(days=20),
        agreed_amount=Decimal("50000.00"),
        currency="PHP",
        payment_status=PaymentStatus.PAID,
        booking_status=BookingStatus.COMPLETED,
    )
    booking2 = Booking(
        booking_reference="BK-M7-02",
        booking_type=BookingType.DIRECT,
        customer_id=customer2.id,
        vendor_id=vendor.id,
        service_id=service.id,
        event_id=event.id,
        service_date=date.today() + timedelta(days=21),
        agreed_amount=Decimal("50000.00"),
        currency="PHP",
        payment_status=PaymentStatus.PAID,
        booking_status=BookingStatus.COMPLETED,
    )
    booking3 = Booking(
        booking_reference="BK-M7-03",
        booking_type=BookingType.DIRECT,
        customer_id=customer1.id,
        vendor_id=vendor.id,
        service_id=service.id,
        event_id=event.id,
        service_date=date.today() + timedelta(days=22),
        agreed_amount=Decimal("50000.00"),
        currency="PHP",
        payment_status=PaymentStatus.PAID,
        booking_status=BookingStatus.COMPLETED,
    )
    inquiry = ServiceInquiry(
        customer_id=customer1.id,
        event_id=event.id,
        event_type=EventType.WEDDING,
        event_date=date.today() + timedelta(days=25),
        event_location_summary="Davao City",
        description="Wedding catering inquiry",
        status=InquiryStatus.SUBMITTED,
    )
    db.add_all([booking1, booking2, booking3, inquiry])
    db.flush()
    return customer1, customer2, vendor, admin_user, admin, booking1, booking2, booking3, inquiry


def test_device_token_preferences_review_extensions_and_enum_compatibility(
    phase1_db,
) -> None:
    with phase1_db() as db:
        customer1, customer2, vendor, _, _, booking1, _, _, _ = _create_base_actors(db)

        # DeviceToken creation and uniqueness enforcement
        tok1 = DeviceToken(
            user_id=customer1.id,
            token="fcm-token-unique-001",
            platform="android",
        )
        db.add(tok1)
        db.commit()
        assert tok1.is_active is True
        assert tok1.last_seen_at is not None

        db.add(
            DeviceToken(
                user_id=customer2.id,
                token="fcm-token-unique-001",
                platform="ios",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        # NotificationPreference defaults & independence from marketing Consent
        pref = NotificationPreference(user_id=customer1.id)
        policy = Policy(
            policy_type="marketing_promotions",
            version="2026.1",
            title="Promotional Emails",
            content_summary="Opt-in promotional updates",
            is_active=True,
        )
        db.add(policy)
        db.flush()
        marketing_consent = Consent(
            user_id=customer1.id,
            policy_id=policy.id,
            consent_given=False,
        )
        db.add_all([pref, marketing_consent])
        db.commit()

        assert pref.push_enabled is True
        assert pref.in_app_enabled is True
        assert pref.booking_updates_enabled is True
        assert pref.messages_enabled is True
        assert pref.reviews_enabled is True
        assert marketing_consent.consent_given is False

        # Review vendor_response fields & NotificationType enum values
        now = datetime.now(timezone.utc)
        review = Review(
            booking_id=booking1.id,
            customer_id=customer1.id,
            vendor_id=vendor.id,
            rating_score=5,
            title="Great service",
            comment="Very punctual!",
            is_published=True,
            vendor_response="Thank you for trusting Davao Prime Events!",
            vendor_responded_at=now,
        )
        notif_msg = Notification(
            user_id=customer1.id,
            notification_type=NotificationType.NEW_MESSAGE,
            title="New Message",
            body="Vendor sent a reply",
        )
        notif_rev = Notification(
            user_id=vendor.user_id,
            notification_type=NotificationType.REVIEW_RECEIVED,
            title="New Review",
            body="You received a 5-star review",
        )
        notif_legacy = Notification(
            user_id=customer1.id,
            notification_type=NotificationType.BOOKING_UPDATE,
            title="Booking Confirmed",
            body="Legacy enum preserved",
        )
        db.add_all([review, notif_msg, notif_rev, notif_legacy])
        db.commit()

        saved_review = db.scalar(select(Review).where(Review.id == review.id))
        assert saved_review is not None
        assert saved_review.vendor_response == "Thank you for trusting Davao Prime Events!"
        assert saved_review.vendor_responded_at is not None


def test_conversation_uniqueness_for_bookings_inquiries_and_nullable_threads(
    phase1_db,
) -> None:
    with phase1_db() as db:
        customer1, _, vendor, _, _, booking1, _, _, inquiry = _create_base_actors(db)

        # Multiple general conversations with NULL booking_id/inquiry_id are allowed
        c_gen1 = Conversation(
            customer_id=customer1.id,
            vendor_id=vendor.id,
            subject="General Question 1",
        )
        c_gen2 = Conversation(
            customer_id=customer1.id,
            vendor_id=vendor.id,
            subject="General Question 2",
        )
        c_bk = Conversation(
            customer_id=customer1.id,
            vendor_id=vendor.id,
            booking_id=booking1.id,
            subject="Booking Thread",
        )
        c_inq = Conversation(
            customer_id=customer1.id,
            vendor_id=vendor.id,
            inquiry_id=inquiry.id,
            subject="Inquiry Thread",
        )
        db.add_all([c_gen1, c_gen2, c_bk, c_inq])
        db.commit()

        # Duplicate booking conversation rejected
        db.add(
            Conversation(
                customer_id=customer1.id,
                vendor_id=vendor.id,
                booking_id=booking1.id,
                subject="Duplicate Booking Thread",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        # Duplicate inquiry conversation rejected
        db.add(
            Conversation(
                customer_id=customer1.id,
                vendor_id=vendor.id,
                inquiry_id=inquiry.id,
                subject="Duplicate Inquiry Thread",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()


def test_rating_aggregation_and_moderate_review_recalculation(
    phase1_db,
) -> None:
    with phase1_db() as db:
        customer1, customer2, vendor, admin_user, admin, booking1, booking2, booking3, _ = (
            _create_base_actors(db)
        )
        agg = RatingAggregationService(db)

        # Zero published reviews
        empty_rating = agg.recalculate_vendor_rating(vendor.id)
        db.commit()
        assert empty_rating.average_score == Decimal("0.00")
        assert empty_rating.total_reviews == 0
        assert empty_rating.five_star_count == 0
        assert vendor.average_rating == Decimal("0.00")
        assert vendor.total_reviews == 0

        # Add 2 published reviews (5 and 4) and 1 unpublished review (1)
        r1 = Review(
            booking_id=booking1.id,
            customer_id=customer1.id,
            vendor_id=vendor.id,
            rating_score=5,
            comment="Excellent",
            is_published=True,
        )
        r2 = Review(
            booking_id=booking2.id,
            customer_id=customer2.id,
            vendor_id=vendor.id,
            rating_score=4,
            comment="Good",
            is_published=True,
        )
        r3 = Review(
            booking_id=booking3.id,
            customer_id=customer1.id,
            vendor_id=vendor.id,
            rating_score=1,
            comment="Unpublished spam",
            is_published=False,
        )
        db.add_all([r1, r2, r3])
        db.flush()

        rating = agg.recalculate_vendor_rating(vendor.id)
        db.commit()
        assert rating.total_reviews == 2
        assert rating.average_score == Decimal("4.50")
        assert rating.five_star_count == 1
        assert rating.four_star_count == 1
        assert rating.one_star_count == 0
        assert vendor.average_rating == Decimal("4.50")
        assert vendor.total_reviews == 2

        # SystemAdminService.moderate_review hides r2 -> average becomes 5.00 (1 review)
        sys_admin = SystemAdminService(db)
        actor = actor_from_administrator(admin, permissions=("manage_support",))
        sys_admin.moderate_review(
            actor,
            r2.id,
            AdminReviewModerationRequest(
                is_published=False,
                reason="Hidden for moderation review",
            ),
        )
        db.refresh(vendor)
        db.refresh(rating)
        assert rating.total_reviews == 1
        assert rating.average_score == Decimal("5.00")
        assert rating.four_star_count == 0
        assert vendor.average_rating == Decimal("5.00")
        assert vendor.total_reviews == 1

        # Hide r1 too -> zero published reviews
        sys_admin.moderate_review(
            actor,
            r1.id,
            AdminReviewModerationRequest(
                is_published=False,
                reason="Temporarily hidden",
            ),
        )
        db.refresh(vendor)
        db.refresh(rating)
        assert rating.total_reviews == 0
        assert rating.average_score == Decimal("0.00")
        assert vendor.average_rating == Decimal("0.00")
        assert vendor.total_reviews == 0

        # Republish r1 and r3 -> (5 + 1) / 2 = 3.00
        sys_admin.moderate_review(
            actor,
            r1.id,
            AdminReviewModerationRequest(
                is_published=True,
                reason="Verified authentic",
            ),
        )
        sys_admin.moderate_review(
            actor,
            r3.id,
            AdminReviewModerationRequest(
                is_published=True,
                reason="Restored after appeal",
            ),
        )
        db.refresh(vendor)
        db.refresh(rating)
        assert rating.total_reviews == 2
        assert rating.average_score == Decimal("3.00")
        assert rating.five_star_count == 1
        assert rating.one_star_count == 1
        assert vendor.average_rating == Decimal("3.00")
        assert vendor.total_reviews == 2


def test_phase1_alembic_migration_upgrade_downgrade_roundtrip_and_postgres_ddl(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_file = tmp_path / "alembic_m7_phase1.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(cfg, "a7c3d9e2f408")
    engine = create_db_engine(db_url)
    assert "device_tokens" not in inspect(engine).get_table_names()
    engine.dispose()

    command.upgrade(cfg, "head")
    engine = create_db_engine(db_url)
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    assert "device_tokens" in tables
    assert "notification_preferences" in tables
    review_cols = {col["name"] for col in insp.get_columns("reviews")}
    assert {"vendor_response", "vendor_responded_at"}.issubset(review_cols)
    conv_indexes = {idx["name"] for idx in insp.get_indexes("conversations")}
    assert {"uq_conversations_booking_id", "uq_conversations_inquiry_id"}.issubset(
        conv_indexes
    )
    engine.dispose()

    command.downgrade(cfg, "a7c3d9e2f408")
    engine = create_db_engine(db_url)
    insp = inspect(engine)
    tables_down = set(insp.get_table_names())
    assert "device_tokens" not in tables_down
    assert "notification_preferences" not in tables_down
    review_cols_down = {col["name"] for col in insp.get_columns("reviews")}
    assert "vendor_response" not in review_cols_down
    engine.dispose()

    command.upgrade(cfg, "b8d4e1f3a509")
    conn = sqlite3.connect(db_file)
    row = conn.execute("SELECT version_num FROM alembic_version").fetchone()
    conn.close()
    assert row is not None and row[0] == "b8d4e1f3a509"

    # PostgreSQL offline DDL generation
    pg_cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    pg_cfg.set_main_option(
        "sqlalchemy.url",
        "postgresql+psycopg://handaan:handaan@localhost:5432/handaan_test",
    )
    up_buf = io.StringIO()
    with redirect_stdout(up_buf):
        command.upgrade(pg_cfg, "a7c3d9e2f408:b8d4e1f3a509", sql=True)
    up_sql = up_buf.getvalue()
    assert "CREATE TABLE device_tokens" in up_sql
    assert "CREATE TABLE notification_preferences" in up_sql
    assert "uq_conversations_booking_id" in up_sql

    down_buf = io.StringIO()
    with redirect_stdout(down_buf):
        command.downgrade(pg_cfg, "b8d4e1f3a509:a7c3d9e2f408", sql=True)
    down_sql = down_buf.getvalue()
    assert "DROP TABLE device_tokens" in down_sql
    assert "DROP TABLE notification_preferences" in down_sql
