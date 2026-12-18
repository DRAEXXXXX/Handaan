import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app.database.connection import create_db_engine
from app.database.init_db import create_all_tables_for_tests
from app.models.base import (
    AccountStatus,
    AdminRoleType,
    AdminStatus,
    AuditActionType,
    AuditSeverity,
    AuditStatus,
    RestorationStatus,
)
from app.models.identity import (
    Administrator,
    AuditTrail,
    AuditTrailImmutableError,
    Role,
    SoftDeletedAdministrator,
    User,
)
from app.schemas.super_admin import SystemAdminCreate, SystemAdminUpdate
from app.services.admin_authorization import (
    AdminAuthorizationService,
    actor_from_administrator,
)
from app.services.admin_management_service import AdminManagementService
from app.services.audit_trail_service import (
    AuditTrailService,
    sanitize_audit_metadata,
)
from app.services.errors import (
    AuthorizationError,
    ConflictError,
    ProviderError,
    ValidationError,
)
from app.services.firebase_identity_service import IdentityProviderError


class FakeIdentityProvider:
    """Deterministic stand-in for Firebase Auth + Firestore profile sync."""

    def __init__(self) -> None:
        self._counter = 0
        self.uid_by_email: dict[str, str] = {}
        self.email_by_uid: dict[str, str] = {}
        self.disabled: dict[str, bool] = {}
        self.deleted: set[str] = set()
        self.synced_profiles: list[dict] = []
        self.fail_recovery = False
        self.fail_status_sync = False

    def provision_admin_identity(self, *, email: str, display_name: str):
        if email in self.uid_by_email:
            raise IdentityProviderError("The provider already has this email.")
        self._counter += 1
        uid = f"fake-uid-{self._counter}"
        self.uid_by_email[email] = uid
        self.email_by_uid[uid] = email
        self.disabled[uid] = False
        return uid, f"https://identity.test/setup/{uid}"

    def generate_admin_recovery_link(self, *, email: str) -> str:
        if self.fail_recovery:
            raise IdentityProviderError("Provider unavailable.")
        uid = self.uid_by_email[email]
        return f"https://identity.test/recover/{uid}"

    def set_admin_disabled(self, *, uid: str, disabled: bool) -> None:
        if self.fail_status_sync:
            raise IdentityProviderError("Provider status sync failed.")
        self.disabled[uid] = disabled

    def update_admin_email(self, *, uid: str, email: str) -> None:
        old = self.email_by_uid[uid]
        self.uid_by_email.pop(old, None)
        self.uid_by_email[email] = uid
        self.email_by_uid[uid] = email

    def get_admin_identity(self, *, uid: str):
        if uid in self.deleted:
            raise IdentityProviderError("Provider identity no longer exists.")
        return {
            "uid": uid,
            "email": self.email_by_uid.get(uid),
            "disabled": self.disabled.get(uid, False),
            "emailVerified": False,
        }

    def delete_admin_identity(self, *, uid: str) -> None:
        self.deleted.add(uid)

    def sync_administrator_profile(self, **values) -> None:
        self.synced_profiles.append(values)


