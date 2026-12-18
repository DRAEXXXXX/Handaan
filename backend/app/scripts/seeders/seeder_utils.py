import os
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, TypeVar

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.init_db import register_models
from app.models.base import AccountStatus, BaseEntity
from app.models.identity import User
from app.services.firebase_identity_service import FirebaseIdentityService

ModelT = TypeVar("ModelT", bound=BaseEntity)

SEED_NAMESPACE = uuid.UUID("a34d44d8-30a5-4c8f-9287-8b812b38c6e0")

# Development-only passwords for the 6 seeded accounts. Never permitted in production.
DEV_ACCOUNT_PASSWORDS: dict[str, str] = {
    "superadmin@handaan.local": "Handaan@Super2026!",
    "admin@handaan.local": "Handaan@Admin2026!",
    "customer@handaan.local": "Handaan@Customer2026!",
    "verified@handaan.local": "Handaan@Verified2026!",
    "applicant@handaan.local": "Handaan@Applicant2026!",
    "vendor@handaan.local": "Handaan@Vendor2026!",
}


def stable_seed_uuid(key: str) -> uuid.UUID:
    """Deterministic UUIDv5 for idempotent seeding."""
    return uuid.uuid5(SEED_NAMESPACE, key)


@dataclass
class SeederStats:
    name: str
    created: int = 0
    updated: int = 0
    skipped: int = 0
    failed: int = 0
    details: dict[str, int] = field(default_factory=dict)

    def merge(self, other: "SeederStats") -> None:
        self.created += other.created
        self.updated += other.updated
        self.skipped += other.skipped
        self.failed += other.failed
        for k, v in other.details.items():
            self.details[k] = v

    def print_summary(self) -> None:
        print(
            f"[{self.name}] created={self.created} updated={self.updated} "
            f"skipped={self.skipped} failed={self.failed}"
        )
        if self.details:
            summary_items = ", ".join(f"{k}={v}" for k, v in sorted(self.details.items()))
            print(f"[{self.name}] counts: {summary_items}")


def ensure_safe_seed_environment() -> None:
    """Prevent accidental execution of dev seeders in production."""
    register_models()
    settings = get_settings()

    if settings.app_env == "production":
        raise RuntimeError(
            "Seeders are strictly forbidden in production (APP_ENV=production)."
        )

    if not settings.is_development and not settings.seed_allow_non_dev:
        raise RuntimeError(
            f"Refusing to run seeders in APP_ENV={settings.app_env} "
            "without SEED_ALLOW_NON_DEV=true."
        )


def is_firebase_sync_enabled() -> bool:
    """Enable live Firebase Auth + Firestore syncing in dev CLI runs, but skip in pytest/test/prod."""
    settings = get_settings()
    if settings.app_env in {"production", "test"} or os.getenv("PYTEST_CURRENT_TEST"):
        return False
    return bool(settings.seed_sync_firebase)


def get_dev_seed_password(email: str) -> str:
    """Resolve the development password for a seeded account (forbidden in production)."""
    settings = get_settings()
    if settings.app_env == "production":
        raise RuntimeError("Development seed passwords cannot be resolved in production.")

    override = settings.seed_default_password or os.getenv("HANDAAN_DEV_SEED_PASSWORD")
    password = override or DEV_ACCOUNT_PASSWORDS.get(email.strip().lower())
    if not password or len(password) < 8:
        raise RuntimeError(
            f"No valid (>= 8 chars) development password configured for {email}."
        )
    return password


def resolve_dev_firebase_uid(
    *,
    email: str,
    display_name: str,
    seed_key: str,
    custom_claims: dict[str, str] | None = None,
) -> str:
    """Provision/update a real Firebase Auth dev user when Firebase sync is enabled,
    or return a deterministic offline placeholder Firebase UID for unit tests."""
    if is_firebase_sync_enabled():
        password = get_dev_seed_password(email)
        fb = FirebaseIdentityService()
        return fb.ensure_dev_user(
            email=email,
            password=password,
            display_name=display_name,
            custom_claims=custom_claims,
        )
    return f"dev_fb_{stable_seed_uuid(seed_key).hex[:24]}"


def make_user_sync_updater(
    *,
    firebase_uid: str,
    username: str,
    first_name: str,
    last_name: str,
    account_status: AccountStatus,
    email_verified: bool,
    phone_verified: bool,
) -> Callable[[User], bool]:
    """Build an idempotent updater that links real Firebase UIDs onto existing User rows."""

    def _update(existing: User) -> bool:
        changed = False
        expected = {
            "firebase_uid": firebase_uid,
            "username": username,
            "first_name": first_name,
            "last_name": last_name,
            "account_status": account_status,
            "email_verified": email_verified,
            "phone_verified": phone_verified,
        }
        for attr, val in expected.items():
            if getattr(existing, attr) != val:
                setattr(existing, attr, val)
                changed = True
        return changed

    return _update


def get_or_create_by_id(
    session: Session,
    model_cls: type[ModelT],
    entity_id: uuid.UUID,
    builder: Callable[[], ModelT],
    stats: SeederStats,
    *,
    updater: Callable[[ModelT], bool] | None = None,
) -> ModelT:
    """Idempotently fetch by primary key, update if needed, or insert."""
    existing = session.get(model_cls, entity_id)
    if existing is not None:
        if updater is not None and updater(existing):
            stats.updated += 1
        else:
            stats.skipped += 1
        return existing

    instance = builder()
    instance.id = entity_id
    if hasattr(instance, "is_seed_data"):
        setattr(instance, "is_seed_data", True)
    session.add(instance)
    session.flush()
    stats.created += 1
    return instance


def get_or_create_by_unique(
    session: Session,
    model_cls: type[ModelT],
    filter_expr: Any,
    entity_id: uuid.UUID,
    builder: Callable[[], ModelT],
    stats: SeederStats,
    *,
    updater: Callable[[ModelT], bool] | None = None,
) -> ModelT:
    """Idempotently locate by a unique column expression before inserting."""
    stmt = select(model_cls).where(filter_expr)
    existing = session.scalar(stmt)
    if existing is not None:
        if updater is not None and updater(existing):
            stats.updated += 1
        else:
            stats.skipped += 1
        return existing
    return get_or_create_by_id(
        session,
        model_cls,
        entity_id,
        builder,
        stats,
        updater=updater,
    )
