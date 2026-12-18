from __future__ import annotations

import hashlib
import sqlite3
import uuid
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select
from sqlalchemy.orm import sessionmaker

from app.api.dependencies import (
    get_slm_discovery_adapter,
    verify_firebase_bearer_token,
)
from app.core.config import BACKEND_ROOT, Settings
from app.database.connection import create_db_engine
from app.database.init_db import create_all_tables_for_tests
from app.database.session import get_db
from app.models.base import (
    AccountStatus,
    BookingStatus,
    BookingType,
    EventStatus,
    EventType,
    PaymentStatus,
    PricingMethod,
    ServiceStatus,
)
from app.models.bookings import Booking
from app.models.events import Event
from app.models.identity import User
from app.models.marketplace import (
    DiscoveryQueryLog,
    Service,
    ServiceAvailability,
    ServiceCategory,
    ServiceLocation,
    ServicePricing,
)
from app.models.vendors import VendorProfile
from app.schemas.ai_discovery import AiExtractedBrief
from app.services.slm_adapter import (
    ExtractionResult,
    HttpOpenSourceSlmAdapter,
    SlmProviderUnavailableError,
)
from main import app


class _StubBriefAdapter:
    """Deterministic injectable SLM adapter returning a pre-configured brief."""

    def __init__(self, brief: AiExtractedBrief) -> None:
        self._brief = brief

    def extract_event_brief(
        self,
        query: str,
        *,
        reference_date: date | None = None,
    ) -> ExtractionResult:
        return ExtractionResult(
            brief=self._brief,
            extraction_mode="slm",
            provider_name="ollama",
            model_name="qwen2.5:7b-instruct",
            fallback_reason=None,
        )


class _StrictUnavailableAdapter:
    """Stub adapter simulating a strict SLM outage."""

    def extract_event_brief(
        self,
        query: str,
        *,
        reference_date: date | None = None,
    ) -> ExtractionResult:
        raise SlmProviderUnavailableError("Local SLM service unavailable.")