@pytest.fixture()
def db_session():
    engine = create_db_engine("sqlite:///:memory:")
    create_all_tables_for_tests(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = factory()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def seeded(db_session):
    from app.scripts.seeders.seed_admins import seed_admins

    seed_admins(db_session)
    db_session.commit()
    return db_session


def _user(session, email: str) -> User:
    user = session.scalar(select(User).where(User.email == email))
    assert user is not None
    return user


def _super_actor(session):
    return actor_from_administrator(
        _user(session, "superadmin@handaan.local").administrator
    )


def _system_actor(session):
    return actor_from_administrator(
        _user(session, "admin@handaan.local").administrator
    )


def _audit_statuses(session, correlation_id: str) -> list[AuditStatus]:
    rows = session.scalars(
        select(AuditTrail)
        .where(AuditTrail.correlation_id == correlation_id)
        .order_by(AuditTrail.created_at)
    ).all()
    return [row.status for row in rows]


def _create_payload(email: str = "jane.doe@example.com") -> SystemAdminCreate:
    return SystemAdminCreate(
        first_name="Jane",
        last_name="Doe",
        email=email,
        username=email.split("@")[0].replace(".", "_"),
        contact_number="+63 917 000 0000",
        account_status=AdminStatus.ACTIVE,
    )


def test_create_system_admin_provisions_identity_and_audits(seeded):
    actor = _super_actor(seeded)
    provider = FakeIdentityProvider()
    service = AdminManagementService(seeded, identity=provider)

    result = service.create_system_admin(actor, _create_payload())

    assert result.requires_password_setup is True
    assert result.setup_link and result.setup_link.startswith("https://identity.test/")
    admin = seeded.scalar(
        select(Administrator)
        .join(User)
        .where(User.email == "jane.doe@example.com")
    )
    assert admin is not None
    assert admin.admin_role == AdminRoleType.SYSTEM_ADMIN
    assert admin.status == AdminStatus.ACTIVE
    assert admin.contact_number == "+63 917 000 0000"
    assert admin.created_by_id == actor.admin_id
    assert admin.user.firebase_uid in provider.uid_by_email.values()
    assert admin.user.account_status == AccountStatus.ACTIVE

    # No plaintext password or credential is ever persisted on the ORM record.
    assert not hasattr(admin, "password")
    assert not hasattr(admin.user, "password_hash")

    roles = _audit_statuses(seeded, _latest_correlation(seeded))
    assert roles == [AuditStatus.ATTEMPT, AuditStatus.SUCCESS]
    assert provider.synced_profiles, "Firestore administrator mirror must be updated"


def _latest_correlation(session) -> str:
    record = session.scalar(
        select(AuditTrail).order_by(AuditTrail.created_at.desc()).limit(1)
    )
    assert record is not None
    return record.correlation_id


def test_create_system_admin_conflict_records_failed_attempt(seeded):
    actor = _super_actor(seeded)
    provider = FakeIdentityProvider()
    service = AdminManagementService(seeded, identity=provider)

    service.create_system_admin(actor, _create_payload())

    with pytest.raises(ConflictError):
        service.create_system_admin(actor, _create_payload())

    records = seeded.scalars(
        select(AuditTrail).order_by(AuditTrail.created_at.desc()).limit(2)
    ).all()
    records = list(reversed(records))
    assert [r.status for r in records] == [AuditStatus.ATTEMPT, AuditStatus.FAILED]
    assert records[0].correlation_id == records[1].correlation_id
    assert "already exists" in (records[1].failure_reason or "")


def test_non_super_admin_is_denied_and_audited(seeded):
    system_actor = _system_actor(seeded)
    service = AdminManagementService(seeded, identity=FakeIdentityProvider())

    with pytest.raises(AuthorizationError):
        service.list_administrators(system_actor)

    denied = seeded.scalar(
        select(AuditTrail).where(AuditTrail.status == AuditStatus.FAILED)
    )
    assert denied is not None
    assert denied.actor_role == AdminRoleType.SYSTEM_ADMIN.value
    assert "Super Admin privileges" in (denied.failure_reason or "")

    # The resolver used by the FastAPI dependency performs the same denial.
    with pytest.raises(AuthorizationError):
        AdminAuthorizationService(seeded).resolve_active_super_admin(
            system_actor.firebase_uid
        )


def test_update_system_admin_edits_permitted_fields_and_syncs_status(seeded):
    actor = _super_actor(seeded)
    provider = FakeIdentityProvider()
    service = AdminManagementService(seeded, identity=provider)
    created = service.create_system_admin(actor, _create_payload())
    uid = _user(seeded, "jane.doe@example.com").firebase_uid

    updated = service.update_system_admin(
        actor,
        created.administrator.id,
        SystemAdminUpdate(
            first_name="Janet",
            contact_number="+63 918 111 2222",
            email="janet.doe@example.com",
            account_status=AdminStatus.SUSPENDED,
        ),
    )

    assert updated.first_name == "Janet"
    assert updated.email == "janet.doe@example.com"
    assert updated.contact_number == "+63 918 111 2222"
    assert updated.account_status == AdminStatus.SUSPENDED
    assert provider.disabled[uid] is True
    target = seeded.get(Administrator, created.administrator.id)
    assert target.user.account_status == AccountStatus.SUSPENDED
    assert target.last_modified_by_id == actor.admin_id

    assert (
        seeded.scalar(
            select(func.count(AuditTrail.id)).where(
                AuditTrail.status == AuditStatus.SUCCESS,
                AuditTrail.action_type == AuditActionType.ACCOUNT_MANAGEMENT,
            )
        )
        >= 2
    )


def test_recovery_generates_provider_link_and_audits_failures(seeded):
    actor = _super_actor(seeded)
    provider = FakeIdentityProvider()
    service = AdminManagementService(seeded, identity=provider)
    created = service.create_system_admin(actor, _create_payload())

    result = service.initiate_account_recovery(actor, created.administrator.id)
    assert result.recovery_link and "/recover/" in result.recovery_link
    assert result.email == "jane.doe@example.com"

    provider.fail_recovery = True
    with pytest.raises(ProviderError):
        service.initiate_account_recovery(actor, created.administrator.id)

    failed = seeded.scalar(
        select(AuditTrail)
        .where(
            AuditTrail.action_type == AuditActionType.ACCOUNT_RECOVERY,
            AuditTrail.status == AuditStatus.FAILED,
        )
        .order_by(AuditTrail.created_at.desc())
    )
    assert failed is not None
    assert failed.failure_reason


def test_soft_delete_requires_reason_and_blocks_self_deletion(seeded):
    actor = _super_actor(seeded)
    service = AdminManagementService(seeded, identity=FakeIdentityProvider())

    with pytest.raises(ValidationError):
        service.soft_delete_system_admin(actor, actor.admin_id, "no")

    with pytest.raises(ConflictError):
        service.soft_delete_system_admin(
            actor, actor.admin_id, "Attempting self deletion for testing."
        )

    # The blocked attempt is append-only evidence, not silently discarded.
    failures = seeded.scalars(
        select(AuditTrail).where(
            AuditTrail.status == AuditStatus.FAILED,
            AuditTrail.action_type == AuditActionType.ACCOUNT_MANAGEMENT,
        )
    ).all()
    assert failures


def test_soft_delete_creates_history_and_revokes_access(seeded):
    actor = _super_actor(seeded)
    provider = FakeIdentityProvider()
    service = AdminManagementService(seeded, identity=provider)
    created = service.create_system_admin(actor, _create_payload())
    target = created.administrator
    uid = _user(seeded, "jane.doe@example.com").firebase_uid

    record = service.soft_delete_system_admin(
        actor, target.id, "Repeated policy violations."
    )

    assert record.restoration_status == RestorationStatus.PENDING
    assert record.deleted_by == actor.admin_id
    assert record.deleted_by_name == actor.user_name
    assert record.deletion_reason == "Repeated policy violations."
    assert record.email == "jane.doe@example.com"

    stored = seeded.get(Administrator, target.id)
    assert stored.deleted_at is not None
    assert stored.status == AdminStatus.SUSPENDED
    assert stored.user.deleted_at is not None
    assert stored.user.account_status == AccountStatus.DEACTIVATED
    assert provider.disabled[uid] is True

    # The live auth token no longer passes backend authorization.
    with pytest.raises(AuthorizationError):
        AdminAuthorizationService(seeded).resolve_active_super_admin(uid)

    # Editing and recovery are blocked while the account is soft-deleted.
    with pytest.raises(ConflictError):
        service.update_system_admin(actor, target.id, SystemAdminUpdate(first_name="X"))
    with pytest.raises(ConflictError):
        service.initiate_account_recovery(actor, target.id)

    success = seeded.scalar(
        select(AuditTrail)
        .where(
            AuditTrail.status == AuditStatus.SUCCESS,
            AuditTrail.action_type == AuditActionType.ACCOUNT_MANAGEMENT,
            AuditTrail.target_id == str(target.id),
        )
        .order_by(AuditTrail.created_at.desc())
    )
    assert success is not None
    assert success.event_metadata["reason"] == "Repeated policy violations."


def test_restore_reactivates_provider_and_marks_history(seeded):
    actor = _super_actor(seeded)
    provider = FakeIdentityProvider()
    service = AdminManagementService(seeded, identity=provider)
    created = service.create_system_admin(actor, _create_payload())
    target = created.administrator
    uid = _user(seeded, "jane.doe@example.com").firebase_uid

    record = service.soft_delete_system_admin(
        actor, target.id, "Temporary suspension for investigation."
    )
    restored = service.restore_system_admin(actor, record.id)

    assert restored.account_status == AdminStatus.ACTIVE
    stored = seeded.get(Administrator, target.id)
    assert stored.deleted_at is None
    assert stored.user.deleted_at is None
    assert stored.user.account_status == AccountStatus.ACTIVE
    assert provider.disabled[uid] is False

    history = seeded.get(SoftDeletedAdministrator, record.id)
    assert history.restoration_status == RestorationStatus.RESTORED
    assert history.restoration_date is not None
    assert history.restored_by_id == actor.admin_id

    # Restored admins disappear from the default soft-deleted queue.
    page = service.list_soft_deleted(actor)
    assert all(item.id != record.id for item in page.items)
    history_page = service.list_soft_deleted(actor, include_restored=True)
    item = next(i for i in history_page.items if i.id == record.id)
    assert item.restored_by_name == actor.user_name

    # The restored System Admin is an active administrator again (it still does
    # not gain Super Admin privileges, which are checked separately).
    AdminAuthorizationService.assert_administrator_is_active(stored)


def test_restore_fails_when_provider_identity_is_gone(seeded):
    actor = _super_actor(seeded)
    provider = FakeIdentityProvider()
    service = AdminManagementService(seeded, identity=provider)
    created = service.create_system_admin(actor, _create_payload())
    target = created.administrator
    uid = _user(seeded, "jane.doe@example.com").firebase_uid
    record = service.soft_delete_system_admin(
        actor, target.id, "Suspension before provider cleanup."
    )
    provider.deleted.add(uid)

    with pytest.raises(ProviderError):
        service.restore_system_admin(actor, record.id)

    stored = seeded.get(Administrator, target.id)
    assert stored.deleted_at is not None
    assert seeded.get(SoftDeletedAdministrator, record.id).restoration_status == (
        RestorationStatus.PENDING
    )


def test_audit_trail_filters_pagination_and_sanitization(seeded):
    actor = _super_actor(seeded)
    audit = AuditTrailService(seeded)
    for index in range(3):
        audit.record_success(
            actor=actor,
            action_type=AuditActionType.PAYMENT_MANAGEMENT,
            severity=AuditSeverity.LOW if index else AuditSeverity.CRITICAL,
            description=f"Payment {index}",
            target_entity="payment",
            target_id=str(uuid.uuid4()),
            metadata={
                "gateway": "xendit",
                "password": "must-not-be-persisted",
                "nested": {"refresh_token": "secret", "safe": "visible"},
            },
        )
    seeded.commit()

    first = audit.query(page=1, page_size=2, action_type=AuditActionType.PAYMENT_MANAGEMENT)
    second = audit.query(page=2, page_size=2, action_type=AuditActionType.PAYMENT_MANAGEMENT)
    assert len(first[0]) == 2 and first[1] >= 3
    assert len(second[0]) >= 1
    assert {row.id for row in first[0]}.isdisjoint({row.id for row in second[0]})

    critical = audit.query(
        action_type=AuditActionType.PAYMENT_MANAGEMENT,
        severity=AuditSeverity.CRITICAL,
    )
    assert critical[1] == 1

    by_user = audit.query(user=actor.user_name.split()[0])
    assert by_user[1] >= 3

    by_role = audit.query(actor_role="super_admin")
    assert by_role[1] >= 3

    now = datetime.now(timezone.utc)
    in_range = audit.query(
        start_date=now - timedelta(hours=1),
        end_date=now + timedelta(hours=1),
        action_type=AuditActionType.PAYMENT_MANAGEMENT,
    )
    assert in_range[1] == 3
    past_only = audit.query(
        end_date=now - timedelta(days=1),
        action_type=AuditActionType.PAYMENT_MANAGEMENT,
    )
    assert past_only[1] == 0

    sanitized = sanitize_audit_metadata(
        {"password": "x", "nested": {"token": "y", "safe": 1}}
    )
    assert sanitized == {"nested": {"safe": 1}}
    persisted = critical[0][0].event_metadata
    assert persisted["nested"] == {"safe": "visible"}
    assert "password" not in persisted


def test_audit_trail_is_append_only(seeded):
    actor = _super_actor(seeded)
    record = AuditTrailService(seeded).record_success(
        actor=actor,
        action_type=AuditActionType.OTHER,
        severity=AuditSeverity.INFO,
        description="Immutable record",
    )
    seeded.commit()

    record.description = "tampered"
    with pytest.raises(AuditTrailImmutableError):
        seeded.flush()
    seeded.rollback()

    fresh = seeded.get(AuditTrail, record.id)
    seeded.delete(fresh)
    with pytest.raises(AuditTrailImmutableError):
        seeded.flush()
    seeded.rollback()


def test_soft_deleted_page_includes_required_fields(seeded):
    actor = _super_actor(seeded)
    provider = FakeIdentityProvider()
    service = AdminManagementService(seeded, identity=provider)
    created = service.create_system_admin(actor, _create_payload())
    service.soft_delete_system_admin(
        actor, created.administrator.id, "Document retention window closed."
    )

    page = service.list_soft_deleted(actor)
    item = next(i for i in page.items if i.email == "jane.doe@example.com")
    assert item.first_name == "Jane"
    assert item.last_name == "Doe"
    assert item.username == "jane_doe"
    assert item.deletion_date is not None
    assert item.deleted_by_name == actor.user_name
    assert item.deletion_reason == "Document retention window closed."
    assert item.restoration_status == RestorationStatus.PENDING
    assert item.original_role == AdminRoleType.SYSTEM_ADMIN


def test_final_active_super_admin_cannot_be_suspended_or_soft_deleted(seeded):
    actor = _super_actor(seeded)
    provider = FakeIdentityProvider()
    service = AdminManagementService(seeded, identity=provider)

    # Suspending the final active Super Admin is blocked.
    with pytest.raises(ConflictError):
        service.update_system_admin(
            actor,
            actor.admin_id,
            SystemAdminUpdate(account_status=AdminStatus.SUSPENDED),
        )

    # Even if another active administrator acted, deleting the sole active Super Admin is blocked.
    super_admin = seeded.get(Administrator, actor.admin_id)
    assert super_admin is not None
    created = service.create_system_admin(actor, _create_payload())
    other_actor = actor_from_administrator(created.administrator_model) if hasattr(created, "administrator_model") else None
    _ = other_actor
    sys_admin = seeded.get(Administrator, created.administrator.id)
    assert sys_admin is not None
    # Elevate second actor in-memory only to exercise the sole-Super-Admin guard path.
    acting_second_super = actor_from_administrator(sys_admin)
    acting_second_super = type(acting_second_super)(
        admin_id=acting_second_super.admin_id,
        user_id=acting_second_super.user_id,
        user_name=acting_second_super.user_name,
        role=AdminRoleType.SUPER_ADMIN,
        email=acting_second_super.email,
        firebase_uid=acting_second_super.firebase_uid,
    )
    sys_admin.admin_role = AdminRoleType.SUPER_ADMIN
    # Suspend sys_admin first? No: set super_admin as the ONLY active super admin:
    sys_admin.admin_role = AdminRoleType.SYSTEM_ADMIN
    seeded.flush()
    # Now there is only 1 active Super Admin (actor.admin_id), and another caller cannot delete them.
    with pytest.raises(ConflictError, match="final active Super Admin"):
        service.soft_delete_system_admin(
            acting_second_super,
            actor.admin_id,
            "Attempting to delete sole active Super Admin.",
        )


def test_fastapi_super_admin_http_endpoints_and_rbac(seeded, monkeypatch):
    from app.api.super_admin import (
        create_system_admin,
        get_current_super_admin,
        list_administrators,
        list_audit_trail,
        list_soft_deleted_admins,
        restore_system_admin,
        soft_delete_system_admin,
    )
    from app.schemas.super_admin import AdminSoftDeleteRequest

    provider = FakeIdentityProvider()
    super_user = _user(seeded, "superadmin@handaan.local")
    sys_user = _user(seeded, "admin@handaan.local")
    provider.uid_by_email[super_user.email] = super_user.firebase_uid
    provider.email_by_uid[super_user.firebase_uid] = super_user.email
    provider.uid_by_email[sys_user.email] = sys_user.firebase_uid
    provider.email_by_uid[sys_user.firebase_uid] = sys_user.email

    monkeypatch.setattr("app.api.super_admin._initialize_firebase", lambda: None)
    monkeypatch.setattr(
        "app.api.super_admin.fb_auth.verify_id_token",
        lambda token: {"uid": token},
    )

    service = AdminManagementService(seeded, identity=provider)

    # Unauthenticated rejected (401)
    with pytest.raises(HTTPException) as unauth:
        get_current_super_admin(authorization=None, db=seeded)
    assert unauth.value.status_code == 401

    # System Admin rejected (403)
    with pytest.raises(HTTPException) as forbidden:
        get_current_super_admin(
            authorization=f"Bearer {sys_user.firebase_uid}",
            db=seeded,
        )
    assert forbidden.value.status_code == 403

    super_actor = get_current_super_admin(
        authorization=f"Bearer {super_user.firebase_uid}",
        db=seeded,
    )
    created = create_system_admin(
        payload=SystemAdminCreate(
            first_name="Alice",
            last_name="Santos",
            email="alice.santos@example.com",
            username="alice_santos",
            contact_number="+63 917 555 0101",
            account_status=AdminStatus.ACTIVE,
        ),
        actor=super_actor,
        service=service,
    )
    admin_id = created.administrator.id

    listed = list_administrators(
        actor=super_actor,
        service=service,
        page=1,
        page_size=20,
        search=None,
        include_deleted=False,
        role=None,
    )
    assert any(item.id == admin_id for item in listed.items)

    deleted = soft_delete_system_admin(
        admin_id=admin_id,
        payload=AdminSoftDeleteRequest(reason="Security rotation completed cleanly."),
        actor=super_actor,
        service=service,
    )
    assert any(
        item.id == deleted.id
        for item in list_soft_deleted_admins(
            actor=super_actor,
            service=service,
            page=1,
            page_size=20,
            search=None,
            include_restored=False,
        ).items
    )

    # Soft-deleted admin cannot access privileged endpoints even with a valid token.
    alice_uid = _user(seeded, "alice.santos@example.com").firebase_uid
    alice_admin = seeded.get(Administrator, admin_id)
    alice_admin.admin_role = AdminRoleType.SUPER_ADMIN
    seeded.flush()
    with pytest.raises(HTTPException) as deleted_forbidden:
        get_current_super_admin(authorization=f"Bearer {alice_uid}", db=seeded)
    assert deleted_forbidden.value.status_code == 403
    alice_admin.admin_role = AdminRoleType.SYSTEM_ADMIN
    seeded.flush()

    restored = restore_system_admin(
        record_id=deleted.id,
        actor=super_actor,
        service=service,
    )
    assert restored.account_status == AdminStatus.ACTIVE

    audit = list_audit_trail(
        actor=super_actor,
        service=service,
        page=1,
        page_size=20,
        user=None,
        start_date=None,
        end_date=None,
        audit_status=None,
        action_type=None,
        severity=None,
        actor_role=None,
        target_entity=None,
        target_id=None,
    )
    assert audit.total >= 1
