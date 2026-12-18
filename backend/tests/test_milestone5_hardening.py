from __future__ import annotations

import json
import logging
import os
import smtplib
import sqlite3
import threading
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
from alembic import command
from alembic.config import Config
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import sessionmaker

from app.api.dependencies import (
    require_super_admin,
    verify_firebase_bearer_token,
)
from app.api.super_admin import get_current_super_admin
from app.api.system_admin import (
    get_firebase_identity_service,
    get_password_reset_delivery_adapter,
)
from app.core.config import BACKEND_ROOT, Settings
from app.database.audit_triggers import (
    PG_DELETE_TRIGGER,
    PG_TRIGGER_FUNCTION,
    PG_UPDATE_TRIGGER,
    SQLITE_DELETE_TRIGGER,
    SQLITE_UPDATE_TRIGGER,
    get_audit_trigger_drop_statements,
    get_audit_trigger_install_statements,
)
from app.database.connection import create_db_engine
from app.database.init_db import create_all_tables_for_tests
from app.database.session import get_db
from app.models.administration import AccountRestriction, FirebaseSyncRecord
from app.models.base import (
    AccountStatus,
    AuditActionType,
    AuditSeverity,
    AuditStatus,
    EventType,
    FirebaseSyncStatus,
    FirebaseSyncType,
    PricingMethod,
    RestrictionType,
    ServiceStatus,
    VendorApplicationStatus,
    VerificationStatus,
)
from app.models.identity import Administrator, AuditTrail, CustomerProfile, Role, User
from app.models.identity.audit_trail import AuditTrailImmutableError
from app.models.inquiries import InquiryService, Quotation, ServiceInquiry
from app.models.marketplace import Service
from app.models.verification import AccountVerification, IdentityDocument
from app.models.vendors import VendorApplication, VendorProfile
from app.schemas.milestone3 import DirectBookingCreateRequest, InquiryCreateRequest
from app.scripts.seeders.seed_all import seed_all
from app.services.errors import AuthorizationError
from app.services.firebase_identity_service import (
    FirebaseIdentityService,
    IdentityProviderError,
    PermanentFirebaseSyncError,
    fb_auth,
)
from app.services.firebase_sync_service import (
    FirebaseReconciliationService,
    FirebaseSyncService,
)
from app.services.marketplace_workflow_service import MarketplaceWorkflowService
from main import app


class _NoopFirebaseSync:
    def set_user_disabled(self, *, uid: str, disabled: bool) -> None:
        return None


@pytest.fixture()
def phase1_ctx(tmp_path: Path):
    db_file = tmp_path / "m5_phase1.db"
    eng = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    create_all_tables_for_tests(eng)
    SessionFactory = sessionmaker(bind=eng, autoflush=False, autocommit=False)

    with SessionFactory() as session:
        seed_all(session)
        session.commit()

    active_uid = {"value": ""}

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
    app.dependency_overrides[get_firebase_identity_service] = lambda: _NoopFirebaseSync()

    with TestClient(app) as client:
        yield client, SessionFactory, active_uid

    app.dependency_overrides.clear()
    eng.dispose()


def _set_actor(SessionFactory, active_uid: dict[str, str], email: str) -> User:
    with SessionFactory() as session:
        user = session.scalar(select(User).where(User.email == email))
        assert user is not None and user.firebase_uid is not None
        active_uid["value"] = user.firebase_uid
        return user


def _create_open_inquiry_and_quotation(
    client: TestClient,
    SessionFactory,
    active_uid: dict[str, str],
    *,
    service_id: str,
    event_day: str,
) -> tuple[str, str]:
    _set_actor(SessionFactory, active_uid, "verified@handaan.local")
    inq_resp = client.post(
        "/api/inquiries",
        json={
            "event_type": "birthday",
            "event_date": event_day,
            "event_location_summary": "Makati City",
            "requested_categories": ["Venues"],
            "requested_services": [
                {
                    "service_id": service_id,
                    "service_category_name": "Venues",
                    "notes": "Stage setup needed",
                }
            ],
            "budget_amount": "90000.00",
            "description": "Private celebration requiring quotation.",
        },
    )
    assert inq_resp.status_code == 201, inq_resp.text
    inquiry_id = inq_resp.json()["id"]

    _set_actor(SessionFactory, active_uid, "vendor@handaan.local")
    quote_resp = client.post(
        f"/api/vendor/inquiries/{inquiry_id}/quotations",
        json={
            "valid_until": (date.today() + timedelta(days=30)).isoformat(),
            "terms_and_conditions": "50% deposit upon acceptance.",
            "items": [
                {
                    "service_id": service_id,
                    "item_name": "Venue & Setup Package",
                    "description": "Full hall usage",
                    "quantity": 1,
                    "unit_price": "85000.00",
                }
            ],
        },
    )
    assert quote_resp.status_code == 201, quote_resp.text
    quotation_id = quote_resp.json()["id"]
    return inquiry_id, quotation_id


def test_booking_hold_blocks_new_bookings_and_inquiries_at_api_and_service_layers(
    phase1_ctx,
):
    client, SessionFactory, active_uid = phase1_ctx

    with SessionFactory() as session:
        service = session.scalar(
            select(Service).where(
                Service.pricing_method == PricingMethod.PER_EVENT,
                Service.status == ServiceStatus.ACTIVE,
            )
        )
        assert service is not None
        service_id = str(service.id)

    # Create pre-hold inquiry + quotation + direct booking so we can test read, cancel, decline during hold.
    day1 = (date.today() + timedelta(days=60)).isoformat()
    day2 = (date.today() + timedelta(days=65)).isoformat()
    day3 = (date.today() + timedelta(days=70)).isoformat()
    inquiry_id, quotation_id = _create_open_inquiry_and_quotation(
        client,
        SessionFactory,
        active_uid,
        service_id=service_id,
        event_day=day1,
    )
    inquiry_to_cancel_id, _ = _create_open_inquiry_and_quotation(
        client,
        SessionFactory,
        active_uid,
        service_id=service_id,
        event_day=day2,
    )

    cust_user = _set_actor(SessionFactory, active_uid, "verified@handaan.local")
    pre_hold_booking = client.post(
        "/api/bookings/direct",
        json={
            "service_id": service_id,
            "service_date": day3,
            "event": {
                "event_type": "birthday",
                "event_name": "Pre-Hold Confirmed Setup",
                "event_date": day3,
                "expected_attendees": 50,
                "city": "Quezon City",
                "province": "Metro Manila",
            },
        },
    )
    assert pre_hold_booking.status_code == 201
    existing_booking_id = pre_hold_booking.json()["id"]

    # System Admin places active BOOKING_HOLD restriction.
    _set_actor(SessionFactory, active_uid, "admin@handaan.local")
    hold_resp = client.post(
        f"/api/admin/customers/{cust_user.id}/restrictions",
        json={
            "restriction_type": RestrictionType.BOOKING_HOLD.value,
            "reason": "Pending dispute review on prior reservation.",
        },
    )
    assert hold_resp.status_code == 200
    restriction_id = hold_resp.json()["id"]

    # Blocked API routes while BOOKING_HOLD is active:
    _set_actor(SessionFactory, active_uid, "verified@handaan.local")
    blocked_direct = client.post(
        "/api/bookings/direct",
        json={
            "service_id": service_id,
            "service_date": (date.today() + timedelta(days=75)).isoformat(),
        },
    )
    assert blocked_direct.status_code == 403
    assert "booking hold" in blocked_direct.json()["detail"].lower()

    blocked_accept = client.post(f"/api/quotations/{quotation_id}/accept")
    assert blocked_accept.status_code == 403
    assert "booking hold" in blocked_accept.json()["detail"].lower()

    blocked_inquiry = client.post(
        "/api/inquiries",
        json={
            "event_type": "birthday",
            "event_date": (date.today() + timedelta(days=80)).isoformat(),
            "event_location_summary": "Makati City",
            "requested_categories": ["Venues"],
            "budget_amount": "50000.00",
            "description": "Blocked inquiry attempt under booking hold.",
        },
    )
    assert blocked_inquiry.status_code == 403
    assert "booking hold" in blocked_inquiry.json()["detail"].lower()

    # Service-layer defense-in-depth must ALSO reject direct callers cleanly.
    with SessionFactory() as session:
        user_obj = session.get(User, cust_user.id)
        assert user_obj is not None
        wf = MarketplaceWorkflowService(session)
        with pytest.raises(AuthorizationError):
            wf.create_direct_booking(
                user_obj,
                DirectBookingCreateRequest(
                    service_id=uuid.UUID(service_id),
                    service_date=date.today() + timedelta(days=85),
                ),
            )
        with pytest.raises(AuthorizationError):
            wf.accept_quotation(user_obj, uuid.UUID(quotation_id))
        with pytest.raises(AuthorizationError):
            wf.create_inquiry(
                user_obj,
                InquiryCreateRequest(
                    event_type=EventType.BIRTHDAY,
                    event_date=date.today() + timedelta(days=85),
                    event_location_summary="Makati",
                    requested_categories=["Venues"],
                    budget_amount=Decimal("40000.00"),
                    description="Direct service-layer hold bypass test.",
                ),
            )

    # Permitted non-transactional reads, cancellations, and declines remain accessible.
    assert client.get("/api/marketplace/services").status_code == 200
    assert client.get("/api/events").status_code == 200
    assert client.get("/api/inquiries").status_code == 200
    assert client.get("/api/bookings").status_code == 200
    assert client.get("/api/bookings/" + existing_booking_id).status_code == 200
    assert client.get("/api/transactions").status_code == 200

    assert client.post(f"/api/quotations/{quotation_id}/decline").status_code == 200
    assert client.post(f"/api/inquiries/{inquiry_to_cancel_id}/cancel").status_code == 200
    assert (
        client.post(
            f"/api/bookings/{existing_booking_id}/cancel",
            json={"reason": "Customer requested cancellation while on hold"},
        ).status_code
        == 200
    )

    # Lifting the restriction restores booking & inquiry eligibility.
    _set_actor(SessionFactory, active_uid, "admin@handaan.local")
    lift_resp = client.post(
        f"/api/admin/customers/{cust_user.id}/restrictions/{restriction_id}/lift",
        json={"reason": "Dispute cleared by System Admin."},
    )
    assert lift_resp.status_code == 200

    _set_actor(SessionFactory, active_uid, "verified@handaan.local")
    post_lift_booking = client.post(
        "/api/bookings/direct",
        json={
            "service_id": service_id,
            "service_date": (date.today() + timedelta(days=90)).isoformat(),
            "event": {
                "event_type": "birthday",
                "event_name": "Post-Lift Party",
                "event_date": (date.today() + timedelta(days=90)).isoformat(),
                "expected_attendees": 60,
                "city": "Pasig City",
                "province": "Metro Manila",
            },
        },
    )
    assert post_lift_booking.status_code == 201