@pytest.fixture()
def phase2_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "milestone6_phase2.db"
    engine = create_db_engine(f"sqlite:///{db_path}")
    create_all_tables_for_tests(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with SessionLocal() as db:
        customer = User(
            firebase_uid="cust-m6-p2-active",
            email="maria.customer@example.com",
            username="maria_customer_p2",
            first_name="Maria",
            last_name="Santos",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        suspended_customer = User(
            firebase_uid="cust-m6-p2-suspended",
            email="suspended.customer@example.com",
            username="suspended_customer_p2",
            first_name="Suspended",
            last_name="User",
            account_status=AccountStatus.SUSPENDED,
            email_verified=True,
        )
        vendor_user = User(
            firebase_uid="vendor-m6-p2-active",
            email="vendor.active@example.com",
            username="vendor_active_p2",
            first_name="Active",
            last_name="Vendor",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        inactive_vendor_user = User(
            firebase_uid="vendor-m6-p2-inactive",
            email="vendor.inactive@example.com",
            username="vendor_inactive_p2",
            first_name="Inactive",
            last_name="Vendor",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
        )
        db.add_all([customer, suspended_customer, vendor_user, inactive_vendor_user])
        db.flush()

        active_vendor = VendorProfile(
            user_id=vendor_user.id,
            business_name="Davao Feast & Events",
            business_entity_type="Sole Proprietorship",
            operating_address="J.P. Laurel Ave, Davao City",
            service_coverage="Davao City",
            is_active=True,
            average_rating=Decimal("4.85"),
            total_reviews=24,
        )
        inactive_vendor = VendorProfile(
            user_id=inactive_vendor_user.id,
            business_name="Paused Vendor Co",
            business_entity_type="Partnership",
            operating_address="Cebu City",
            service_coverage="Davao City",
            is_active=False,
        )
        db.add_all([active_vendor, inactive_vendor])
        db.flush()

        cat_catering = ServiceCategory(
            name="Catering & Culinary",
            slug="catering",
            description="Buffet and plated catering",
            is_active=True,
        )
        cat_venues = ServiceCategory(
            name="Event Venues",
            slug="venues",
            description="Pavilion and garden venues",
            is_active=True,
        )
        cat_archived = ServiceCategory(
            name="Legacy Services",
            slug="legacy-services",
            description="Disabled category",
            is_active=False,
        )
        db.add_all([cat_catering, cat_venues, cat_archived])
        db.flush()

        target_date = date.today() + timedelta(days=30)
        blocked_date = date.today() + timedelta(days=31)
        booked_date = date.today() + timedelta(days=32)

        svc_davao_catering = Service(
            vendor_id=active_vendor.id,
            category_id=cat_catering.id,
            name="Davao Heritage Buffet",
            description="Full-service Mindanao wedding and birthday catering.",
            specialty="Filipino & Mindanaoan Buffet",
            starting_price=Decimal("500.00"),
            pricing_method=PricingMethod.PER_PERSON,
            status=ServiceStatus.ACTIVE,
            service_coverage="Davao City, Samal Island",
        )
        svc_luxury_catering = Service(
            vendor_id=active_vendor.id,
            category_id=cat_catering.id,
            name="Royal Banquet Catering",
            description="Luxury plated banquet service.",
            specialty="Fine Dining Wedding Banquet",
            starting_price=Decimal("1500.00"),
            pricing_method=PricingMethod.PER_PERSON,
            status=ServiceStatus.ACTIVE,
            service_coverage="Davao City",
        )
        svc_cebu_venue = Service(
            vendor_id=active_vendor.id,
            category_id=cat_venues.id,
            name="Cebu Seaside Pavilion",
            description="Oceanfront event hall.",
            specialty="Beachfront Weddings",
            starting_price=Decimal("45000.00"),
            pricing_method=PricingMethod.PER_EVENT,
            status=ServiceStatus.ACTIVE,
            service_coverage="Cebu City",
        )
        svc_nationwide_venue = Service(
            vendor_id=active_vendor.id,
            category_id=cat_venues.id,
            name="Modular Tent & Marquee Rental",
            description="Portable wedding and corporate event tents.",
            specialty="Outdoor Tents",
            starting_price=Decimal("30000.00"),
            pricing_method=PricingMethod.PER_EVENT,
            status=ServiceStatus.ACTIVE,
            service_coverage="Nationwide",
        )
        svc_pending = Service(
            vendor_id=active_vendor.id,
            category_id=cat_catering.id,
            name="Unapproved Secret Catering",
            description="Pending moderation listing.",
            specialty="Pending",
            starting_price=Decimal("400.00"),
            pricing_method=PricingMethod.PER_PERSON,
            status=ServiceStatus.PENDING_REVIEW,
            service_coverage="Davao City",
        )
        svc_inactive_vendor = Service(
            vendor_id=inactive_vendor.id,
            category_id=cat_catering.id,
            name="Inactive Vendor Catering",
            description="Should never show up.",
            specialty="Hidden",
            starting_price=Decimal("350.00"),
            pricing_method=PricingMethod.PER_PERSON,
            status=ServiceStatus.ACTIVE,
            service_coverage="Davao City",
        )
        svc_disabled_cat = Service(
            vendor_id=active_vendor.id,
            category_id=cat_archived.id,
            name="Disabled Category Service",
            description="Should never show up.",
            specialty="Hidden",
            starting_price=Decimal("1000.00"),
            pricing_method=PricingMethod.FIXED,
            status=ServiceStatus.ACTIVE,
            service_coverage="Davao City",
        )
        db.add_all(
            [
                svc_davao_catering,
                svc_luxury_catering,
                svc_cebu_venue,
                svc_nationwide_venue,
                svc_pending,
                svc_inactive_vendor,
                svc_disabled_cat,
            ]
        )
        db.flush()

        db.add_all(
            [
                ServicePricing(
                    service_id=svc_davao_catering.id,
                    pricing_method=PricingMethod.PER_PERSON,
                    base_amount=Decimal("500.00"),
                    currency="PHP",
                    unit_label="guest",
                    min_units=50,
                    max_units=500,
                ),
                ServiceLocation(
                    service_id=svc_davao_catering.id,
                    region="Davao Region",
                    province="Davao del Sur",
                    city="Davao City",
                    service_radius_km=30,
                    is_nationwide=False,
                ),
                ServiceLocation(
                    service_id=svc_luxury_catering.id,
                    region="Davao Region",
                    province="Davao del Sur",
                    city="Davao City",
                    service_radius_km=30,
                    is_nationwide=False,
                ),
                ServiceLocation(
                    service_id=svc_cebu_venue.id,
                    region="Central Visayas",
                    province="Cebu",
                    city="Cebu City",
                    service_radius_km=25,
                    is_nationwide=False,
                ),
                ServiceLocation(
                    service_id=svc_nationwide_venue.id,
                    region="Nationwide",
                    province="Nationwide",
                    city="Nationwide",
                    is_nationwide=True,
                ),
                ServiceAvailability(
                    service_id=svc_davao_catering.id,
                    available_date=target_date,
                    is_available=True,
                ),
                ServiceAvailability(
                    service_id=svc_davao_catering.id,
                    available_date=blocked_date,
                    is_available=False,
                    notes="Private corporate buyout",
                ),
            ]
        )

        event = Event(
            owner_id=customer.id,
            event_name="Conflicting Event",
            event_type=EventType.WEDDING,
            event_date=booked_date,
            expected_attendees=100,
            status=EventStatus.PLANNING,
        )
        db.add(event)
        db.flush()

        conflicting_booking = Booking(
            booking_reference="BK-M6-CONFLICT-01",
            booking_type=BookingType.DIRECT,
            customer_id=customer.id,
            vendor_id=active_vendor.id,
            service_id=svc_davao_catering.id,
            event_id=event.id,
            service_date=booked_date,
            agreed_amount=Decimal("50000.00"),
            currency="PHP",
            payment_status=PaymentStatus.PENDING,
            booking_status=BookingStatus.CONFIRMED,
        )
        db.add(conflicting_booking)
        db.commit()

        ids = {
            "customer_id": customer.id,
            "customer_uid": customer.firebase_uid,
            "suspended_uid": suspended_customer.firebase_uid,
            "davao_catering_id": svc_davao_catering.id,
            "luxury_catering_id": svc_luxury_catering.id,
            "cebu_venue_id": svc_cebu_venue.id,
            "nationwide_venue_id": svc_nationwide_venue.id,
            "pending_id": svc_pending.id,
            "inactive_vendor_id": svc_inactive_vendor.id,
            "disabled_cat_id": svc_disabled_cat.id,
            "target_date": target_date,
            "blocked_date": blocked_date,
            "booked_date": booked_date,
        }

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    def override_adapter():
        return HttpOpenSourceSlmAdapter(
            settings=Settings(
                slm_provider="disabled",
                slm_base_url=None,
                slm_model_name=None,
            )
        )

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_slm_discovery_adapter] = override_adapter

    try:
        with TestClient(app) as client:
            yield client, SessionLocal, ids, db_path
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_phase2_grounded_matching_filters_status_category_location_budget_and_date(
    phase2_env,
) -> None:
    client, SessionLocal, ids, _ = phase2_env
    target_date: date = ids["target_date"]

    # 100 guests * PHP 500 = PHP 50,000 <= PHP 80,000 (Davao Heritage Buffet passes;
    # Royal Banquet at PHP 1,500 * 100 = PHP 150,000 fails budget;
    # Pending, inactive vendor, disabled category, and Cebu venue are excluded)
    response = client.post(
        "/api/marketplace/ai-discover",
        json={
            "query": (
                f"Need catering in Davao City for 100 guests on {target_date.isoformat()} "
                "with a budget of PHP 80,000"
            )
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["extraction_mode"] == "deterministic"
    matched_ids = {uuid.UUID(item["service_id"]) for item in data["matches"]}
    assert matched_ids == {ids["davao_catering_id"]}

    match = data["matches"][0]
    assert match["vendor_name"] == "Davao Feast & Events"
    assert match["is_available_on_date"] is True
    assert 0.0 <= match["match_score"] <= 1.0
    reasons_blob = " | ".join(match["match_reasons"])
    assert "Catering & Culinary" in reasons_blob
    assert "Davao City" in reasons_blob
    assert "50,000.00" in reasons_blob
    assert target_date.isoformat() in reasons_blob


def test_phase2_date_availability_excludes_blackout_and_active_booking_conflicts(
    phase2_env,
) -> None:
    client, _, ids, _ = phase2_env
    blocked_date: date = ids["blocked_date"]
    booked_date: date = ids["booked_date"]

    blocked_resp = client.post(
        "/api/marketplace/ai-discover",
        json={
            "query": f"Need catering in Davao City for 100 guests on {blocked_date.isoformat()} budget PHP 80,000"
        },
    )
    assert blocked_resp.status_code == 200
    assert blocked_resp.json()["matches"] == []

    booked_resp = client.post(
        "/api/marketplace/ai-discover",
        json={
            "query": f"Need catering in Davao City for 100 guests on {booked_date.isoformat()} budget PHP 80,000"
        },
    )
    assert booked_resp.status_code == 200
    assert booked_resp.json()["matches"] == []


def test_phase2_nationwide_and_broad_ambiguous_queries_never_fabricate_results(
    phase2_env,
) -> None:
    client, _, ids, _ = phase2_env

    # Nationwide venue matches Davao City when venues are requested
    venue_resp = client.post(
        "/api/marketplace/ai-discover",
        json={"query": "Looking for a wedding venue in Davao City budget PHP 50,000"},
    )
    assert venue_resp.status_code == 200
    venue_ids = {uuid.UUID(item["service_id"]) for item in venue_resp.json()["matches"]}
    assert venue_ids == {ids["nationwide_venue_id"]}

    # Unmatched category in Davao returns empty list (never fabricates)
    empty_resp = client.post(
        "/api/marketplace/ai-discover",
        json={"query": "Looking for photography in Davao City budget PHP 50,000"},
    )
    assert empty_resp.status_code == 200
    assert empty_resp.json()["matches"] == []

    # City with no matching catering services returns empty list (never fabricates)
    empty_city_resp = client.post(
        "/api/marketplace/ai-discover/refine",
        json={
            "required_categories": ["catering"],
            "city": "Cebu City",
            "guest_count": 100,
            "budget_max_php": "80000.00",
        },
    )
    assert empty_city_resp.status_code == 200
    assert empty_city_resp.json()["matches"] == []

    # Ambiguous / broad query without category still only returns active approved services
    broad_resp = client.post(
        "/api/marketplace/ai-discover",
        json={"query": "Planning an anniversary celebration in Davao City"},
    )
    assert broad_resp.status_code == 200
    broad_ids = {uuid.UUID(item["service_id"]) for item in broad_resp.json()["matches"]}
    assert ids["pending_id"] not in broad_ids
    assert ids["inactive_vendor_id"] not in broad_ids
    assert ids["disabled_cat_id"] not in broad_ids


def test_phase2_refinement_preserves_previous_brief_and_updates_constraints(
    phase2_env,
) -> None:
    client, _, ids, _ = phase2_env
    target_date: date = ids["target_date"]

    initial = client.post(
        "/api/marketplace/ai-discover",
        json={
            "query": (
                f"Need catering in Davao City for 100 guests on {target_date.isoformat()} "
                "with a budget of PHP 80,000"
            )
        },
    )
    assert initial.status_code == 200
    prev_brief = initial.json()["brief"]

    # Raise budget to PHP 160,000 while keeping previous_brief context (catering, Davao, 100 guests, date)
    refined = client.post(
        "/api/marketplace/ai-discover/refine",
        json={
            "budget_max_php": "160000.00",
            "previous_brief": prev_brief,
        },
    )
    assert refined.status_code == 200, refined.text
    refined_data = refined.json()
    assert refined_data["brief"]["city"] == "Davao City"
    assert refined_data["brief"]["guest_count"] == 100
    assert refined_data["brief"]["required_categories"] == ["catering"]
    matched_ids = {uuid.UUID(item["service_id"]) for item in refined_data["matches"]}
    assert matched_ids == {ids["davao_catering_id"], ids["luxury_catering_id"]}

    # Invalid refinement (min > max after merge) -> 422
    invalid_refine = client.post(
        "/api/marketplace/ai-discover/refine",
        json={
            "budget_min_php": "200000.00",
            "budget_max_php": "100000.00",
        },
    )
    assert invalid_refine.status_code == 422


def test_phase2_auth_rbac_telemetry_anonymization_and_provider_503(
    phase2_env,
) -> None:
    client, SessionLocal, ids, _ = phase2_env

    # 1. Anonymous guest query with sensitive PII-like text should be hashed, never stored raw
    secret_query = "Wedding catering in Davao City for Maria email maria@example.com phone 09171234567"
    guest_resp = client.post(
        "/api/marketplace/ai-discover",
        json={"query": secret_query},
    )
    assert guest_resp.status_code == 200

    # 2. Invalid Bearer token -> 401
    bad_token_resp = client.post(
        "/api/marketplace/ai-discover",
        headers={"Authorization": "Bearer invalid-token-value"},
        json={"query": "Wedding catering in Davao City"},
    )
    assert bad_token_resp.status_code == 401

    # 3. Suspended customer -> 403
    app.dependency_overrides[verify_firebase_bearer_token] = lambda: ids["suspended_uid"]
    suspended_resp = client.post(
        "/api/marketplace/ai-discover",
        headers={"Authorization": "Bearer valid-stub-token"},
        json={"query": "Wedding catering in Davao City"},
    )
    assert suspended_resp.status_code == 403

    # 4. Active authenticated customer -> 200 with user_id recorded
    app.dependency_overrides[verify_firebase_bearer_token] = lambda: ids["customer_uid"]
    auth_resp = client.post(
        "/api/marketplace/ai-discover",
        headers={"Authorization": "Bearer valid-stub-token"},
        json={"query": "Wedding catering in Davao City"},
    )
    assert auth_resp.status_code == 200

    # 5. Strict SLM unavailability -> 503
    app.dependency_overrides[get_slm_discovery_adapter] = lambda: _StrictUnavailableAdapter()
    unavailable_resp = client.post(
        "/api/marketplace/ai-discover",
        headers={"Authorization": "Bearer valid-stub-token"},
        json={"query": "Wedding catering in Davao City"},
    )
    assert unavailable_resp.status_code == 503

    with SessionLocal() as db:
        logs = list(db.scalars(select(DiscoveryQueryLog)).all())
        assert len(logs) == 2
        expected_hash = hashlib.sha256(
            " ".join(secret_query.split()).strip().lower().encode("utf-8")
        ).hexdigest()
        guest_log = next(item for item in logs if item.actor_role == "guest")
        auth_log = next(item for item in logs if item.actor_role == "customer")
        assert guest_log.query_hash == expected_hash
        assert guest_log.user_id is None
        assert auth_log.user_id == ids["customer_id"]
        # Ensure zero raw query text, email, phone, or bearer token exists anywhere in log columns
        for log in logs:
            serialized = repr(
                (
                    log.query_hash,
                    log.extraction_mode,
                    log.provider_name,
                    log.extracted_event_type,
                    log.extracted_categories,
                    log.actor_role,
                )
            )
            assert "maria@example.com" not in serialized
            assert "09171234567" not in serialized
            assert "valid-stub-token" not in serialized


def test_phase2_alembic_migration_upgrade_downgrade_roundtrip(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_file = tmp_path / "alembic_m6_phase2.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", db_url)

    # Upgrade cleanly to Milestone 5 head, then Phase 2 head, downgrade, and re-upgrade
    command.upgrade(cfg, "f6a2b8c9d307")
    engine = create_db_engine(db_url)
    assert "discovery_query_logs" not in inspect(engine).get_table_names()
    engine.dispose()

    command.upgrade(cfg, "a7c3d9e2f408")
    engine = create_db_engine(db_url)
    tables_after_up = set(inspect(engine).get_table_names())
    assert "discovery_query_logs" in tables_after_up
    assert "audit_trails" in tables_after_up
    assert "firebase_sync_records" in tables_after_up
    engine.dispose()

    command.downgrade(cfg, "f6a2b8c9d307")
    engine = create_db_engine(db_url)
    tables_after_down = set(inspect(engine).get_table_names())
    assert "discovery_query_logs" not in tables_after_down
    assert "firebase_sync_records" in tables_after_down
    engine.dispose()

    command.upgrade(cfg, "a7c3d9e2f408")
    engine = create_db_engine(db_url)
    assert "discovery_query_logs" in inspect(engine).get_table_names()
    engine.dispose()

    # Verify SQLite file remained valid
    conn = sqlite3.connect(db_file)
    row = conn.execute(
        "SELECT version_num FROM alembic_version"
    ).fetchone()
    conn.close()
    assert row is not None
    assert row[0] == "a7c3d9e2f408"
