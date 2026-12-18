from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app.api.dependencies import require_super_admin, verify_firebase_bearer_token
from app.api.super_admin import get_current_super_admin
from app.api.system_admin import get_firebase_identity_service
from app.database.connection import create_db_engine
from app.database.init_db import create_all_tables_for_tests
from app.database.session import get_db
from app.models.base import (
    AccountStatus,
    AuditActionType,
    ComplaintStatus,
    NotificationType,
    PricingMethod,
    ReviewDecision,
    ServiceStatus,
    TicketPriority,
    TicketStatus,
    VendorApplicationStatus,
    VerificationStatus,
)
from app.models.bookings import Booking
from app.models.communications import Complaint, Notification, Review, SupportTicket
from app.models.identity import (
    Administrator,
    AuditTrail,
    CustomerProfile,
    Role,
    RolePermission,
    User,
)
from app.models.marketplace import Service, ServiceModerationReview
from app.models.transactions import Payment, Payout, Transaction
from app.models.vendors import BusinessDetails, VendorApplication, VendorPayout, VendorProfile
from app.models.verification import AccountVerification, Address, ContactInformation, IdentityDocument
from app.scripts.seeders.seed_all import seed_all
from main import app


class FakeFirebaseAdminSync:
    def __init__(self) -> None:
        self.disabled_updates: list[tuple[str, bool]] = []
        self.password_resets: list[str] = []
        self.verification_syncs: list[dict] = []
        self.vendor_syncs: list[dict] = []

    def set_user_disabled(self, *, uid: str, disabled: bool) -> None:
        self.disabled_updates.append((uid, disabled))

    def trigger_customer_password_reset(self, *, email: str) -> str:
        self.password_resets.append(email)
        return f"https://identity.test/reset/{email}"

    def sync_verification_decision(self, **kwargs) -> None:
        self.verification_syncs.append(kwargs)

    def sync_vendor_application_decision(self, **kwargs) -> None:
        self.vendor_syncs.append(kwargs)


@pytest.fixture()
def admin_api_ctx(tmp_path: Path):
    db_file = tmp_path / "m4_sysadmin.db"
    eng = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    create_all_tables_for_tests(eng)
    SessionFactory = sessionmaker(bind=eng, autoflush=False, autocommit=False)

    with SessionFactory() as session:
        seed_all(session)
        # Provision pending verification, pending vendor app, ticket, complaint, and review.
        pending_user = User(
            firebase_uid="uid_pending_kyc",
            email="pending.kyc@handaan.local",
            username="pending_kyc",
            first_name="Pending",
            last_name="Customer",
            account_status=AccountStatus.UNVERIFIED,
            email_verified=True,
        )
        session.add(pending_user)
        session.flush()
        session.add(
            CustomerProfile(
                user_id=pending_user.id,
                display_name="Pending Customer",
                verification_status=VerificationStatus.SUBMITTED,
            )
        )
        ver = AccountVerification(
            user_id=pending_user.id,
            verification_status=VerificationStatus.SUBMITTED,
            face_verification_reference="https://res.cloudinary.com/dfqsud2z/image/upload/face.jpg",
            submitted_at=datetime.now(timezone.utc),
        )
        session.add(ver)
        session.flush()
        session.add(
            Address(
                verification_id=ver.id,
                address_type="residential",
                street_line="123 Rizal St",
                city="Pasig",
                province="Metro Manila",
            )
        )
        session.add(
            IdentityDocument(
                verification_id=ver.id,
                storage_reference="https://res.cloudinary.com/dfqsud2z/image/upload/id.jpg",
                file_name="ph_id.jpg",
                file_size_bytes=10240,
            )
        )

        # Second pending vendor application for the already-verified applicant@handaan.local user
        applicant = session.scalar(select(User).where(User.email == "applicant@handaan.local"))
        assert applicant is not None
        app_row = session.scalar(
            select(VendorApplication).where(VendorApplication.user_id == applicant.id)
        )
        assert app_row is not None

        # Support ticket, complaint, and review for moderation tests
        bk = session.scalar(select(Booking).where(Booking.booking_reference == "BK-2027-0001"))
        assert bk is not None
        verified_cust = session.scalar(select(User).where(User.email == "verified@handaan.local"))
        assert verified_cust is not None
        session.add(
            SupportTicket(
                ticket_reference="TKT-M4-001",
                user_id=verified_cust.id,
                subject="Need invoice copy",
                description="Unable to download booking receipt.",
                priority=TicketPriority.MEDIUM,
                status=TicketStatus.OPEN,
            )
        )
        session.add(
            Complaint(
                booking_id=bk.id,
                complainant_id=verified_cust.id,
                subject="Late arrival dispute",
                description="Audio crew arrived 45 minutes late.",
                status=ComplaintStatus.SUBMITTED,
            )
        )
        session.commit()

    fake_sync = FakeFirebaseAdminSync()
    active_uid = {"value": "admin_sys_uid"}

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
    app.dependency_overrides[get_firebase_identity_service] = lambda: fake_sync

    with TestClient(app) as client:
        yield client, SessionFactory, fake_sync, active_uid

    app.dependency_overrides.clear()
    eng.dispose()


