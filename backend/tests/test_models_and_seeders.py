import uuid
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.database.connection import create_db_engine
from app.database.init_db import create_all_tables_for_tests
from app.models.base import (
    AccountStatus,
    AdminRoleType,
    AdminStatus,
    BookingStatus,
    PaymentStatus,
    VendorApplicationStatus,
    VerificationStatus,
)
from app.models.bookings import Booking
from app.models.communications import Review
from app.models.events import Event
from app.models.identity import Administrator, CustomerProfile, User
from app.models.inquiries import Quotation
from app.models.transactions import PaymentWebhook
from app.models.vendors import VendorApplication, VendorProfile
from app.scripts.seeders.reset_seed_data import reset_seed_data
from app.scripts.seeders.seed_all import seed_all
from app.scripts.seeders.seeder_utils import (
    ensure_safe_seed_environment,
    get_dev_seed_password,
)


@pytest.fixture()
def db_session():
    eng = create_db_engine("sqlite:///:memory:")
    create_all_tables_for_tests(eng)
    factory = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    session = factory()
    try:
        yield session
    finally:
        session.close()
        eng.dispose()


def test_seed_all_is_idempotent_and_populates_six_dev_accounts(db_session):
    first = seed_all(db_session)
    db_session.commit()
    assert first.created > 0
    assert first.failed == 0

    second = seed_all(db_session)
    db_session.commit()
    assert second.created == 0
    assert second.failed == 0
    assert second.details["users"] == 6

    # 1. Super Admin
    super_user = db_session.scalar(
        select(User).where(User.email == "superadmin@handaan.local")
    )
    assert super_user is not None
    assert super_user.administrator is not None
    assert super_user.administrator.admin_role == AdminRoleType.SUPER_ADMIN
    assert super_user.administrator.status == AdminStatus.ACTIVE

    # 2. System Admin
    sys_user = db_session.scalar(
        select(User).where(User.email == "admin@handaan.local")
    )
    assert sys_user is not None
    assert sys_user.administrator is not None
    assert sys_user.administrator.admin_role == AdminRoleType.SYSTEM_ADMIN
    assert sys_user.administrator.status == AdminStatus.ACTIVE

    # 3. Unverified Customer
    cust_user = db_session.scalar(
        select(User).where(User.email == "customer@handaan.local")
    )
    assert cust_user is not None
    assert cust_user.account_status == AccountStatus.UNVERIFIED
    assert cust_user.customer_profile is not None
    assert (
        cust_user.customer_profile.verification_status
        == VerificationStatus.UNVERIFIED
    )

    # 4. Verified Customer
    ver_user = db_session.scalar(
        select(User).where(User.email == "verified@handaan.local")
    )
    assert ver_user is not None
    assert ver_user.customer_profile is not None
    assert (
        ver_user.customer_profile.verification_status
        == VerificationStatus.APPROVED
    )

    # 5. Vendor Applicant (Under Review)
    app_user = db_session.scalar(
        select(User).where(User.email == "applicant@handaan.local")
    )
    assert app_user is not None
    assert app_user.customer_profile is not None
    assert (
        app_user.customer_profile.verification_status
        == VerificationStatus.APPROVED
    )
    assert len(app_user.vendor_applications) == 1
    assert (
        app_user.vendor_applications[0].application_status
        == VendorApplicationStatus.UNDER_REVIEW
    )
    assert app_user.vendor_profile is None

    # 6. Approved Vendor (Customer + Vendor sharing same User)
    ven_user = db_session.scalar(
        select(User).where(User.email == "vendor@handaan.local")
    )
    assert ven_user is not None
    assert ven_user.customer_profile is not None
    assert (
        ven_user.customer_profile.verification_status
        == VerificationStatus.APPROVED
    )
    assert ven_user.vendor_profile is not None
    assert ven_user.vendor_profile.is_active is True
    assert len(ven_user.vendor_applications) == 1
    assert (
        ven_user.vendor_applications[0].application_status
        == VendorApplicationStatus.APPROVED
    )


def test_uniqueness_and_foreign_key_constraints(db_session):
    seed_all(db_session)
    db_session.commit()

    # Duplicate email must fail
    db_session.add(
        User(
            email="verified@handaan.local",
            username="another_unique_user",
            first_name="Dup",
            last_name="Email",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Duplicate gateway_event_id on PaymentWebhook must fail
    db_session.add(
        PaymentWebhook(
            gateway_name="xendit",
            gateway_event_id="xnd_evt_seed_0001",
            event_type="invoice.paid",
            payload_snapshot={},
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Invalid foreign key on CustomerProfile must fail
    db_session.add(
        CustomerProfile(
            user_id=uuid.uuid4(),
            display_name="Orphan",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Duplicate review for same booking + customer must fail
    booking = db_session.scalar(
        select(Booking).where(Booking.booking_reference == "BK-2027-0001")
    )
    assert booking is not None
    db_session.add(
        Review(
            booking_id=booking.id,
            customer_id=booking.customer_id,
            vendor_id=booking.vendor_id,
            rating_score=4,
            title="Duplicate review attempt",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_reset_seed_data_preserves_non_seed_users(db_session):
    seed_all(db_session)
    db_session.commit()

    real_user = User(
        firebase_uid="real_prod_uid_001",
        email="realuser@example.com",
        username="realuser",
        first_name="Real",
        last_name="Customer",
        is_seed_data=False,
    )
    db_session.add(real_user)
    db_session.commit()

    deleted = reset_seed_data(db_session)
    db_session.commit()

    assert deleted.get("users") == 6
    assert db_session.scalar(select(func.count(User.id))) == 1
    remaining = db_session.scalar(select(User))
    assert remaining is not None
    assert remaining.email == "realuser@example.com"


def test_seed_all_updates_placeholder_firebase_uid_without_duplicates(
    db_session, monkeypatch
):
    seed_all(db_session)
    db_session.commit()

    def _mock_uid(*, email, display_name, seed_key, custom_claims=None):
        return f"real_uid_{email.split('@')[0]}"

    monkeypatch.setattr("app.scripts.seeders.seed_admins.resolve_dev_firebase_uid", _mock_uid)
    monkeypatch.setattr("app.scripts.seeders.seed_customers.resolve_dev_firebase_uid", _mock_uid)
    monkeypatch.setattr("app.scripts.seeders.seed_vendors.resolve_dev_firebase_uid", _mock_uid)

    second = seed_all(db_session)
    db_session.commit()

    assert second.details["users"] == 6
    super_user = db_session.scalar(
        select(User).where(User.email == "superadmin@handaan.local")
    )
    assert super_user is not None
    assert super_user.firebase_uid == "real_uid_superadmin"


def test_seeder_refuses_production_environment(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    get_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="production"):
            ensure_safe_seed_environment()
        with pytest.raises(RuntimeError, match="production"):
            get_dev_seed_password("superadmin@handaan.local")
    finally:
        monkeypatch.delenv("APP_ENV", raising=False)
        get_settings.cache_clear()