def test_restriction_activation_expiration_and_suspension_semantics(phase1_ctx):
    client, SessionFactory, active_uid = phase1_ctx

    with SessionFactory() as session:
        service = session.scalar(
            select(Service).where(
                Service.pricing_method == PricingMethod.PER_EVENT,
                Service.status == ServiceStatus.ACTIVE,
            )
        )
        cust = session.scalar(select(User).where(User.email == "verified@handaan.local"))
        admin = session.scalar(select(Administrator).limit(1))
        assert service is not None and cust is not None and admin is not None
        service_id = str(service.id)
        cust_id = cust.id
        admin_id = admin.id

        # 1. Future-dated BOOKING_HOLD must NOT block bookings yet.
        now = datetime.now(timezone.utc)
        future_hold = AccountRestriction(
            user_id=cust_id,
            issued_by_admin_id=admin_id,
            restriction_type=RestrictionType.BOOKING_HOLD,
            reason="Scheduled future hold",
            starts_at=now + timedelta(days=2),
            ends_at=now + timedelta(days=5),
            is_active=True,
        )
        # 2. Expired BOOKING_HOLD must NOT block bookings even if is_active=True.
        expired_hold = AccountRestriction(
            user_id=cust_id,
            issued_by_admin_id=admin_id,
            restriction_type=RestrictionType.BOOKING_HOLD,
            reason="Already expired hold",
            starts_at=now - timedelta(days=4),
            ends_at=now - timedelta(minutes=5),
            is_active=True,
        )
        # 3. WARNING restriction must NOT block bookings.
        warning = AccountRestriction(
            user_id=cust_id,
            issued_by_admin_id=admin_id,
            restriction_type=RestrictionType.WARNING,
            reason="Advisory warning only",
            starts_at=now - timedelta(hours=1),
            is_active=True,
        )
        session.add_all([future_hold, expired_hold, warning])
        session.commit()

    _set_actor(SessionFactory, active_uid, "verified@handaan.local")
    ok_resp = client.post(
        "/api/bookings/direct",
        json={
            "service_id": service_id,
            "service_date": (date.today() + timedelta(days=95)).isoformat(),
            "event": {
                "event_type": "birthday",
                "event_name": "Eligible Customer Event",
                "event_date": (date.today() + timedelta(days=95)).isoformat(),
                "expected_attendees": 40,
                "city": "Mandaluyong",
                "province": "Metro Manila",
            },
        },
    )
    assert ok_resp.status_code == 201

    # SUSPENSION still blocks both transactional AND non-transactional authenticated routes.
    _set_actor(SessionFactory, active_uid, "admin@handaan.local")
    susp_resp = client.post(
        f"/api/admin/customers/{cust_id}/restrictions",
        json={
            "restriction_type": RestrictionType.SUSPENSION.value,
            "reason": "Verified fraud indicator.",
        },
    )
    assert susp_resp.status_code == 200

    _set_actor(SessionFactory, active_uid, "verified@handaan.local")
    assert client.get("/api/bookings").status_code == 403
    assert client.get("/api/events").status_code == 403
    assert client.get("/api/inquiries").status_code == 403
    assert (
        client.post(
            "/api/bookings/direct",
            json={
                "service_id": service_id,
                "service_date": (date.today() + timedelta(days=100)).isoformat(),
            },
        ).status_code
        == 403
    )

    # PERMANENT_BAN likewise blocks all authenticated routes cleanly.
    _set_actor(SessionFactory, active_uid, "admin@handaan.local")
    ban_resp = client.post(
        f"/api/admin/customers/{cust_id}/restrictions",
        json={
            "restriction_type": RestrictionType.PERMANENT_BAN.value,
            "reason": "Severe policy breach.",
        },
    )
    assert ban_resp.status_code == 200
    _set_actor(SessionFactory, active_uid, "verified@handaan.local")
    assert client.get("/api/transactions").status_code == 403


# ======================================================================
# Phase 2 — Password-Reset Email Delivery Tests
# ======================================================================


class _FakeSMTPClient:
    def __init__(
        self,
        sent_messages: list[dict],
        *,
        fail_on_send: Exception | None = None,
    ) -> None:
        self._sent = sent_messages
        self._fail_on_send = fail_on_send
        self.tls_started = False
        self.logged_in: tuple[str, str] | None = None

    def __enter__(self) -> "_FakeSMTPClient":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None

    def ehlo(self) -> None:
        return None

    def starttls(self, context=None) -> None:
        self.tls_started = True

    def login(self, username: str, password: str) -> None:
        self.logged_in = (username, password)

    def send_message(self, msg) -> None:
        if self._fail_on_send is not None:
            raise self._fail_on_send
        self._sent.append(
            {
                "from": msg["From"],
                "to": msg["To"],
                "subject": msg["Subject"],
                "body": msg.get_content(),
                "tls_started": self.tls_started,
                "logged_in": self.logged_in,
            }
        )


def test_phase2_smtp_delivery_precedence_and_secret_confidentiality(
    phase1_ctx,
    monkeypatch,
    caplog,
):
    client, SessionFactory, active_uid = phase1_ctx
    caplog.set_level(logging.DEBUG)

    secret_link = "https://auth.handaan.test/__/auth/action?oobCode=SECRET_OOB_999"
    monkeypatch.setattr(
        fb_auth,
        "generate_password_reset_link",
        lambda email: secret_link,
    )

    sent_emails: list[dict] = []
    http_calls: list[httpx.Request] = []

    def _http_handler(request: httpx.Request) -> httpx.Response:
        http_calls.append(request)
        return httpx.Response(200, json={"email": "verified@handaan.local"})

    mock_http = httpx.Client(transport=httpx.MockTransport(_http_handler))

    settings = Settings(
        smtp_host="smtp.handaan.test",
        smtp_port=587,
        smtp_username="mailer_user",
        smtp_password="SUPER_SECRET_SMTP_PASS",
        smtp_from_email="noreply@handaan.local",
        smtp_use_tls=True,
        firebase_web_api_key="SECRET_FIREBASE_API_KEY",
    )
    identity = FirebaseIdentityService(
        settings=settings,
        http_client=mock_http,
        smtp_factory=lambda *args, **kwargs: _FakeSMTPClient(sent_emails),
    )
    monkeypatch.setattr(identity, "ensure_initialized", lambda: True)
    app.dependency_overrides[get_firebase_identity_service] = lambda: identity

    with SessionFactory() as session:
        cust = session.scalar(select(User).where(User.email == "verified@handaan.local"))
        assert cust is not None
        cust_id = cust.id

    _set_actor(SessionFactory, active_uid, "admin@handaan.local")
    resp = client.post(f"/api/admin/customers/{cust_id}/recovery")
    assert resp.status_code == 200
    body = resp.json()
    assert body["reset_requested"] is True
    assert "SECRET_OOB_999" not in resp.text
    assert "SUPER_SECRET_SMTP_PASS" not in resp.text
    assert "SECRET_FIREBASE_API_KEY" not in resp.text

    # SMTP took precedence over Firebase REST -> zero duplicate HTTP calls.
    assert len(http_calls) == 0
    assert len(sent_emails) == 1
    assert sent_emails[0]["to"] == "verified@handaan.local"
    assert sent_emails[0]["from"] == "noreply@handaan.local"
    assert sent_emails[0]["tls_started"] is True
    assert sent_emails[0]["logged_in"] == ("mailer_user", "SUPER_SECRET_SMTP_PASS")
    assert secret_link in sent_emails[0]["body"]

    # Audit trail must record SUCCESS without reset links or secrets.
    with SessionFactory() as session:
        audit = session.scalar(
            select(AuditTrail)
            .where(
                AuditTrail.action_type == AuditActionType.ACCOUNT_RECOVERY,
                AuditTrail.target_id == str(cust_id),
            )
            .order_by(AuditTrail.date_time.desc())
        )
        assert audit is not None
        assert audit.status == AuditStatus.SUCCESS
        audit_blob = json.dumps(audit.event_metadata or {}) + (audit.description or "")
        assert "SECRET_OOB_999" not in audit_blob
        assert "SUPER_SECRET_SMTP_PASS" not in audit_blob

    # Application logs must not contain link or credentials.
    assert "SECRET_OOB_999" not in caplog.text
    assert "SUPER_SECRET_SMTP_PASS" not in caplog.text