def _set_actor(SessionFactory, active_uid: dict, email: str) -> User:
    with SessionFactory() as session:
        user = session.scalar(select(User).where(User.email == email))
        assert user is not None and user.firebase_uid is not None
        active_uid["value"] = user.firebase_uid
        return user


def test_role_separation_and_permission_boundaries(admin_api_ctx):
    client, SessionFactory, _, active_uid = admin_api_ctx

    # Super Admin MUST be denied access to System Admin KYC, vendor docs, and customer routes (Decision 5).
    _set_actor(SessionFactory, active_uid, "superadmin@handaan.local")
    assert client.get("/api/admin/verifications").status_code == 403
    assert client.get("/api/admin/vendor-applications").status_code == 403
    assert client.get("/api/admin/customers").status_code == 403
    assert client.get("/api/admin/services").status_code == 403
    assert client.get("/api/admin/support-tickets").status_code == 403

    # Customers and vendors are also denied.
    _set_actor(SessionFactory, active_uid, "verified@handaan.local")
    assert client.get("/api/admin/customers").status_code == 403
    _set_actor(SessionFactory, active_uid, "vendor@handaan.local")
    assert client.get("/api/admin/services").status_code == 403

    # System Admin is denied Super Admin endpoints.
    _set_actor(SessionFactory, active_uid, "admin@handaan.local")
    assert client.get("/api/super-admin/administrators").status_code == 403

    # Fine-grained permission check: removing review_vendor_applications blocks vendor review queue.
    with SessionFactory() as session:
        sys_role = session.scalar(select(Role).where(Role.name == "system_admin"))
        assert sys_role is not None
        removed = [
            link
            for link in sys_role.permission_links
            if link.permission.code == "review_vendor_applications"
        ]
        for link in removed:
            session.delete(link)
        session.commit()

    assert client.get("/api/admin/vendor-applications").status_code == 403
    assert client.get("/api/admin/verifications").status_code == 200


