from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Sequence

from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models.administration import AccountRestriction, FirebaseSyncRecord
from app.models.base import (
    AccountStatus,
    AuditActionType,
    AuditSeverity,
    AuditStatus,
    FirebaseSyncStatus,
    FirebaseSyncType,
    RestrictionType,
)
from app.models.identity import Administrator, AuditTrail, User
from app.models.vendors import VendorApplication
from app.models.verification import AccountVerification
from app.repositories.firebase_sync_repository import FirebaseSyncRepository
from app.schemas.firebase_sync import (
    FirebaseSyncBatchRetryResultRead,
    FirebaseSyncRecordPageRead,
    FirebaseSyncRecordRead,
    FirebaseSyncRetryResultRead,
    FirebaseSyncSummaryRead,
    ReconciliationHistoryItemRead,
    ReconciliationHistoryPageRead,
    ReconciliationReportRead,
    SuperAdminFirebaseSyncMonitorRead,
    UserReconciliationItemRead,
)
from app.services.admin_authorization import AdminActor, AdminAuthorizationService
from app.services.audit_trail_service import AuditTrailService
from app.services.errors import AuthorizationError, NotFoundError
from app.services.firebase_identity_service import (
    IdentityProviderError,
    PermanentFirebaseSyncError,
)

SYNC_PERMISSION_BY_TYPE: dict[FirebaseSyncType, str] = {
    FirebaseSyncType.VERIFICATION_DECISION: "review_verifications",
    FirebaseSyncType.VENDOR_APPLICATION_DECISION: "review_vendor_applications",
    FirebaseSyncType.USER_DISABLED_STATE: "manage_customers",
}

_URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_SECRET_ASSIGN_RE = re.compile(
    r"(?i)(token|secret|password|passwd|api_key|apikey|key|credential|bearer)\s*[:=]\s*\S+"
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def sanitize_sync_error(exc: Exception | str) -> str:
    """Redact credentials, URLs, emails, and oversize details from sync error text."""
    text = str(exc or "Firebase synchronization failed.")
    text = _URL_RE.sub("[redacted-url]", text)
    text = _SECRET_ASSIGN_RE.sub(r"\1=[redacted]", text)
    text = _EMAIL_RE.sub("[redacted-email]", text)
    text = " ".join(text.split())
    if not text:
        text = "Firebase synchronization failed."
    return text[:500]


def _is_permanent_provider_exception(exc: Exception) -> bool:
    if isinstance(exc, PermanentFirebaseSyncError):
        return True
    lowered = str(exc).lower()
    return any(
        marker in lowered
        for marker in (
            "user-not-found",
            "no user record",
            "does not exist",
            "invalid uid",
            "missing firebase uid",
        )
    )


def compute_authoritative_user_disabled(session: Session, user: User) -> bool:
    """Derive whether a user's Firebase Auth account should be disabled from live SQL state."""
    if user.account_status in {AccountStatus.SUSPENDED, AccountStatus.DEACTIVATED}:
        return True
    now = _utc_now()
    active_restrictions = list(
        session.scalars(
            select(AccountRestriction).where(
                AccountRestriction.user_id == user.id,
                AccountRestriction.is_active.is_(True),
                AccountRestriction.restriction_type.in_(
                    [RestrictionType.SUSPENSION, RestrictionType.PERMANENT_BAN]
                ),
            )
        ).all()
    )
    for item in active_restrictions:
        starts_at = item.starts_at
        if starts_at.tzinfo is None:
            starts_at = starts_at.replace(tzinfo=timezone.utc)
        ends_at = item.ends_at
        if ends_at is not None and ends_at.tzinfo is None:
            ends_at = ends_at.replace(tzinfo=timezone.utc)
        if starts_at <= now and (ends_at is None or ends_at > now):
            return True
    return False


class FirebaseSyncService:
    """Durable synchronization ledger, transactional queueing, and atomic retry executor."""

    def __init__(self, session: Session, *, identity: Any) -> None:
        self._session = session
        self._identity = identity
        self._repo = FirebaseSyncRepository(session)
        self._auth = AdminAuthorizationService(session)
        self._audit = AuditTrailService(session)

    @staticmethod
    def permitted_sync_types(actor: AdminActor) -> tuple[FirebaseSyncType, ...]:
        perms = set(actor.permissions)
        return tuple(
            sync_type
            for sync_type, perm_code in SYNC_PERMISSION_BY_TYPE.items()
            if perm_code in perms
        )

    def _ensure_actor_can_access_type(
        self,
        actor: AdminActor,
        sync_type: FirebaseSyncType,
    ) -> None:
        required = SYNC_PERMISSION_BY_TYPE[sync_type]
        self._auth.authorize_system_admin(actor, required_permission=required)

    def enqueue_in_transaction(
        self,
        *,
        sync_type: FirebaseSyncType,
        target_entity: str,
        target_id: str,
        user_id: uuid.UUID,
        firebase_uid: str | None,
        idempotency_key: str,
        desired_state: str,
        requested_by_admin_id: uuid.UUID | None,
    ) -> FirebaseSyncRecord:
        """Persist or idempotently reuse a sync record inside the caller's open SQL transaction."""
        existing_key = self._repo.get_by_idempotency_key(idempotency_key)
        if existing_key is not None:
            if existing_key.status != FirebaseSyncStatus.SYNCED:
                existing_key.desired_state = desired_state
                existing_key.firebase_uid = firebase_uid
                existing_key.requested_by_admin_id = requested_by_admin_id
            return existing_key

        open_existing = self._repo.list_open_for_target(
            sync_type=sync_type,
            target_entity=target_entity,
            target_id=target_id,
        )
        if open_existing:
            latest = open_existing[-1]
            latest.idempotency_key = idempotency_key
            latest.desired_state = desired_state
            latest.firebase_uid = firebase_uid
            latest.status = FirebaseSyncStatus.PENDING
            latest.next_retry_at = None
            latest.requested_by_admin_id = requested_by_admin_id
            self._session.flush()
            return latest

        record = FirebaseSyncRecord(
            sync_type=sync_type,
            target_entity=target_entity,
            target_id=target_id,
            user_id=user_id,
            firebase_uid=firebase_uid,
            idempotency_key=idempotency_key,
            desired_state=desired_state,
            status=FirebaseSyncStatus.PENDING,
            attempt_count=0,
            max_attempts=5,
            requested_by_admin_id=requested_by_admin_id,
        )
        self._session.add(record)
        self._session.flush()
        return record

    def _reconstruct_and_dispatch(self, record: FirebaseSyncRecord) -> str:
        """Execute Firebase projection using authoritative live SQL state."""
        user = self._session.scalar(
            select(User)
            .options(selectinload(User.customer_profile))
            .where(User.id == record.user_id, User.deleted_at.is_(None))
        )
        if user is None:
            raise PermanentFirebaseSyncError("Authoritative SQL user record not found.")

        uid = (user.firebase_uid or record.firebase_uid or "").strip()
        if not uid:
            raise PermanentFirebaseSyncError(
                "Target user does not have a valid Firebase UID for synchronization."
            )

        if record.sync_type == FirebaseSyncType.VERIFICATION_DECISION:
            try:
                ver_uuid = uuid.UUID(record.target_id)
            except ValueError as exc:
                raise PermanentFirebaseSyncError("Invalid verification target identifier.") from exc
            ver = self._session.scalar(
                select(AccountVerification)
                .options(
                    selectinload(AccountVerification.reviewer).selectinload(
                        Administrator.user
                    )
                )
                .where(AccountVerification.id == ver_uuid)
            )
            if ver is None:
                raise PermanentFirebaseSyncError("Authoritative verification record not found.")
            reviewer_uid = (
                ver.reviewer.user.firebase_uid
                if ver.reviewer is not None and ver.reviewer.user is not None
                else None
            )
            live_state = ver.verification_status.value
            self._identity.sync_verification_decision(
                uid=uid,
                verification_status=live_state,
                rejection_reason=ver.rejection_reason or None,
                reviewer_uid=reviewer_uid,
            )
            return live_state

        if record.sync_type == FirebaseSyncType.VENDOR_APPLICATION_DECISION:
            try:
                app_uuid = uuid.UUID(record.target_id)
            except ValueError as exc:
                raise PermanentFirebaseSyncError(
                    "Invalid vendor application target identifier."
                ) from exc
            app_row = self._session.scalar(
                select(VendorApplication)
                .options(
                    selectinload(VendorApplication.reviewer).selectinload(
                        Administrator.user
                    )
                )
                .where(VendorApplication.id == app_uuid)
            )
            if app_row is None:
                raise PermanentFirebaseSyncError(
                    "Authoritative vendor application record not found."
                )
            reviewer_uid = (
                app_row.reviewer.user.firebase_uid
                if app_row.reviewer is not None
                and app_row.reviewer.user is not None
                else None
            )
            live_state = app_row.application_status.value
            self._identity.sync_vendor_application_decision(
                uid=uid,
                application_status=live_state,
                rejection_reason=app_row.rejection_reason or None,
                reviewer_uid=reviewer_uid,
            )
            return live_state

        if record.sync_type == FirebaseSyncType.USER_DISABLED_STATE:
            should_disable = compute_authoritative_user_disabled(self._session, user)
            self._identity.set_user_disabled(uid=uid, disabled=should_disable)
            return "disabled" if should_disable else "enabled"

        raise PermanentFirebaseSyncError(f"Unsupported sync type '{record.sync_type}'.")

    def execute_sync_record(
        self,
        sync_id: uuid.UUID,
        *,
        actor: AdminActor | None = None,
        is_retry: bool = False,
        force: bool = True,
    ) -> FirebaseSyncRetryResultRead:
        """Claim and execute a sync record atomically with append-only audit tracking."""
        record = self._repo.get_by_id(sync_id)
        if record is None:
            raise NotFoundError("Firebase synchronization record not found.")

        if record.status == FirebaseSyncStatus.SYNCED:
            return FirebaseSyncRetryResultRead(
                record=FirebaseSyncRecordRead.model_validate(record),
                executed=False,
                outcome="already_synced",
            )
        if record.status == FirebaseSyncStatus.PERMANENT_FAILURE:
            return FirebaseSyncRetryResultRead(
                record=FirebaseSyncRecordRead.model_validate(record),
                executed=False,
                outcome="permanent_failure",
            )

        now = _utc_now()
        if not force and record.next_retry_at is not None:
            retry_at = record.next_retry_at
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=timezone.utc)
            if retry_at > now:
                return FirebaseSyncRetryResultRead(
                    record=FirebaseSyncRecordRead.model_validate(record),
                    executed=False,
                    outcome="cooldown_active",
                )

        claim_token = uuid.uuid4().hex
        claimed = self._repo.try_claim_for_processing(
            sync_id,
            claim_token=claim_token,
            now=now,
        )
        if not claimed:
            self._session.expire_all()
            current = self._repo.get_by_id(sync_id)
            if current is None:
                raise NotFoundError("Firebase synchronization record not found.")
            outcome = (
                "already_synced"
                if current.status == FirebaseSyncStatus.SYNCED
                else (
                    "permanent_failure"
                    if current.status == FirebaseSyncStatus.PERMANENT_FAILURE
                    else "already_in_progress"
                )
            )
            return FirebaseSyncRetryResultRead(
                record=FirebaseSyncRecordRead.model_validate(current),
                executed=False,
                outcome=outcome,
            )

        self._session.expire_all()
        record = self._repo.get_by_id(sync_id)
        assert record is not None

        try:
            live_desired = self._reconstruct_and_dispatch(record)
        except Exception as exc:
            self._session.rollback()
            self._session.expire_all()
            failed_rec = self._repo.get_by_id(sync_id)
            assert failed_rec is not None
            sanitized_err = sanitize_sync_error(exc)
            failed_rec.attempt_count = int(failed_rec.attempt_count) + 1
            failed_rec.last_attempt_at = now
            failed_rec.last_error = sanitized_err
            failed_rec.claimed_by = None
            failed_rec.claimed_at = None

            is_perm = _is_permanent_provider_exception(exc) or (
                failed_rec.attempt_count >= failed_rec.max_attempts
            )
            if is_perm:
                failed_rec.status = FirebaseSyncStatus.PERMANENT_FAILURE
                failed_rec.next_retry_at = None
                outcome = "permanent_failure"
            else:
                failed_rec.status = FirebaseSyncStatus.FAILED
                backoff_secs = min(
                    3600,
                    30 * (2 ** max(failed_rec.attempt_count - 1, 0)),
                )
                failed_rec.next_retry_at = now + timedelta(seconds=backoff_secs)
                outcome = "failed"

            self._audit.record_failure(
                actor=actor,
                action_type=AuditActionType.ADMINISTRATIVE_ACTION,
                severity=AuditSeverity.HIGH,
                failure_reason=sanitized_err,
                description=(
                    "Firebase synchronization retry failed."
                    if is_retry
                    else "Initial Firebase synchronization failed and was queued for retry."
                ),
                target_entity="firebase_sync_record",
                target_id=str(failed_rec.id),
                metadata={
                    "syncType": failed_rec.sync_type.value,
                    "targetEntity": failed_rec.target_entity,
                    "targetRecordId": failed_rec.target_id,
                    "userId": str(failed_rec.user_id),
                    "syncStatus": failed_rec.status.value,
                    "attemptCount": failed_rec.attempt_count,
                },
            )
            self._session.commit()
            self._session.refresh(failed_rec)
            return FirebaseSyncRetryResultRead(
                record=FirebaseSyncRecordRead.model_validate(failed_rec),
                executed=True,
                outcome=outcome,
            )

        record.status = FirebaseSyncStatus.SYNCED
        record.desired_state = live_desired
        record.attempt_count = int(record.attempt_count) + 1
        record.last_attempt_at = now
        record.next_retry_at = None
        record.last_error = None
        record.synced_at = now
        record.claimed_by = None
        record.claimed_at = None

        user = self._session.get(User, record.user_id)
        if user is not None and user.firebase_uid:
            record.firebase_uid = user.firebase_uid

        if is_retry:
            self._audit.record_success(
                actor=actor,
                action_type=AuditActionType.ADMINISTRATIVE_ACTION,
                severity=AuditSeverity.MEDIUM,
                description="Firebase synchronization retry recovered successfully.",
                target_entity="firebase_sync_record",
                target_id=str(record.id),
                metadata={
                    "syncType": record.sync_type.value,
                    "targetEntity": record.target_entity,
                    "targetRecordId": record.target_id,
                    "userId": str(record.user_id),
                    "desiredState": live_desired,
                    "attemptCount": record.attempt_count,
                },
            )

        self._session.commit()
        self._session.refresh(record)
        return FirebaseSyncRetryResultRead(
            record=FirebaseSyncRecordRead.model_validate(record),
            executed=True,
            outcome="synced",
        )

    # ------------------------------------------------------------------
    # Admin API Operations
    # ------------------------------------------------------------------

    def list_sync_records_for_admin(
        self,
        actor: AdminActor,
        *,
        page: int = 1,
        page_size: int = 20,
        status: FirebaseSyncStatus | None = None,
        sync_type: FirebaseSyncType | None = None,
        target_entity: str | None = None,
        target_id: str | None = None,
    ) -> FirebaseSyncRecordPageRead:
        self._auth.authorize_system_admin(actor)
        permitted = self.permitted_sync_types(actor)
        if not permitted:
            raise AuthorizationError(
                "Missing administrative permissions required to view Firebase synchronization records."
            )
        if sync_type is not None and sync_type not in permitted:
            raise AuthorizationError(
                f"Missing required permission '{SYNC_PERMISSION_BY_TYPE[sync_type]}'."
            )
        page = max(page, 1)
        page_size = min(max(page_size, 1), 100)
        rows, total = self._repo.list_records(
            page=page,
            page_size=page_size,
            status=status,
            sync_type=sync_type,
            allowed_sync_types=permitted,
            target_entity=target_entity,
            target_id=target_id,
        )
        return FirebaseSyncRecordPageRead(
            items=[FirebaseSyncRecordRead.model_validate(r) for r in rows],
            page=page,
            page_size=page_size,
            total=total,
            has_more=(page * page_size) < total,
        )

    def get_sync_record_for_admin(
        self,
        actor: AdminActor,
        sync_id: uuid.UUID,
    ) -> FirebaseSyncRecordRead:
        self._auth.authorize_system_admin(actor)
        record = self._repo.get_by_id(sync_id)
        if record is None:
            raise NotFoundError("Firebase synchronization record not found.")
        self._ensure_actor_can_access_type(actor, record.sync_type)
        return FirebaseSyncRecordRead.model_validate(record)

    def retry_sync_record_for_admin(
        self,
        actor: AdminActor,
        sync_id: uuid.UUID,
        *,
        force: bool = True,
    ) -> FirebaseSyncRetryResultRead:
        self._auth.authorize_system_admin(actor)
        record = self._repo.get_by_id(sync_id)
        if record is None:
            raise NotFoundError("Firebase synchronization record not found.")
        self._ensure_actor_can_access_type(actor, record.sync_type)
        return self.execute_sync_record(
            sync_id,
            actor=actor,
            is_retry=True,
            force=force,
        )

    def retry_due_records_for_admin(
        self,
        actor: AdminActor,
        *,
        limit: int = 25,
        force: bool = False,
    ) -> FirebaseSyncBatchRetryResultRead:
        self._auth.authorize_system_admin(actor)
        permitted = self.permitted_sync_types(actor)
        if not permitted:
            raise AuthorizationError(
                "Missing administrative permissions required to retry Firebase synchronization records."
            )
        candidates = self._repo.list_due_retry_candidates(
            limit=limit,
            respect_backoff=not force,
            allowed_sync_types=permitted,
        )
        results: list[FirebaseSyncRetryResultRead] = []
        synced = 0
        failed = 0
        permanent_failures = 0
        skipped = 0

        for candidate in candidates:
            res = self.execute_sync_record(
                candidate.id,
                actor=actor,
                is_retry=True,
                force=force,
            )
            results.append(res)
            if not res.executed:
                skipped += 1
            elif res.outcome == "synced":
                synced += 1
            elif res.outcome == "permanent_failure":
                permanent_failures += 1
            else:
                failed += 1

        return FirebaseSyncBatchRetryResultRead(
            attempted=len(candidates),
            synced=synced,
            failed=failed,
            permanent_failures=permanent_failures,
            skipped=skipped,
            results=results,
        )

    def list_sanitized_monitor_for_super_admin(
        self,
        actor: AdminActor,
        *,
        page: int = 1,
        page_size: int = 20,
        status: FirebaseSyncStatus | None = None,
        sync_type: FirebaseSyncType | None = None,
    ) -> SuperAdminFirebaseSyncMonitorRead:
        """Read-only sanitized synchronization monitoring view for Super Admins."""
        self._auth.authorize_actor(actor)
        counts = self._repo.count_by_status()
        page = max(page, 1)
        page_size = min(max(page_size, 1), 100)
        rows, total = self._repo.list_records(
            page=page,
            page_size=page_size,
            status=status,
            sync_type=sync_type,
        )
        return SuperAdminFirebaseSyncMonitorRead(
            summary=FirebaseSyncSummaryRead(
                pending_count=counts.get(FirebaseSyncStatus.PENDING, 0),
                in_progress_count=counts.get(FirebaseSyncStatus.IN_PROGRESS, 0),
                synced_count=counts.get(FirebaseSyncStatus.SYNCED, 0),
                failed_count=counts.get(FirebaseSyncStatus.FAILED, 0),
                permanent_failure_count=counts.get(
                    FirebaseSyncStatus.PERMANENT_FAILURE, 0
                ),
            ),
            items=[FirebaseSyncRecordRead.model_validate(r) for r in rows],
            page=page,
            page_size=page_size,
            total=total,
            has_more=(page * page_size) < total,
        )