def test_phase2_smtp_failure_returns_503_and_audits_failed(
    phase1_ctx,
    monkeypatch,
):
    client, SessionFactory, active_uid = phase1_ctx
    monkeypatch.setattr(
        fb_auth,
        "generate_password_reset_link",
        lambda email: "https://auth.handaan.test/__/auth/action?oobCode=DO_NOT_LEAK",
    )

    settings = Settings(
        smtp_host="smtp.handaan.test",
        smtp_port=587,
        smtp_username="mailer_user",
        smtp_password="SUPER_SECRET_SMTP_PASS",
        smtp_from_email="noreply@handaan.local",
        smtp_use_tls=True,
    )
    identity = FirebaseIdentityService(
        settings=settings,
        smtp_factory=lambda *args, **kwargs: _FakeSMTPClient(
            [], fail_on_send=smtplib.SMTPServerDisconnected("smtp auth failure")
        ),
    )
    monkeypatch.setattr(identity, "ensure_initialized", lambda: True)
    app.dependency_overrides[get_firebase_identity_service] = lambda: identity

    with SessionFactory() as session:
        cust = session.scalar(select(User).where(User.email == "verified@handaan.local"))
        assert cust is not None
        cust_id = cust.id

    _set_actor(SessionFactory, active_uid, "admin@handaan.local")
    resp = client.post(f"/api/admin/customers/{cust_id}/recovery")
    assert resp.status_code == 503
    assert "DO_NOT_LEAK" not in resp.text
    assert "SUPER_SECRET_SMTP_PASS" not in resp.text
    assert "smtp.handaan.test" not in resp.text

    with SessionFactory() as session:
        audit = session.scalar(
            select(AuditTrail)
            .where(
                AuditTrail.action_type == AuditActionType.ACCOUNT_RECOVERY,
                AuditTrail.target_id == str(cust_id),
            )
            .order_by(AuditTrail.date_time.desc())
        )
        assert audit is not None
        assert audit.status == AuditStatus.FAILED
        assert "DO_NOT_LEAK" not in (audit.failure_reason or "")


def test_phase2_firebase_rest_production_emulator_and_error_handling(
    phase1_ctx,
    caplog,
):
    client, SessionFactory, active_uid = phase1_ctx
    caplog.set_level(logging.DEBUG)

    with SessionFactory() as session:
        cust = session.scalar(select(User).where(User.email == "verified@handaan.local"))
        assert cust is not None
        cust_id = cust.id

    _set_actor(SessionFactory, active_uid, "admin@handaan.local")

    # 1. Production REST delivery
    captured_requests: list[tuple[str, dict]] = []

    def _ok_handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append((str(request.url), json.loads(request.content.decode())))
        return httpx.Response(200, json={"email": "verified@handaan.local"})

    prod_settings = Settings(firebase_web_api_key="SECRET_FIREBASE_API_KEY")
    app.dependency_overrides[get_firebase_identity_service] = (
        lambda: FirebaseIdentityService(
            settings=prod_settings,
            http_client=httpx.Client(transport=httpx.MockTransport(_ok_handler)),
        )
    )
    ok_resp = client.post(f"/api/admin/customers/{cust_id}/recovery")
    assert ok_resp.status_code == 200
    assert len(captured_requests) == 1
    assert (
        captured_requests[0][0]
        == "https://identitytoolkit.googleapis.com/v1/accounts:sendOobCode?key=SECRET_FIREBASE_API_KEY"
    )
    assert captured_requests[0][1] == {
        "requestType": "PASSWORD_RESET",
        "email": "verified@handaan.local",
    }
    assert "SECRET_FIREBASE_API_KEY" not in ok_resp.text
    assert "SECRET_FIREBASE_API_KEY" not in caplog.text

    # 2. Emulator URL selection
    emu_urls: list[str] = []

    def _emu_handler(request: httpx.Request) -> httpx.Response:
        emu_urls.append(str(request.url))
        return httpx.Response(200, json={"email": "verified@handaan.local"})

    emu_settings = Settings(
        firebase_auth_emulator_host="127.0.0.1:9099",
        firebase_web_api_key="EMU_KEY",
    )
    app.dependency_overrides[get_firebase_identity_service] = (
        lambda: FirebaseIdentityService(
            settings=emu_settings,
            http_client=httpx.Client(transport=httpx.MockTransport(_emu_handler)),
        )
    )
    assert client.post(f"/api/admin/customers/{cust_id}/recovery").status_code == 200
    assert (
        emu_urls[0]
        == "http://127.0.0.1:9099/identitytoolkit.googleapis.com/v1/accounts:sendOobCode?key=EMU_KEY"
    )

    # 3. HTTP error (non-enumerating: EMAIL_NOT_FOUND must not leak), timeout, & malformed JSON
    for handler in [
        lambda req: httpx.Response(400, json={"error": {"message": "EMAIL_NOT_FOUND"}}),
        lambda req: (_ for _ in ()).throw(httpx.ReadTimeout("timeout")),
        lambda req: httpx.Response(200, content=b"not-valid-json"),
        lambda req: httpx.Response(200, json={"unexpected": "field"}),
    ]:
        app.dependency_overrides[get_firebase_identity_service] = (
            lambda h=handler: FirebaseIdentityService(
                settings=prod_settings,
                http_client=httpx.Client(transport=httpx.MockTransport(h)),
            )
        )
        err_resp = client.post(f"/api/admin/customers/{cust_id}/recovery")
        assert err_resp.status_code == 503
        assert "EMAIL_NOT_FOUND" not in err_resp.text
        assert "SECRET_FIREBASE_API_KEY" not in err_resp.text


def test_phase2_unconfigured_transports_and_adapter_injection(phase1_ctx):
    client, SessionFactory, active_uid = phase1_ctx

    with SessionFactory() as session:
        cust = session.scalar(select(User).where(User.email == "verified@handaan.local"))
        assert cust is not None
        cust_id = cust.id

    _set_actor(SessionFactory, active_uid, "admin@handaan.local")

    # Both transports unavailable -> 503 + FAILED audit entry
    unconfigured = Settings(
        firebase_web_api_key=None,
        firebase_auth_emulator_host=None,
        smtp_host=None,
        smtp_from_email=None,
    )
    app.dependency_overrides[get_firebase_identity_service] = (
        lambda: FirebaseIdentityService(settings=unconfigured)
    )
    missing_resp = client.post(f"/api/admin/customers/{cust_id}/recovery")
    assert missing_resp.status_code == 503

    with SessionFactory() as session:
        last_audit = session.scalar(
            select(AuditTrail)
            .where(
                AuditTrail.action_type == AuditActionType.ACCOUNT_RECOVERY,
                AuditTrail.target_id == str(cust_id),
            )
            .order_by(AuditTrail.date_time.desc())
        )
        assert last_audit is not None
        assert last_audit.status == AuditStatus.FAILED

    # Settings validation rejects partial SMTP credentials or invalid sender email.
    with pytest.raises(ValueError):
        Settings(smtp_username="only_user", smtp_password=None)
    with pytest.raises(ValueError):
        Settings(smtp_host="smtp.handaan.test", smtp_from_email="not-an-email")

    # FastAPI dependency injection override for PasswordResetDeliveryAdapter works cleanly.
    dispatched: list[str] = []

    class _InjectedAdapter:
        def send_password_reset_email(self, email: str) -> None:
            dispatched.append(email)

    app.dependency_overrides[get_password_reset_delivery_adapter] = (
        lambda: _InjectedAdapter()
    )
    ok_di = client.post(f"/api/admin/customers/{cust_id}/recovery")
    assert ok_di.status_code == 200
    assert dispatched == ["verified@handaan.local"]


# ======================================================================
# Phase 3 — KMS Signed-URL Runtime Fallback Backend Contract Tests
# ======================================================================