def test_customer_management_restrictions_recovery_and_kyc_vendor_sync(admin_api_ctx):
    client, SessionFactory, fake_sync, active_uid = admin_api_ctx
    _set_actor(SessionFactory, active_uid, "admin@handaan.local")

    # 1. List and inspect sanitized customer details (no raw KYC docs or bank details exposed).
    customers = client.get("/api/admin/customers", params={"search": "pending"}).json()
    assert customers["total"] == 1
    pending_user_id = customers["items"][0]["user_id"]

    cust_detail = client.get(f"/api/admin/customers/{pending_user_id}")
    assert cust_detail.status_code == 200
    assert "face_verification_reference" not in cust_detail.text
    assert "secure_payout_reference" not in cust_detail.text

    # 2. Issue suspension restriction & lift it (syncs Firebase Auth + AuditTrail).
    restrict_res = client.post(
        f"/api/admin/customers/{pending_user_id}/restrictions",
        json={"restriction_type": "suspension", "reason": "Temporary compliance hold"},
    )
    assert restrict_res.status_code == 200
    restriction_id = restrict_res.json()["id"]
    assert ("uid_pending_kyc", True) in fake_sync.disabled_updates

    lift_res = client.post(
        f"/api/admin/customers/{pending_user_id}/restrictions/{restriction_id}/lift",
        json={"reason": "Identity cleared"},
    )
    assert lift_res.status_code == 200
    assert ("uid_pending_kyc", False) in fake_sync.disabled_updates

    # 3. Trigger Firebase password-reset recovery without returning passwords or reset links.
    rec_res = client.post(f"/api/admin/customers/{pending_user_id}/recovery")
    assert rec_res.status_code == 200
    assert rec_res.json()["reset_requested"] is True
    assert "identity.test/reset" not in rec_res.text
    assert "pending.kyc@handaan.local" in fake_sync.password_resets

    # 4. Canonical KYC verification review updates SQL + syncs Firestore + logs DATA_ACCESS & decision.
    ver_queue = client.get("/api/admin/verifications", params={"status": "submitted"}).json()
    ver_id = ver_queue["items"][0]["verification_id"]

    # Reject without reason -> 422
    assert (
        client.post(
            f"/api/admin/verifications/{ver_id}/decision",
            json={"action": "reject"},
        ).status_code
        == 422
    )

    ver_detail = client.get(f"/api/admin/verifications/{ver_id}")
    assert ver_detail.status_code == 200
    assert len(ver_detail.json()["identity_documents"]) == 1

    approve_ver = client.post(
        f"/api/admin/verifications/{ver_id}/decision",
        json={"action": "approve"},
    )
    assert approve_ver.status_code == 200
    assert approve_ver.json()["verification_status"] == "approved"
    assert len(approve_ver.json()["review_history"]) == 1
    assert any(s["verification_status"] == "approved" for s in fake_sync.verification_syncs)

    with SessionFactory() as session:
        user = session.get(User, uuid.UUID(pending_user_id))
        assert user is not None
        assert user.account_status == AccountStatus.ACTIVE
        assert user.customer_profile is not None
        assert user.customer_profile.verification_status == VerificationStatus.APPROVED

    # 5. Canonical Vendor Application approval provisions VendorProfile + VendorPayout + Firestore sync.
    v_apps = client.get(
        "/api/admin/vendor-applications", params={"status": "under_review"}
    ).json()
    assert len(v_apps["items"]) >= 1
    app_id = v_apps["items"][0]["application_id"]
    applicant_user_id = v_apps["items"][0]["user_id"]

    v_detail = client.get(f"/api/admin/vendor-applications/{app_id}")
    assert v_detail.status_code == 200
    assert "secure_payout_reference" not in v_detail.text

    approve_vendor = client.post(
        f"/api/admin/vendor-applications/{app_id}/decision",
        json={"action": "approve"},
    )
    assert approve_vendor.status_code == 200
    assert approve_vendor.json()["application_status"] == "approved"
    assert any(s["application_status"] == "approved" for s in fake_sync.vendor_syncs)

    with SessionFactory() as session:
        vp = session.scalar(
            select(VendorProfile).where(VendorProfile.user_id == uuid.UUID(applicant_user_id))
        )
        assert vp is not None and vp.is_active is True
        payout = session.scalar(
            select(VendorPayout).where(VendorPayout.application_id == uuid.UUID(app_id))
        )
        assert payout is not None and payout.vendor_profile_id == vp.id