class FirebaseReconciliationService:
    """Reconciles external Firebase Auth and Firestore state against authoritative SQL."""

    def __init__(self, session: Session, *, identity: Any) -> None:
        self._session = session
        self._identity = identity
        self._sync = FirebaseSyncService(session, identity=identity)
        self._auth = AdminAuthorizationService(session)
        self._audit = AuditTrailService(session)

    def _authorize_reconciliation(self, actor: AdminActor) -> None:
        self._auth.authorize_system_admin(actor)
        if not FirebaseSyncService.permitted_sync_types(actor):
            raise AuthorizationError(
                "Missing administrative permissions required for Firebase reconciliation."
            )

    def _reconcile_single_user(
        self,
        actor: AdminActor,
        user: User,
    ) -> UserReconciliationItemRead:
        if not user.firebase_uid or not user.firebase_uid.strip():
            self._audit.record_failure(
                actor=actor,
                action_type=AuditActionType.ADMINISTRATIVE_ACTION,
                severity=AuditSeverity.LOW,
                failure_reason="User has no Firebase UID in authoritative SQL record.",
                description="Skipped Firebase reconciliation due to missing Firebase UID.",
                target_entity="reconciliation",
                target_id=str(user.id),
                metadata={"userId": str(user.id), "outcome": "skipped_no_firebase_uid"},
            )
            self._session.commit()
            return UserReconciliationItemRead(
                user_id=user.id,
                firebase_uid=None,
                outcome="skipped",
                discrepancies=["missing_firebase_uid"],
                sync_record_ids=[],
                sanitized_error="User does not have a Firebase UID.",
            )

        uid = user.firebase_uid.strip()
        auth_reader = getattr(self._identity, "get_user_auth_state", None)
        fs_reader = getattr(self._identity, "get_user_firestore_projections", None)
        if auth_reader is None or fs_reader is None:
            err_msg = "Firebase state inspection adapter is not configured."
            self._audit.record_failure(
                actor=actor,
                action_type=AuditActionType.ADMINISTRATIVE_ACTION,
                severity=AuditSeverity.HIGH,
                failure_reason=err_msg,
                description="Firebase reconciliation failed: inspection unsupported.",
                target_entity="reconciliation",
                target_id=str(user.id),
                metadata={"userId": str(user.id), "outcome": "provider_error"},
            )
            self._session.commit()
            return UserReconciliationItemRead(
                user_id=user.id,
                firebase_uid=uid,
                outcome="failed",
                discrepancies=["provider_inspection_unavailable"],
                sync_record_ids=[],
                sanitized_error=err_msg,
            )

        try:
            auth_state = auth_reader(uid=uid)
            fs_state = fs_reader(uid=uid)
        except Exception as exc:
            err_msg = sanitize_sync_error(exc)
            self._audit.record_failure(
                actor=actor,
                action_type=AuditActionType.ADMINISTRATIVE_ACTION,
                severity=AuditSeverity.HIGH,
                failure_reason=err_msg,
                description="Firebase reconciliation aborted due to provider error.",
                target_entity="reconciliation",
                target_id=str(user.id),
                metadata={"userId": str(user.id), "outcome": "provider_error"},
            )
            self._session.commit()
            return UserReconciliationItemRead(
                user_id=user.id,
                firebase_uid=uid,
                outcome="failed",
                discrepancies=["provider_error"],
                sync_record_ids=[],
                sanitized_error=err_msg,
            )

        discrepancies: list[str] = []
        missing_records: list[str] = []
        sync_ids: list[uuid.UUID] = []
        had_failure = False

        expected_disabled = compute_authoritative_user_disabled(self._session, user)
        fs_user = (fs_state or {}).get("user") or {}
        fs_ver = (fs_state or {}).get("accountVerification") or {}
        fs_app = (fs_state or {}).get("vendorApplication") or {}

        latest_ver = self._session.scalar(
            select(AccountVerification)
            .where(AccountVerification.user_id == user.id)
            .order_by(desc(AccountVerification.submitted_at), desc(AccountVerification.created_at))
        )
        latest_app = self._session.scalar(
            select(VendorApplication)
            .where(VendorApplication.user_id == user.id)
            .order_by(desc(VendorApplication.submitted_at), desc(VendorApplication.created_at))
        )

        # 1. Inspect Firebase Auth disabled state against authoritative SQL restrictions/status.
        if auth_state is None:
            missing_records.append("missing_firebase_auth_user")
            discrepancies.append("missing_firebase_auth_user")
        elif bool(auth_state.get("disabled")) != expected_disabled:
            discrepancies.append("auth_disabled_mismatch")
            if "manage_customers" in set(actor.permissions):
                sync_rec = self._sync.enqueue_in_transaction(
                    sync_type=FirebaseSyncType.USER_DISABLED_STATE,
                    target_entity="user",
                    target_id=str(user.id),
                    user_id=user.id,
                    firebase_uid=uid,
                    idempotency_key=(
                        f"reconcile:user_disabled_state:{user.id}:"
                        f"{'disabled' if expected_disabled else 'enabled'}"
                    ),
                    desired_state="disabled" if expected_disabled else "enabled",
                    requested_by_admin_id=actor.admin_id,
                )
                self._session.commit()
                res = self._sync.execute_sync_record(
                    sync_rec.id,
                    actor=actor,
                    is_retry=True,
                    force=True,
                )
                sync_ids.append(sync_rec.id)
                if res.outcome != "synced":
                    had_failure = True

        # 2. Inspect Firestore KYC Verification projection against SQL AccountVerification.
        if latest_ver is not None:
            expected_ver_status = latest_ver.verification_status.value
            if not fs_user.get("exists") or not fs_ver.get("exists"):
                missing_records.append("missing_firestore_verification_doc")
                discrepancies.append("missing_firestore_verification_doc")
            elif (
                fs_ver.get("verificationStatus") != expected_ver_status
                or fs_user.get("verificationStatus") != expected_ver_status
                or (
                    expected_ver_status == "approved"
                    and fs_user.get("accountStatus") != "active"
                )
            ):
                discrepancies.append("verification_status_mismatch")
                if "review_verifications" in set(actor.permissions):
                    sync_rec = self._sync.enqueue_in_transaction(
                        sync_type=FirebaseSyncType.VERIFICATION_DECISION,
                        target_entity="account_verification",
                        target_id=str(latest_ver.id),
                        user_id=user.id,
                        firebase_uid=uid,
                        idempotency_key=(
                            f"verification_decision:{latest_ver.id}:{expected_ver_status}"
                        ),
                        desired_state=expected_ver_status,
                        requested_by_admin_id=actor.admin_id,
                    )
                    self._session.commit()
                    res = self._sync.execute_sync_record(
                        sync_rec.id,
                        actor=actor,
                        is_retry=True,
                        force=True,
                    )
                    sync_ids.append(sync_rec.id)
                    if res.outcome != "synced":
                        had_failure = True

        # 3. Inspect Firestore Vendor Application projection against SQL VendorApplication.
        if latest_app is not None:
            expected_app_status = latest_app.application_status.value
            if not fs_user.get("exists") or not fs_app.get("exists"):
                missing_records.append("missing_firestore_vendor_doc")
                discrepancies.append("missing_firestore_vendor_doc")
            elif (
                fs_app.get("applicationStatus") != expected_app_status
                or fs_user.get("vendorApplicationStatus") != expected_app_status
                or (expected_app_status == "approved" and fs_user.get("role") != "vendor")
            ):
                discrepancies.append("vendor_application_status_mismatch")
                if "review_vendor_applications" in set(actor.permissions):
                    sync_rec = self._sync.enqueue_in_transaction(
                        sync_type=FirebaseSyncType.VENDOR_APPLICATION_DECISION,
                        target_entity="vendor_application",
                        target_id=str(latest_app.id),
                        user_id=user.id,
                        firebase_uid=uid,
                        idempotency_key=(
                            f"vendor_application_decision:{latest_app.id}:{expected_app_status}"
                        ),
                        desired_state=expected_app_status,
                        requested_by_admin_id=actor.admin_id,
                    )
                    self._session.commit()
                    res = self._sync.execute_sync_record(
                        sync_rec.id,
                        actor=actor,
                        is_retry=True,
                        force=True,
                    )
                    sync_ids.append(sync_rec.id)
                    if res.outcome != "synced":
                        had_failure = True

        if not discrepancies:
            outcome = "in_sync"
            self._audit.record_success(
                actor=actor,
                action_type=AuditActionType.ADMINISTRATIVE_ACTION,
                severity=AuditSeverity.INFO,
                description="Firebase state verified in sync with authoritative SQL.",
                target_entity="reconciliation",
                target_id=str(user.id),
                metadata={
                    "userId": str(user.id),
                    "outcome": outcome,
                    "discrepancyCount": 0,
                },
            )
            self._session.commit()
        elif had_failure or missing_records:
            outcome = "failed"
            sanitized_msg = (
                "Missing Firebase document(s): " + ", ".join(missing_records)
                if missing_records
                else "Corrective Firebase synchronization failed."
            )
            self._audit.record_failure(
                actor=actor,
                action_type=AuditActionType.ADMINISTRATIVE_ACTION,
                severity=AuditSeverity.HIGH,
                failure_reason=sanitized_msg,
                description="Firebase reconciliation detected unresolved discrepancy.",
                target_entity="reconciliation",
                target_id=str(user.id),
                metadata={
                    "userId": str(user.id),
                    "outcome": outcome,
                    "discrepancies": discrepancies,
                    "syncRecordIds": [str(sid) for sid in sync_ids],
                },
            )
            self._session.commit()
            return UserReconciliationItemRead(
                user_id=user.id,
                firebase_uid=uid,
                outcome=outcome,
                discrepancies=discrepancies,
                sync_record_ids=sync_ids,
                sanitized_error=sanitized_msg,
            )
        else:
            outcome = "reconciled"
            self._audit.record_success(
                actor=actor,
                action_type=AuditActionType.ADMINISTRATIVE_ACTION,
                severity=AuditSeverity.MEDIUM,
                description="Firebase state reconciled with authoritative SQL.",
                target_entity="reconciliation",
                target_id=str(user.id),
                metadata={
                    "userId": str(user.id),
                    "outcome": outcome,
                    "discrepancies": discrepancies,
                    "syncRecordIds": [str(sid) for sid in sync_ids],
                },
            )
            self._session.commit()

        return UserReconciliationItemRead(
            user_id=user.id,
            firebase_uid=uid,
            outcome=outcome,
            discrepancies=discrepancies,
            sync_record_ids=sync_ids,
        )

    def reconcile_user(
        self,
        actor: AdminActor,
        user_id: uuid.UUID,
    ) -> ReconciliationReportRead:
        self._authorize_reconciliation(actor)
        user = self._session.scalar(
            select(User)
            .options(selectinload(User.administrator))
            .where(User.id == user_id, User.deleted_at.is_(None))
        )
        if user is None or user.administrator is not None:
            raise NotFoundError("Customer or vendor account not found.")

        item = self._reconcile_single_user(actor, user)
        return ReconciliationReportRead(
            total_inspected=1,
            in_sync=1 if item.outcome == "in_sync" else 0,
            reconciled=1 if item.outcome == "reconciled" else 0,
            failed=1 if item.outcome == "failed" else 0,
            skipped=1 if item.outcome == "skipped" else 0,
            items=[item],
        )

    def reconcile_batch(
        self,
        actor: AdminActor,
        *,
        limit: int = 50,
    ) -> ReconciliationReportRead:
        self._authorize_reconciliation(actor)
        admin_user_ids = select(Administrator.user_id)
        users = list(
            self._session.scalars(
                select(User)
                .where(
                    User.deleted_at.is_(None),
                    ~User.id.in_(admin_user_ids),
                )
                .order_by(desc(User.updated_at))
                .limit(max(1, min(limit, 200)))
            ).all()
        )
        items: list[UserReconciliationItemRead] = []
        counts = {"in_sync": 0, "reconciled": 0, "failed": 0, "skipped": 0}
        for user in users:
            item = self._reconcile_single_user(actor, user)
            items.append(item)
            counts[item.outcome] = counts.get(item.outcome, 0) + 1

        return ReconciliationReportRead(
            total_inspected=len(items),
            in_sync=counts["in_sync"],
            reconciled=counts["reconciled"],
            failed=counts["failed"],
            skipped=counts["skipped"],
            items=items,
        )

    def list_reconciliation_results(
        self,
        actor: AdminActor,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> ReconciliationHistoryPageRead:
        self._authorize_reconciliation(actor)
        rows, total = self._audit.query(
            target_entity="reconciliation",
            page=max(page, 1),
            page_size=min(max(page_size, 1), 100),
        )
        return ReconciliationHistoryPageRead(
            items=[
                ReconciliationHistoryItemRead(
                    audit_id=r.id,
                    date_time=r.date_time,
                    status=r.status.value,
                    target_entity=r.target_entity,
                    target_id=r.target_id,
                    description=r.description,
                    failure_reason=r.failure_reason,
                    metadata=r.event_metadata,
                )
                for r in rows
            ],
            page=max(page, 1),
            page_size=min(max(page_size, 1), 100),
            total=total,
            has_more=(max(page, 1) * min(max(page_size, 1), 100)) < total,
        )