def test_phase3_detail_endpoints_expose_firebase_uid_and_protect_rbac(phase1_ctx):
    client, SessionFactory, active_uid = phase1_ctx

    with SessionFactory() as session:
        kyc_user = User(
            firebase_uid="fb_uid_phase3_kyc",
            first_name="Phase3",
            last_name="Applicant",
            email="phase3.kyc@handaan.local",
            username="phase3kyc",
        )
        session.add(kyc_user)
        session.flush()
        ver = AccountVerification(
            user_id=kyc_user.id,
            verification_status=VerificationStatus.SUBMITTED,
            face_verification_reference="verifications/fb_uid_phase3_kyc/face.enc",
            submitted_at=datetime.now(timezone.utc),
        )
        session.add(ver)
        session.flush()
        session.add(
            IdentityDocument(
                verification_id=ver.id,
                storage_reference="verifications/fb_uid_phase3_kyc/id.enc",
                file_name="philsys_id.png",
                file_size_bytes=20480,
            )
        )
        session.commit()
        ver_id = str(ver.id)
        ver_user_id = kyc_user.id

    _set_actor(SessionFactory, active_uid, "admin@handaan.local")

    # 1. Customer verification detail exposes firebase_uid matching SQL User
    ver_detail = client.get(f"/api/admin/verifications/{ver_id}")
    assert ver_detail.status_code == 200
    ver_payload = ver_detail.json()
    assert ver_payload["firebase_uid"] == "fb_uid_phase3_kyc"

    # 2. Vendor application detail exposes firebase_uid matching SQL User
    app_queue = client.get(
        "/api/admin/vendor-applications", params={"status": "under_review"}
    )
    assert app_queue.status_code == 200
    app_items = app_queue.json()["items"]
    assert len(app_items) >= 1
    app_id = app_items[0]["application_id"]
    app_user_id = uuid.UUID(app_items[0]["user_id"])

    with SessionFactory() as session:
        app_user = session.get(User, app_user_id)
        assert app_user is not None
        expected_app_uid = app_user.firebase_uid

    app_detail = client.get(f"/api/admin/vendor-applications/{app_id}")
    assert app_detail.status_code == 200
    app_payload = app_detail.json()
    assert app_payload["firebase_uid"] == expected_app_uid
    assert app_payload["firebase_uid"] is not None

    # 3. Missing firebase_uid (None) serializes safely as null without errors
    with SessionFactory() as session:
        ver_user = session.get(User, ver_user_id)
        app_user = session.get(User, app_user_id)
        assert ver_user is not None and app_user is not None
        ver_user.firebase_uid = None
        app_user.firebase_uid = None
        session.commit()

    ver_null_uid = client.get(f"/api/admin/verifications/{ver_id}")
    assert ver_null_uid.status_code == 200
    assert ver_null_uid.json()["firebase_uid"] is None

    app_null_uid = client.get(f"/api/admin/vendor-applications/{app_id}")
    assert app_null_uid.status_code == 200
    assert app_null_uid.json()["firebase_uid"] is None

    # 4. Super Admin continues to receive 403 on KYC and vendor detail endpoints
    _set_actor(SessionFactory, active_uid, "superadmin@handaan.local")
    assert client.get(f"/api/admin/verifications/{ver_id}").status_code == 403
    assert client.get(f"/api/admin/vendor-applications/{app_id}").status_code == 403


# ======================================================================
# Phase 4 — Database-Level Audit Trail Protection Tests
# ======================================================================


def _get_live_postgres_url() -> str | None:
    candidate = os.getenv("TEST_POSTGRES_URL") or os.getenv("DATABASE_URL") or ""
    if candidate.startswith("postgresql"):
        return candidate
    return None


def _can_connect_postgres(pg_url: str | None) -> bool:
    if not pg_url:
        return False
    try:
        eng = create_db_engine(pg_url)
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
        eng.dispose()
        return True
    except Exception:
        return False


_LIVE_PG_URL = _get_live_postgres_url()


def test_phase4_sqlite_audit_trail_trigger_protection(tmp_path: Path):
    db_file = tmp_path / "phase4_sqlite_triggers.db"
    eng = create_db_engine(f"sqlite:///{db_file.as_posix()}")

    # Calling create_all_tables_for_tests repeatedly must be idempotent without duplicate triggers.
    create_all_tables_for_tests(eng)
    create_all_tables_for_tests(eng)

    SessionFactory = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    conn_raw = sqlite3.connect(db_file)
    try:
        triggers = {
            row[0]
            for row in conn_raw.execute(
                "SELECT name FROM sqlite_master WHERE type = 'trigger' AND tbl_name = 'audit_trails'"
            ).fetchall()
        }
        assert SQLITE_UPDATE_TRIGGER in triggers
        assert SQLITE_DELETE_TRIGGER in triggers

        # Multiple ORM inserts succeed normally.
        with SessionFactory() as session:
            session.add_all(
                [
                    AuditTrail(
                        user_id="uid_1",
                        user_name="Admin One",
                        actor_role="system_admin",
                        status=AuditStatus.SUCCESS,
                        action_type=AuditActionType.ACCOUNT_RECOVERY,
                        severity=AuditSeverity.INFO,
                        target_entity="users",
                        target_id="t1",
                        description="Original audit record 1",
                    ),
                    AuditTrail(
                        user_id="uid_2",
                        user_name="Admin Two",
                        actor_role="super_admin",
                        status=AuditStatus.SUCCESS,
                        action_type=AuditActionType.ACCOUNT_VERIFICATION,
                        severity=AuditSeverity.INFO,
                        target_entity="verifications",
                        target_id="t2",
                        description="Original audit record 2",
                    ),
                ]
            )
            session.commit()

        # Direct SQL INSERT also succeeds normally.
        with eng.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO audit_trails "
                    "(id, created_at, updated_at, is_seed_data, user_id, user_name, actor_role, date_time, status, action_type, severity, description) "
                    "VALUES (:id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 0, 'uid_3', 'Raw SQL Actor', 'system', CURRENT_TIMESTAMP, 'SUCCESS', 'ADMINISTRATIVE_ACTION', 'INFO', 'Raw SQL audit record 3')"
                ),
                {"id": uuid.uuid4().hex},
            )

        # ORM mutation remains blocked.
        with SessionFactory() as session:
            first = session.scalars(select(AuditTrail).order_by(AuditTrail.description)).first()
            assert first is not None
            first.description = "Tampered via ORM"
            with pytest.raises(AuditTrailImmutableError):
                session.flush()
            session.rollback()

        # Direct SQL UPDATE via SQLAlchemy is rejected by DB trigger.
        with pytest.raises(IntegrityError):
            with eng.begin() as conn:
                conn.execute(text("UPDATE audit_trails SET description = 'tampered'"))

        # Direct SQL DELETE via SQLAlchemy is rejected by DB trigger.
        with pytest.raises(IntegrityError):
            with eng.begin() as conn:
                conn.execute(text("DELETE FROM audit_trails"))

        # Direct raw sqlite3 UPDATE and DELETE outside SQLAlchemy are also rejected.
        with pytest.raises(sqlite3.IntegrityError):
            conn_raw.execute("UPDATE audit_trails SET status = 'FAILED'")
        with pytest.raises(sqlite3.IntegrityError):
            conn_raw.execute("DELETE FROM audit_trails")

        # All 3 records remain intact and unmodified.
        rows = conn_raw.execute(
            "SELECT description FROM audit_trails ORDER BY description"
        ).fetchall()
        assert [r[0] for r in rows] == [
            "Original audit record 1",
            "Original audit record 2",
            "Raw SQL audit record 3",
        ]
    finally:
        conn_raw.close()
        eng.dispose()


def test_phase4_alembic_migration_upgrade_downgrade_round_trip(tmp_path: Path):
    db_file = tmp_path / "phase4_alembic_roundtrip.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_ROOT / "app" / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url.replace("%", "%%"))

    # Start just before Phase 4 migration and insert pre-existing audit record.
    command.upgrade(cfg, "d9b2e7c4a105")
    pre_id = uuid.uuid4().hex
    conn = sqlite3.connect(db_file)
    try:
        conn.execute(
            "INSERT INTO audit_trails "
            "(id, created_at, updated_at, is_seed_data, user_id, user_name, actor_role, date_time, status, action_type, severity, description) "
            "VALUES (?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 0, 'pre_uid', 'Pre Migration Actor', 'system_admin', CURRENT_TIMESTAMP, 'SUCCESS', 'ADMINISTRATIVE_ACTION', 'INFO', 'Preserved pre-migration record')",
            (pre_id,),
        )
        conn.commit()
    finally:
        conn.close()

    # Upgrade to head installs triggers while preserving pre-existing rows.
    command.upgrade(cfg, "head")
    conn = sqlite3.connect(db_file)
    try:
        triggers = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'trigger' AND tbl_name = 'audit_trails'"
            ).fetchall()
        }
        assert {SQLITE_UPDATE_TRIGGER, SQLITE_DELETE_TRIGGER}.issubset(triggers)

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE audit_trails SET description = 'hacked' WHERE id = ?", (pre_id,))
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("DELETE FROM audit_trails WHERE id = ?", (pre_id,))

        # Legitimate insert post-upgrade still works.
        post_id = uuid.uuid4().hex
        conn.execute(
            "INSERT INTO audit_trails "
            "(id, created_at, updated_at, is_seed_data, user_id, user_name, actor_role, date_time, status, action_type, severity, description) "
            "VALUES (?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 0, 'post_uid', 'Post Migration Actor', 'system_admin', CURRENT_TIMESTAMP, 'SUCCESS', 'ADMINISTRATIVE_ACTION', 'INFO', 'Inserted post-migration record')",
            (post_id,),
        )
        conn.commit()
    finally:
        conn.close()

    # Downgrade cleanly removes triggers and preserves existing records.
    command.downgrade(cfg, "d9b2e7c4a105")
    conn = sqlite3.connect(db_file)
    try:
        remaining_triggers = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'trigger' AND tbl_name = 'audit_trails'"
        ).fetchall()
        assert remaining_triggers == []
        count = conn.execute("SELECT COUNT(*) FROM audit_trails").fetchone()[0]
        assert count == 2
    finally:
        conn.close()

    # Re-upgrade cleanly restores triggers.
    command.upgrade(cfg, "head")
    conn = sqlite3.connect(db_file)
    try:
        restored = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'trigger' AND tbl_name = 'audit_trails'"
            ).fetchall()
        }
        assert {SQLITE_UPDATE_TRIGGER, SQLITE_DELETE_TRIGGER}.issubset(restored)
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("DELETE FROM audit_trails")
    finally:
        conn.close()