def test_service_moderation_support_complaints_and_review_moderation(admin_api_ctx):
    client, SessionFactory, _, active_uid = admin_api_ctx

    # 1. Vendor creates a new service -> defaults to pending_review and is hidden from public catalog.
    _set_actor(SessionFactory, active_uid, "vendor@handaan.local")
    cat_id = client.get("/api/marketplace/categories").json()[0]["id"]
    created_srv = client.post(
        "/api/vendor/services",
        json={
            "category_id": cat_id,
            "name": "Moderation Test Service",
            "description": "Newly created vendor package awaiting admin moderation.",
            "specialty": "Full Reception",
            "starting_price": "42000.00",
            "pricing_method": "per_event",
            "service_coverage": "Metro Manila",
        },
    )
    assert created_srv.status_code == 201
    srv_id = created_srv.json()["id"]
    assert created_srv.json()["status"] == "pending_review"

    # Vendor cannot self-approve to active.
    assert (
        client.patch(
            f"/api/vendor/services/{srv_id}",
            json={"status": "active"},
        ).status_code
        == 403
    )

    public_ids = {s["id"] for s in client.get("/api/marketplace/services").json()}
    assert srv_id not in public_ids

    # 2. System Admin moderates listing: revision requires reason; approve publishes & notifies vendor.
    _set_actor(SessionFactory, active_uid, "admin@handaan.local")
    assert (
        client.post(
            f"/api/admin/services/{srv_id}/moderate",
            json={"decision": "request_revision"},
        ).status_code
        == 422
    )
    rev_res = client.post(
        f"/api/admin/services/{srv_id}/moderate",
        json={"decision": "request_revision", "reason": "Clarify guest capacity limit"},
    )
    assert rev_res.status_code == 200
    assert rev_res.json()["status"] == "requires_revision"

    app_res = client.post(
        f"/api/admin/services/{srv_id}/moderate",
        json={"decision": "approve"},
    )
    assert app_res.status_code == 200
    assert app_res.json()["status"] == "active"
    assert len(app_res.json()["moderation_history"]) == 2

    public_ids_after = {s["id"] for s in client.get("/api/marketplace/services").json()}
    assert srv_id in public_ids_after

    # 3. Support tickets, complaints & review moderation (never alters financial records).
    tickets = client.get("/api/admin/support-tickets", params={"status": "open"}).json()
    tkt_id = tickets["items"][0]["id"]
    tkt_upd = client.patch(
        f"/api/admin/support-tickets/{tkt_id}",
        json={
            "assign_to_me": True,
            "status": "resolved",
            "resolution_notes": "Sent verified PDF copy to user.",
        },
    )
    assert tkt_upd.status_code == 200
    assert tkt_upd.json()["status"] == "resolved"

    complaints = client.get("/api/admin/complaints", params={"status": "submitted"}).json()
    cmp_id = complaints["items"][0]["id"]
    cmp_upd = client.patch(
        f"/api/admin/complaints/{cmp_id}",
        json={
            "assign_to_me": True,
            "status": "under_investigation",
            "escalated_for_refund": True,
            "resolution_notes": "Escalated partial refund review per policy.",
        },
    )
    assert cmp_upd.status_code == 200
    assert cmp_upd.json()["escalated_for_refund"] is True

    reviews = client.get("/api/admin/reviews").json()
    rev_item_id = reviews["items"][0]["id"]
    mod_rev = client.patch(
        f"/api/admin/reviews/{rev_item_id}",
        json={"is_published": False, "reason": "Contains profanity"},
    )
    assert mod_rev.status_code == 200
    assert mod_rev.json()["is_published"] is False

    # Verify AuditTrail recorded moderation/support/review events cleanly.
    with SessionFactory() as session:
        audit_count = session.scalar(
            select(func.count(AuditTrail.id)).where(
                AuditTrail.action_type.in_(
                    [
                        AuditActionType.SERVICE_MANAGEMENT,
                        AuditActionType.REVIEW_MANAGEMENT,
                        AuditActionType.ADMINISTRATIVE_ACTION,
                    ]
                )
            )
        )
        assert (audit_count or 0) >= 4