def test_phase4_postgresql_ddl_dispatch_and_alembic_offline_sql(capsys):
    pg_install = "\n".join(get_audit_trigger_install_statements("postgresql"))
    assert f"CREATE OR REPLACE FUNCTION {PG_TRIGGER_FUNCTION}()" in pg_install
    assert f"CREATE TRIGGER {PG_UPDATE_TRIGGER}" in pg_install
    assert "BEFORE UPDATE ON audit_trails" in pg_install
    assert f"CREATE TRIGGER {PG_DELETE_TRIGGER}" in pg_install
    assert "BEFORE DELETE ON audit_trails" in pg_install
    assert "RAISE EXCEPTION" in pg_install
    assert f"EXECUTE FUNCTION {PG_TRIGGER_FUNCTION}()" in pg_install
    assert "RAISE(ABORT" not in pg_install

    pg_drop = "\n".join(get_audit_trigger_drop_statements("postgresql"))
    assert f"DROP TRIGGER IF EXISTS {PG_UPDATE_TRIGGER} ON audit_trails" in pg_drop
    assert f"DROP TRIGGER IF EXISTS {PG_DELETE_TRIGGER} ON audit_trails" in pg_drop
    assert f"DROP FUNCTION IF EXISTS {PG_TRIGGER_FUNCTION}()" in pg_drop

    sqlite_install = "\n".join(get_audit_trigger_install_statements("sqlite"))
    assert "CREATE OR REPLACE FUNCTION" not in sqlite_install

    with pytest.raises(ValueError, match="Unsupported database dialect"):
        get_audit_trigger_install_statements("mysql")

    # Verify Alembic offline SQL emission for PostgreSQL upgrade & downgrade.
    cfg_up = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg_up.set_main_option("script_location", str(BACKEND_ROOT / "app" / "migrations"))
    cfg_up.set_main_option("sqlalchemy.url", "postgresql+psycopg://user:pass@localhost:5432/handaan")
    capsys.readouterr()
    command.upgrade(cfg_up, "d9b2e7c4a105:e4f1a9b8c206", sql=True)
    up_sql = capsys.readouterr().out
    assert f"CREATE OR REPLACE FUNCTION {PG_TRIGGER_FUNCTION}()" in up_sql
    assert f"CREATE TRIGGER {PG_UPDATE_TRIGGER}" in up_sql
    assert f"CREATE TRIGGER {PG_DELETE_TRIGGER}" in up_sql

    cfg_down = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg_down.set_main_option("script_location", str(BACKEND_ROOT / "app" / "migrations"))
    cfg_down.set_main_option("sqlalchemy.url", "postgresql+psycopg://user:pass@localhost:5432/handaan")
    command.downgrade(cfg_down, "e4f1a9b8c206:d9b2e7c4a105", sql=True)
    down_sql = capsys.readouterr().out
    assert f"DROP TRIGGER IF EXISTS {PG_UPDATE_TRIGGER} ON audit_trails" in down_sql
    assert f"DROP TRIGGER IF EXISTS {PG_DELETE_TRIGGER} ON audit_trails" in down_sql
    assert f"DROP FUNCTION IF EXISTS {PG_TRIGGER_FUNCTION}()" in down_sql


@pytest.mark.skipif(
    not _can_connect_postgres(_LIVE_PG_URL),
    reason="Live PostgreSQL instance/driver unavailable (set TEST_POSTGRES_URL to execute).",
)
def test_phase4_postgresql_live_audit_trail_triggers():
    assert _LIVE_PG_URL is not None
    pg_eng = create_db_engine(_LIVE_PG_URL)
    try:
        create_all_tables_for_tests(pg_eng)
        create_all_tables_for_tests(pg_eng)

        with pg_eng.connect() as conn:
            fn_count = conn.execute(
                text("SELECT COUNT(*) FROM pg_proc WHERE proname = :fn"),
                {"fn": PG_TRIGGER_FUNCTION},
            ).scalar_one()
            assert fn_count >= 1
            tg_names = {
                row[0]
                for row in conn.execute(
                    text(
                        "SELECT tgname FROM pg_trigger t "
                        "JOIN pg_class c ON c.oid = t.tgrelid "
                        "WHERE c.relname = 'audit_trails' AND NOT t.tgisinternal"
                    )
                ).fetchall()
            }
            assert {PG_UPDATE_TRIGGER, PG_DELETE_TRIGGER}.issubset(tg_names)

        SessionFactory = sessionmaker(bind=pg_eng, autoflush=False, autocommit=False)
        record_id = uuid.uuid4()
        with SessionFactory() as session:
            session.add(
                AuditTrail(
                    id=record_id,
                    user_id="pg_uid_1",
                    user_name="PG Audit Tester",
                    actor_role="system_admin",
                    status=AuditStatus.SUCCESS,
                    action_type=AuditActionType.ADMINISTRATIVE_ACTION,
                    severity=AuditSeverity.INFO,
                    description="Live PostgreSQL immutable audit record",
                )
            )
            session.commit()

        with pytest.raises(DBAPIError):
            with pg_eng.begin() as conn:
                conn.execute(
                    text("UPDATE audit_trails SET description = 'tampered' WHERE id = :id"),
                    {"id": record_id},
                )

        with pytest.raises(DBAPIError):
            with pg_eng.begin() as conn:
                conn.execute(
                    text("DELETE FROM audit_trails WHERE id = :id"),
                    {"id": record_id},
                )

        with pg_eng.connect() as conn:
            desc = conn.execute(
                text("SELECT description FROM audit_trails WHERE id = :id"),
                {"id": record_id},
            ).scalar_one()
            assert desc == "Live PostgreSQL immutable audit record"
    finally:
        pg_eng.dispose()


def test_phase4_workflow_audit_creation_remains_intact(phase1_ctx):
    client, SessionFactory, active_uid = phase1_ctx

    with SessionFactory() as session:
        before_count = session.scalar(select(func.count()).select_from(AuditTrail)) or 0
        cust = session.scalar(select(User).where(User.email == "verified@handaan.local"))
        assert cust is not None
        cust_id = cust.id
        eng = session.get_bind()

    _set_actor(SessionFactory, active_uid, "admin@handaan.local")
    resp = client.post(
        f"/api/admin/customers/{cust_id}/restrictions",
        json={
            "restriction_type": RestrictionType.WARNING.value,
            "reason": "Phase 4 workflow audit insert verification.",
        },
    )
    assert resp.status_code == 200

    with SessionFactory() as session:
        after_count = session.scalar(select(func.count()).select_from(AuditTrail)) or 0
    assert after_count > before_count

    with pytest.raises(IntegrityError):
        with eng.begin() as conn:
            conn.execute(text("DELETE FROM audit_trails"))


# ======================================================================
# Phase 5 — Durable Firebase Sync Retry & Reconciliation Tests
# ======================================================================


class _FakeDurableFirebaseAdapter:
    """Stateful injectable Firebase Auth + Firestore adapter for Phase 5 tests."""

    def __init__(self) -> None:
        self.fail_auth_disable: Exception | None = None
        self.fail_verification_sync: Exception | None = None
        self.fail_vendor_sync: Exception | None = None
        self.fail_inspection: Exception | None = None
        self.auth_state_by_uid: dict[str, dict] = {}
        self.firestore_by_uid: dict[str, dict] = {}
        self.calls: list[tuple[str, dict]] = []

    def seed_uid(
        self,
        uid: str,
        *,
        disabled: bool = False,
        account_status: str = "unverified",
        verification_status: str | None = None,
        vendor_status: str | None = None,
        role: str = "customer",
        has_ver_doc: bool = True,
        has_app_doc: bool = False,
    ) -> None:
        self.auth_state_by_uid[uid] = {
            "uid": uid,
            "disabled": disabled,
            "emailVerified": True,
        }
        self.firestore_by_uid[uid] = {
            "user": {
                "exists": True,
                "accountStatus": account_status,
                "verificationStatus": verification_status or "unverified",
                "vendorApplicationStatus": vendor_status or "none",
                "role": role,
            },
            "accountVerification": {
                "exists": has_ver_doc and verification_status is not None,
                "verificationStatus": verification_status,
            },
            "vendorApplication": {
                "exists": has_app_doc and vendor_status is not None,
                "applicationStatus": vendor_status,
            },
        }

    def set_user_disabled(self, *, uid: str, disabled: bool) -> None:
        self.calls.append(("set_user_disabled", {"uid": uid, "disabled": disabled}))
        if self.fail_auth_disable is not None:
            raise self.fail_auth_disable
        if uid not in self.auth_state_by_uid:
            raise PermanentFirebaseSyncError("Firebase Auth user record does not exist.")
        self.auth_state_by_uid[uid]["disabled"] = disabled

    def sync_verification_decision(
        self,
        *,
        uid: str,
        verification_status: str,
        rejection_reason: str | None,
        reviewer_uid: str | None,
    ) -> None:
        self.calls.append(
            (
                "sync_verification_decision",
                {
                    "uid": uid,
                    "verification_status": verification_status,
                    "rejection_reason": rejection_reason,
                    "reviewer_uid": reviewer_uid,
                },
            )
        )
        if self.fail_verification_sync is not None:
            raise self.fail_verification_sync
        fs = self.firestore_by_uid.setdefault(
            uid,
            {"user": {"exists": True}, "accountVerification": {"exists": True}, "vendorApplication": {"exists": False}},
        )
        fs["user"]["exists"] = True
        fs["user"]["verificationStatus"] = verification_status
        if verification_status == "approved":
            fs["user"]["accountStatus"] = "active"
        fs["accountVerification"]["exists"] = True
        fs["accountVerification"]["verificationStatus"] = verification_status

    def sync_vendor_application_decision(
        self,
        *,
        uid: str,
        application_status: str,
        rejection_reason: str | None,
        reviewer_uid: str | None,
    ) -> None:
        self.calls.append(
            (
                "sync_vendor_application_decision",
                {
                    "uid": uid,
                    "application_status": application_status,
                    "rejection_reason": rejection_reason,
                    "reviewer_uid": reviewer_uid,
                },
            )
        )
        if self.fail_vendor_sync is not None:
            raise self.fail_vendor_sync
        fs = self.firestore_by_uid.setdefault(
            uid,
            {"user": {"exists": True}, "accountVerification": {"exists": True}, "vendorApplication": {"exists": True}},
        )
        fs["user"]["exists"] = True
        fs["user"]["vendorApplicationStatus"] = application_status
        if application_status == "approved":
            fs["user"]["role"] = "vendor"
        fs["vendorApplication"]["exists"] = True
        fs["vendorApplication"]["applicationStatus"] = application_status

    def get_user_auth_state(self, *, uid: str) -> dict | None:
        self.calls.append(("get_user_auth_state", {"uid": uid}))
        if self.fail_inspection is not None:
            raise self.fail_inspection
        return self.auth_state_by_uid.get(uid)

    def get_user_firestore_projections(self, *, uid: str) -> dict:
        self.calls.append(("get_user_firestore_projections", {"uid": uid}))
        if self.fail_inspection is not None:
            raise self.fail_inspection
        return self.firestore_by_uid.get(
            uid,
            {
                "user": {"exists": False},
                "accountVerification": {"exists": False},
                "vendorApplication": {"exists": False},
            },
        )


def _setup_phase5_context(tmp_path: Path):
    db_file = tmp_path / "phase5_sync.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    eng = create_db_engine(db_url)
    create_all_tables_for_tests(eng)
    SessionFactory = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    adapter = _FakeDurableFirebaseAdapter()

    with SessionFactory() as session:
        seed_all(session)
        kyc_user = User(
            firebase_uid="fb_p5_kyc",
            email="p5.kyc@handaan.local",
            username="p5_kyc",
            first_name="Phase5",
            last_name="KYC",
            account_status=AccountStatus.UNVERIFIED,
            email_verified=True,
        )
        session.add(kyc_user)
        session.flush()
        session.add(
            CustomerProfile(
                user_id=kyc_user.id,
                display_name="Phase5 KYC",
                verification_status=VerificationStatus.SUBMITTED,
            )
        )
        ver = AccountVerification(
            user_id=kyc_user.id,
            verification_status=VerificationStatus.SUBMITTED,
            face_verification_reference="verifications/fb_p5_kyc/face.enc",
            submitted_at=datetime.now(timezone.utc),
        )
        session.add(ver)
        session.commit()

        verified_user = session.scalar(
            select(User).where(User.email == "verified@handaan.local")
        )
        applicant_user = session.scalar(
            select(User).where(User.email == "applicant@handaan.local")
        )
        assert verified_user is not None and applicant_user is not None
        adapter.seed_uid(
            "fb_p5_kyc",
            disabled=False,
            account_status="unverified",
            verification_status="submitted",
            has_ver_doc=True,
        )
        assert verified_user.firebase_uid is not None
        adapter.seed_uid(
            verified_user.firebase_uid,
            disabled=False,
            account_status="active",
            verification_status="approved",
        )
        assert applicant_user.firebase_uid is not None
        adapter.seed_uid(
            applicant_user.firebase_uid,
            disabled=False,
            account_status="active",
            verification_status="approved",
            vendor_status="under_review",
            role="customer",
            has_ver_doc=False,
            has_app_doc=True,
        )

    return db_url, eng, SessionFactory, adapter


def test_phase5_sync_persistence_outage_recovery_and_restart_survival(tmp_path: Path):
    db_url, eng, SessionFactory, adapter = _setup_phase5_context(tmp_path)
    active_uid = {"value": ""}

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
    app.dependency_overrides[get_firebase_identity_service] = lambda: adapter

    try:
        with TestClient(app) as client:
            _set_actor(SessionFactory, active_uid, "admin@handaan.local")
            with SessionFactory() as session:
                kyc_user = session.scalar(select(User).where(User.email == "p5.kyc@handaan.local"))
                verified_user = session.scalar(select(User).where(User.email == "verified@handaan.local"))
                app_row = session.scalar(
                    select(VendorApplication).where(
                        VendorApplication.application_status == VendorApplicationStatus.UNDER_REVIEW
                    )
                )
                assert kyc_user is not None and verified_user is not None and app_row is not None
                ver_row = session.scalar(
                    select(AccountVerification).where(AccountVerification.user_id == kyc_user.id)
                )
                assert ver_row is not None
                ver_id = ver_row.id
                kyc_uid_db = kyc_user.id
                verified_id = verified_user.id
                app_id = app_row.id

            # 1. Transient Firebase outage during KYC approval, vendor approval, and restriction:
            # SQL decisions MUST remain committed while sync records persist as FAILED with sanitized audit.
            adapter.fail_verification_sync = IdentityProviderError(
                "Firestore outage token=secret123 https://firebase.internal/fail admin@handaan.local"
            )
            ver_res = client.post(
                f"/api/admin/verifications/{ver_id}/decision",
                json={"action": "approve"},
            )
            assert ver_res.status_code == 200
            assert ver_res.json()["verification_status"] == "approved"

            adapter.fail_vendor_sync = IdentityProviderError("Vendor Firestore timeout")
            ven_res = client.post(
                f"/api/admin/vendor-applications/{app_id}/decision",
                json={"action": "approve"},
            )
            assert ven_res.status_code == 200
            assert ven_res.json()["application_status"] == "approved"

            adapter.fail_auth_disable = IdentityProviderError("Auth outage")
            susp_res = client.post(
                f"/api/admin/customers/{verified_id}/restrictions",
                json={
                    "restriction_type": RestrictionType.SUSPENSION.value,
                    "reason": "Phase 5 outage resilience check",
                },
            )
            assert susp_res.status_code == 200
            restriction_id = susp_res.json()["id"]

            # Lift restriction while Firebase is STILL down: retry later must reconstruct live SQL (enabled)!
            lift_res = client.post(
                f"/api/admin/customers/{verified_id}/restrictions/{restriction_id}/lift",
                json={"reason": "Cleared during outage"},
            )
            assert lift_res.status_code == 200

            # Verify FAILED records + sanitized error & AuditTrail rows exist in SQL.
            with SessionFactory() as session:
                kyc_user_db = session.get(User, kyc_uid_db)
                verified_user_db = session.get(User, verified_id)
                assert kyc_user_db is not None and kyc_user_db.account_status == AccountStatus.ACTIVE
                assert verified_user_db is not None and verified_user_db.account_status == AccountStatus.ACTIVE
                sync_rows = list(session.scalars(select(FirebaseSyncRecord)).all())
                assert len(sync_rows) >= 3
                ver_sync = next(
                    r for r in sync_rows if r.sync_type == FirebaseSyncType.VERIFICATION_DECISION
                )
                assert ver_sync.status == FirebaseSyncStatus.FAILED
                assert ver_sync.attempt_count == 1
                assert ver_sync.last_error is not None
                assert "secret123" not in ver_sync.last_error
                assert "firebase.internal" not in ver_sync.last_error
                assert "admin@handaan.local" not in ver_sync.last_error

                # Idempotency unique key prevents duplicate logical records at DB constraint level.
                session.add(
                    FirebaseSyncRecord(
                        sync_type=FirebaseSyncType.VERIFICATION_DECISION,
                        target_entity="account_verification",
                        target_id=str(ver_id),
                        user_id=kyc_uid_db,
                        firebase_uid="fb_p5_kyc",
                        idempotency_key=ver_sync.idempotency_key,
                        desired_state="approved",
                    )
                )
                with pytest.raises(IntegrityError):
                    session.commit()
                session.rollback()

                before_sync_count = session.scalar(
                    select(func.count(FirebaseSyncRecord.id))
                )
                assert before_sync_count == len(sync_rows)

            conflict_res = client.post(
                f"/api/admin/verifications/{ver_id}/decision",
                json={"action": "reject", "reason": "Should fail"},
            )
            assert conflict_res.status_code == 409
            with SessionFactory() as session:
                assert session.scalar(select(func.count(FirebaseSyncRecord.id))) == before_sync_count

            list_res = client.get("/api/admin/sync-records", params={"status": "failed"})
            assert list_res.status_code == 200
            assert list_res.json()["total"] >= 3

        # 2. Simulate full application restart: dispose engine, recreate fresh engine + SessionFactory!
        eng.dispose()
        eng2 = create_db_engine(db_url)
        SessionFactory2 = sessionmaker(bind=eng2, autoflush=False, autocommit=False)
        adapter.fail_verification_sync = None
        adapter.fail_vendor_sync = None
        adapter.fail_auth_disable = None

        def _override_db2():
            db = SessionFactory2()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = _override_db2

        try:
            with TestClient(app) as client2:
                _set_actor(SessionFactory2, active_uid, "admin@handaan.local")

                with SessionFactory2() as s2:
                    ver_sync_2 = s2.scalar(
                        select(FirebaseSyncRecord).where(
                            FirebaseSyncRecord.sync_type == FirebaseSyncType.VERIFICATION_DECISION
                        )
                    )
                    assert ver_sync_2 is not None
                    ver_sync_id = ver_sync_2.id

                cooldown_res = client2.post(
                    f"/api/admin/sync-records/{ver_sync_id}/retry",
                    json={"force": False},
                )
                assert cooldown_res.status_code == 200
                assert cooldown_res.json()["executed"] is False
                assert cooldown_res.json()["outcome"] == "cooldown_active"

                retry_ok = client2.post(f"/api/admin/sync-records/{ver_sync_id}/retry")
                assert retry_ok.status_code == 200
                assert retry_ok.json()["executed"] is True
                assert retry_ok.json()["outcome"] == "synced"
                assert retry_ok.json()["record"]["status"] == "synced"
                assert retry_ok.json()["record"]["attempt_count"] == 2

                # Repeated retry request MUST be idempotent and NOT call Firebase again.
                calls_before = len(adapter.calls)
                retry_dup = client2.post(f"/api/admin/sync-records/{ver_sync_id}/retry")
                assert retry_dup.status_code == 200
                assert retry_dup.json()["executed"] is False
                assert retry_dup.json()["outcome"] == "already_synced"
                assert len(adapter.calls) == calls_before

                # Batch retry with force=True processes remaining FAILED records;
                # user_disabled_state reconstructs live SQL (`disabled=False`) rather than replaying stale suspension!
                batch_res = client2.post(
                    "/api/admin/sync-records/retry-due",
                    json={"limit": 20, "force": True},
                )
                assert batch_res.status_code == 200
                assert batch_res.json()["failed"] == 0
                assert batch_res.json()["synced"] >= 2

                with SessionFactory2() as s2:
                    all_rows = list(s2.scalars(select(FirebaseSyncRecord)).all())
                    assert all(r.status == FirebaseSyncStatus.SYNCED for r in all_rows)
                    verified_user_db = s2.get(User, verified_id)
                    assert verified_user_db is not None and verified_user_db.firebase_uid is not None
                    assert adapter.auth_state_by_uid[verified_user_db.firebase_uid]["disabled"] is False
                    assert adapter.firestore_by_uid["fb_p5_kyc"]["accountVerification"]["verificationStatus"] == "approved"

                    recovery_audits = list(
                        s2.scalars(
                            select(AuditTrail).where(
                                AuditTrail.target_entity == "firebase_sync_record",
                                AuditTrail.status == AuditStatus.SUCCESS,
                            )
                        ).all()
                    )
                    assert len(recovery_audits) >= 3
                    for rec_audit in recovery_audits:
                        serialized_meta = json.dumps(rec_audit.event_metadata or {})
                        assert "secret123" not in serialized_meta

                with pytest.raises(IntegrityError):
                    with eng2.begin() as conn:
                        conn.execute(text("DELETE FROM audit_trails"))
        finally:
            eng2.dispose()
    finally:
        app.dependency_overrides.clear()
        eng.dispose()


def _yield_session(SessionFactory):
    db = SessionFactory()
    try:
        yield db
    finally:
        db.close()


def test_phase5_concurrent_retry_protection_pending_and_permanent_failure(tmp_path: Path):
    db_file = tmp_path / "phase5_concurrency.db"
    eng = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    create_all_tables_for_tests(eng)
    SessionFactory = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    adapter = _FakeDurableFirebaseAdapter()

    try:
        with SessionFactory() as session:
            seed_all(session)
            cust = session.scalar(select(User).where(User.email == "verified@handaan.local"))
            assert cust is not None and cust.firebase_uid is not None
            cust_id = cust.id
            cust_fb_uid = cust.firebase_uid
            adapter.seed_uid(cust_fb_uid, disabled=False, account_status="active", verification_status="approved")

            pending_rec = FirebaseSyncRecord(
                sync_type=FirebaseSyncType.USER_DISABLED_STATE,
                target_entity="user",
                target_id=str(cust_id),
                user_id=cust_id,
                firebase_uid=cust_fb_uid,
                idempotency_key=f"concurrent-test:{uuid.uuid4().hex}",
                desired_state="enabled",
                status=FirebaseSyncStatus.PENDING,
            )
            perm_rec = FirebaseSyncRecord(
                sync_type=FirebaseSyncType.USER_DISABLED_STATE,
                target_entity="user",
                target_id=str(cust_id),
                user_id=cust_id,
                firebase_uid="missing_uid_404",
                idempotency_key=f"perm-test:{uuid.uuid4().hex}",
                desired_state="enabled",
                status=FirebaseSyncStatus.FAILED,
            )
            session.add_all([pending_rec, perm_rec])
            session.commit()
            pending_id = pending_rec.id
            perm_id = perm_rec.id

        barrier = threading.Barrier(2)
        outcomes: list[str] = []
        outcomes_lock = threading.Lock()

        orig_set_disabled = adapter.set_user_disabled
        slow_event = threading.Event()

        def _slow_set_user_disabled(*, uid: str, disabled: bool) -> None:
            orig_set_disabled(uid=uid, disabled=disabled)
            slow_event.wait(timeout=0.05)

        adapter.set_user_disabled = _slow_set_user_disabled  # type: ignore[method-assign]

        def _worker():
            with SessionFactory() as s:
                svc = FirebaseSyncService(s, identity=adapter)
                barrier.wait()
                res = svc.execute_sync_record(pending_id, is_retry=True, force=True)
                with outcomes_lock:
                    outcomes.append(res.outcome)

        t1 = threading.Thread(target=_worker)
        t2 = threading.Thread(target=_worker)
        t1.start()
        t2.start()
        t1.join(timeout=10)
        t2.join(timeout=10)

        assert sorted(outcomes) in (
            ["already_in_progress", "synced"],
            ["already_synced", "synced"],
        )
        assert len([c for c in adapter.calls if c[0] == "set_user_disabled"]) == 1

        adapter.set_user_disabled = orig_set_disabled  # type: ignore[method-assign]
        with SessionFactory() as s:
            adapter.fail_auth_disable = PermanentFirebaseSyncError("Firebase Auth user record does not exist.")
            svc = FirebaseSyncService(s, identity=adapter)
            res_perm = svc.execute_sync_record(perm_id, is_retry=True, force=True)
            assert res_perm.executed is True
            assert res_perm.outcome == "permanent_failure"
            assert res_perm.record.status == FirebaseSyncStatus.PERMANENT_FAILURE

            calls_before = len(adapter.calls)
            res_again = svc.execute_sync_record(perm_id, is_retry=True, force=True)
            assert res_again.executed is False
            assert res_again.outcome == "permanent_failure"
            assert len(adapter.calls) == calls_before
    finally:
        eng.dispose()


def test_phase5_reconciliation_discrepancies_idempotency_and_rbac(tmp_path: Path):
    _, eng, SessionFactory, adapter = _setup_phase5_context(tmp_path)
    active_uid = {"value": ""}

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
    app.dependency_overrides[get_firebase_identity_service] = lambda: adapter

    try:
        with TestClient(app) as client:
            with SessionFactory() as session:
                kyc_user = session.scalar(select(User).where(User.email == "p5.kyc@handaan.local"))
                verified_user = session.scalar(select(User).where(User.email == "verified@handaan.local"))
                admin_user = session.scalar(select(User).where(User.email == "admin@handaan.local"))
                assert kyc_user is not None and verified_user is not None and admin_user is not None
                ver_row = session.scalar(select(AccountVerification).where(AccountVerification.user_id == kyc_user.id))
                assert ver_row is not None
                kyc_uid = kyc_user.id
                verified_uid = verified_user.id
                admin_user_id = admin_user.id
                ver_row.verification_status = VerificationStatus.APPROVED
                kyc_user.account_status = AccountStatus.ACTIVE
                verified_user.account_status = AccountStatus.SUSPENDED
                session.commit()

            # 1. Customer & Vendor cannot access sync or reconciliation endpoints (403).
            for actor_email in ("verified@handaan.local", "vendor@handaan.local"):
                _set_actor(SessionFactory, active_uid, actor_email)
                assert client.get("/api/admin/sync-records").status_code == 403
                assert client.post(f"/api/admin/reconciliation/users/{kyc_uid}").status_code == 403
                assert client.post("/api/admin/reconciliation/run").status_code == 403
                assert client.get("/api/super-admin/firebase-sync").status_code == 403

            # 2. Super Admin is blocked from System Admin sync/reconciliation endpoints (403)
            #    but CAN access sanitized read-only Super Admin monitoring view (200).
            _set_actor(SessionFactory, active_uid, "superadmin@handaan.local")
            assert client.get("/api/admin/sync-records").status_code == 403
            assert client.post("/api/admin/sync-records/retry-due").status_code == 403
            assert client.post(f"/api/admin/reconciliation/users/{kyc_uid}").status_code == 403
            sa_mon = client.get("/api/super-admin/firebase-sync")
            assert sa_mon.status_code == 200
            assert "summary" in sa_mon.json()

            # 3. System Admin is blocked from Super Admin monitor (403) & invalid targets return 404.
            _set_actor(SessionFactory, active_uid, "admin@handaan.local")
            assert client.get("/api/super-admin/firebase-sync").status_code == 403
            assert client.get(f"/api/admin/sync-records/{uuid.uuid4()}").status_code == 404
            assert client.post(f"/api/admin/reconciliation/users/{admin_user_id}").status_code == 404

            # 4. Outdated Firebase state (SQL approved, Firebase submitted) -> reconciled!
            rec_res = client.post(f"/api/admin/reconciliation/users/{kyc_uid}")
            assert rec_res.status_code == 200
            item = rec_res.json()["items"][0]
            assert item["outcome"] == "reconciled"
            assert "verification_status_mismatch" in item["discrepancies"]
            assert adapter.firestore_by_uid["fb_p5_kyc"]["accountVerification"]["verificationStatus"] == "approved"

            # Repeated reconciliation is idempotent: second run reports in_sync with zero writes!
            calls_before = len(adapter.calls)
            rec_again = client.post(f"/api/admin/reconciliation/users/{kyc_uid}")
            assert rec_again.status_code == 200
            assert rec_again.json()["items"][0]["outcome"] == "in_sync"
            assert rec_again.json()["items"][0]["sync_record_ids"] == []
            assert not any(
                c[0] in {"set_user_disabled", "sync_verification_decision", "sync_vendor_application_decision"}
                for c in adapter.calls[calls_before:]
            )

            # 5. Missing Firebase Auth record flagged cleanly (NOT mistaken for in_sync).
            with SessionFactory() as session:
                vu = session.get(User, verified_uid)
                assert vu is not None and vu.firebase_uid is not None
                adapter.auth_state_by_uid.pop(vu.firebase_uid, None)
            missing_rec = client.post(f"/api/admin/reconciliation/users/{verified_uid}")
            assert missing_rec.status_code == 200
            assert missing_rec.json()["failed"] == 1
            assert "missing_firebase_auth_user" in missing_rec.json()["items"][0]["discrepancies"]

            # 6. Provider outage during reconciliation -> failed + AuditTrail FAILED (SQL unchanged).
            adapter.fail_inspection = IdentityProviderError("Firestore read timeout")
            outage_rec = client.post(f"/api/admin/reconciliation/users/{kyc_uid}")
            assert outage_rec.status_code == 200
            assert outage_rec.json()["failed"] == 1
            assert "provider_error" in outage_rec.json()["items"][0]["discrepancies"]
            adapter.fail_inspection = None

            # 7. Reconciliation history endpoint & batch run work cleanly.
            batch_rec = client.post("/api/admin/reconciliation/run", json={"limit": 10})
            assert batch_rec.status_code == 200
            assert batch_rec.json()["total_inspected"] >= 2

            hist = client.get("/api/admin/reconciliation/results")
            assert hist.status_code == 200
            assert hist.json()["total"] >= 4
            assert "firebase_token" not in hist.text
    finally:
        app.dependency_overrides.clear()
        eng.dispose()


def test_phase5_alembic_migration_round_trip_and_audit_trigger_coexistence(
    tmp_path: Path,
    capsys,
):
    db_file = tmp_path / "phase5_migration.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_ROOT / "app" / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url.replace("%", "%%"))

    command.upgrade(cfg, "e4f1a9b8c206")
    conn = sqlite3.connect(db_file)
    try:
        conn.execute(
            "INSERT INTO audit_trails "
            "(id, created_at, updated_at, is_seed_data, user_id, user_name, actor_role, date_time, status, action_type, severity, description) "
            "VALUES (?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 0, 'u1', 'Pre Phase5', 'system_admin', CURRENT_TIMESTAMP, 'SUCCESS', 'ADMINISTRATIVE_ACTION', 'INFO', 'Pre-Phase5 audit')",
            (uuid.uuid4().hex,),
        )
        conn.commit()
    finally:
        conn.close()

    command.upgrade(cfg, "head")
    conn = sqlite3.connect(db_file)
    try:
        tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
        }
        assert "firebase_sync_records" in tables
        triggers = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'trigger' AND tbl_name = 'audit_trails'"
            ).fetchall()
        }
        assert {SQLITE_UPDATE_TRIGGER, SQLITE_DELETE_TRIGGER}.issubset(triggers)
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("DELETE FROM audit_trails")
    finally:
        conn.close()

    command.downgrade(cfg, "e4f1a9b8c206")
    conn = sqlite3.connect(db_file)
    try:
        tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
        }
        assert "firebase_sync_records" not in tables
        assert conn.execute("SELECT COUNT(*) FROM audit_trails").fetchone()[0] == 1
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE audit_trails SET description = 'tamper'")
    finally:
        conn.close()

    command.upgrade(cfg, "head")
    cfg_pg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg_pg.set_main_option("script_location", str(BACKEND_ROOT / "app" / "migrations"))
    cfg_pg.set_main_option("sqlalchemy.url", "postgresql+psycopg://user:pass@localhost:5432/handaan")
    capsys.readouterr()
    command.upgrade(cfg_pg, "e4f1a9b8c206:f6a2b8c9d307", sql=True)
    pg_sql = capsys.readouterr().out
    assert "CREATE TABLE firebase_sync_records" in pg_sql
    assert "uq_firebase_sync_records_idempotency_key" in pg_sql


@pytest.mark.skipif(
    not _can_connect_postgres(_LIVE_PG_URL),
    reason="Live PostgreSQL instance/driver unavailable (set TEST_POSTGRES_URL to execute).",
)
def test_phase5_postgresql_live_sync_migration_and_concurrency():
    assert _LIVE_PG_URL is not None
    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_ROOT / "app" / "migrations"))
    cfg.set_main_option("sqlalchemy.url", _LIVE_PG_URL.replace("%", "%%"))

    # Full upgrade -> downgrade -> re-upgrade round-trip on live PostgreSQL.
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "d9b2e7c4a105")
    command.upgrade(cfg, "head")

    pg_eng = create_db_engine(_LIVE_PG_URL)
    SessionFactory = sessionmaker(bind=pg_eng, autoflush=False, autocommit=False)
    adapter = _FakeDurableFirebaseAdapter()
    try:
        with SessionFactory() as session:
            seed_all(session)
            cust = session.scalar(select(User).where(User.email == "verified@handaan.local"))
            assert cust is not None and cust.firebase_uid is not None
            cust_id = cust.id
            cust_fb_uid = cust.firebase_uid
            adapter.seed_uid(cust_fb_uid, disabled=False, account_status="active", verification_status="approved")

            rec = FirebaseSyncRecord(
                sync_type=FirebaseSyncType.USER_DISABLED_STATE,
                target_entity="user",
                target_id=str(cust_id),
                user_id=cust_id,
                firebase_uid=cust_fb_uid,
                idempotency_key=f"pg-live-sync:{uuid.uuid4().hex}",
                desired_state="enabled",
                status=FirebaseSyncStatus.PENDING,
            )
            session.add(rec)
            session.commit()
            rec_id = rec.id

        barrier = threading.Barrier(2)
        outcomes: list[str] = []
        lock = threading.Lock()

        def _pg_worker():
            with SessionFactory() as s:
                svc = FirebaseSyncService(s, identity=adapter)
                barrier.wait()
                res = svc.execute_sync_record(rec_id, is_retry=True, force=True)
                with lock:
                    outcomes.append(res.outcome)

        t1 = threading.Thread(target=_pg_worker)
        t2 = threading.Thread(target=_pg_worker)
        t1.start()
        t2.start()
        t1.join(timeout=15)
        t2.join(timeout=15)

        assert "synced" in outcomes
        assert len([c for c in adapter.calls if c[0] == "set_user_disabled"]) == 1

        # Verify Phase 4 audit trigger remains enforced on live PostgreSQL alongside Phase 5.
        with pytest.raises(DBAPIError):
            with pg_eng.begin() as conn:
                conn.execute(text("DELETE FROM audit_trails"))
    finally:
        pg_eng.dispose()
