import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.base import (
    AccountStatus,
    AdminRoleType,
    AdminStatus,
    AuditActionType,
    AuditSeverity,
    RestorationStatus,
)
from app.models.base.mixins import utc_now
from app.models.identity import (
    Administrator,
    AuditTrail,
    Role,
    SoftDeletedAdministrator,
    User,
)
from app.repositories.admin_repository import AdminRepository
from app.repositories.user_repository import UserRepository
from app.schemas.super_admin import (
    AdminProvisionResult,
    AdminRecoveryResult,
    AuditTrailPage,
    AuditTrailRead,
    SoftDeletedAdminPage,
    SoftDeletedAdminRead,
    SystemAdminCreate,
    SystemAdminPage,
    SystemAdminRead,
    SystemAdminUpdate,
)
from app.services.admin_authorization import AdminActor, AdminAuthorizationService
from app.services.audit_trail_service import AuditTrailService
from app.services.errors import (
    AdminModuleError,
    ConflictError,
    NotFoundError,
    ProviderError,
    ValidationError,
)
from app.services.firebase_identity_service import (
    FirebaseIdentityService,
    IdentityProviderError,
)

SYSTEM_ADMIN_DEFAULT_PERMISSIONS = (
    "review_verifications",
    "review_vendor_applications",
)


class AdminManagementService:
    """Business logic for Super Admin management of System Administrator accounts."""

    def __init__(
        self,
        session: Session,
        identity: FirebaseIdentityService | Any | None = None,
    ) -> None:
        self._session = session
        self._admins = AdminRepository(session)
        self._users = UserRepository(session)
        self._auth = AdminAuthorizationService(session)
        self._audit = AuditTrailService(session)
        self._identity = identity or FirebaseIdentityService()

    # ------------------------------------------------------------------
    # Serialization helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _to_read(admin: Administrator) -> SystemAdminRead:
        user = admin.user
        return SystemAdminRead(
            id=admin.id,
            user_id=admin.user_id,
            first_name=user.first_name,
            last_name=user.last_name,
            email=user.email,
            username=user.username,
            contact_number=admin.contact_number,
            role=admin.admin_role,
            account_status=admin.status,
            created_at=admin.created_at,
            updated_at=admin.updated_at,
            created_by=admin.created_by_id,
            last_modified_by=admin.last_modified_by_id,
            deleted_at=admin.deleted_at,
            deleted_by=admin.deleted_by_id,
            deletion_reason=admin.deletion_reason,
        )

    @staticmethod
    def _actor_name(admin: Administrator | None) -> str | None:
        if admin is None or admin.user is None:
            return None
        return admin.user.full_name

    @classmethod
    def _soft_to_read(cls, record: SoftDeletedAdministrator) -> SoftDeletedAdminRead:
        return SoftDeletedAdminRead(
            id=record.id,
            original_admin_id=record.original_admin_id,
            user_id=record.user_id,
            first_name=record.first_name,
            last_name=record.last_name,
            email=record.email,
            username=record.username,
            contact_number=record.contact_number,
            original_role=record.original_role,
            deletion_date=record.deletion_date,
            deleted_by=record.deleted_by_id,
            deleted_by_name=cls._actor_name(record.deleted_by),
            deletion_reason=record.deletion_reason,
            previous_account_status=record.previous_account_status,
            restoration_date=record.restoration_date,
            restored_by=record.restored_by_id,
            restored_by_name=cls._actor_name(record.restored_by),
            restoration_status=record.restoration_status,
        )

    @staticmethod
    def _audit_to_read(record: AuditTrail) -> AuditTrailRead:
        return AuditTrailRead(
            id=record.id,
            user_id=record.user_id,
            user_name=record.user_name,
            actor_role=record.actor_role,
            date_time=record.date_time,
            status=record.status,
            action_type=record.action_type,
            severity=record.severity,
            target_entity=record.target_entity,
            target_id=record.target_id,
            description=record.description,
            failure_reason=record.failure_reason,
            metadata=record.event_metadata,
            correlation_id=record.correlation_id,
        )

    # ------------------------------------------------------------------
    # Audit helpers
    # ------------------------------------------------------------------
    def _begin_audit(
        self,
        *,
        actor: AdminActor,
        action_type: AuditActionType,
        severity: AuditSeverity,
        description: str,
        target_entity: str | None,
        target_id: str | None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        correlation_id = self._audit.new_correlation_id()
        self._audit.record_attempt(
            actor=actor,
            action_type=action_type,
            severity=severity,
            description=description,
            target_entity=target_entity,
            target_id=target_id,
            metadata=metadata,
            correlation_id=correlation_id,
        )
        # Persist the attempt before the operation starts so failures remain visible.
        self._session.commit()
        return correlation_id

    def _succeed_audit(
        self,
        *,
        actor: AdminActor,
        action_type: AuditActionType,
        severity: AuditSeverity,
        description: str,
        target_entity: str | None,
        target_id: str | None,
        correlation_id: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self._audit.record_success(
            actor=actor,
            action_type=action_type,
            severity=severity,
            description=description,
            target_entity=target_entity,
            target_id=target_id,
            metadata=metadata,
            correlation_id=correlation_id,
        )
        self._session.commit()

    def _fail_audit(
        self,
        *,
        actor: AdminActor,
        action_type: AuditActionType,
        severity: AuditSeverity,
        description: str,
        target_entity: str | None,
        target_id: str | None,
        correlation_id: str,
        reason: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self._session.rollback()
        try:
            self._audit.record_failure(
                actor=actor,
                action_type=action_type,
                severity=severity,
                description=description,
                target_entity=target_entity,
                target_id=target_id,
                metadata=metadata,
                correlation_id=correlation_id,
                failure_reason=reason[:2000],
            )
            self._session.commit()
        except Exception:
            self._session.rollback()

    @staticmethod
    def _translate_provider_error(exc: Exception, message: str) -> ProviderError:
        return ProviderError(f"{message} ({exc})")

    def _sync_admin_profile(
        self,
        *,
        uid: str,
        first_name: str,
        last_name: str,
        email: str,
        status: str,
        role: str = "system_admin",
    ) -> None:
        sync = getattr(self._identity, "sync_administrator_profile", None)
        if sync is None:
            return
        sync(
            uid=uid,
            first_name=first_name,
            surname=last_name,
            email=email,
            role=role,
            status=status,
            permissions=list(SYSTEM_ADMIN_DEFAULT_PERMISSIONS)
            if role != "super_admin"
            else ["*"],
        )

    def _sync_user_profile(
        self,
        *,
        uid: str,
        first_name: str,
        last_name: str,
        email: str,
        username: str,
        account_status: str,
    ) -> None:
        sync = getattr(self._identity, "sync_user_profile", None)
        if sync is None:
            return
        sync(
            uid=uid,
            first_name=first_name,
            surname=last_name,
            email=email,
            username=username,
            role="customer",
            account_status=account_status,
            verification_status="approved",
            vendor_application_status="not_applied",
        )

    def _get_target_or_raise(self, admin_id: uuid.UUID) -> Administrator:
        admin = self._admins.get_with_user(admin_id)
        if admin is None:
            raise NotFoundError("Administrator account not found.")
        return admin

    def _get_system_admin_role(self) -> Role:
        role = self._session.scalar(select(Role).where(Role.name == "system_admin"))
        if role is None:
            raise ConflictError(
                "The System Administrator role is not provisioned. Run the database seeders."
            )
        return role

    @staticmethod
    def _map_status(status: AdminStatus) -> AccountStatus:
        return (
            AccountStatus.ACTIVE
            if status == AdminStatus.ACTIVE
            else AccountStatus.SUSPENDED
        )

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------
    def list_administrators(
        self,
        actor: AdminActor,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        include_deleted: bool = False,
        role: AdminRoleType | None = None,
    ) -> SystemAdminPage:
        self._auth.authorize_actor(actor)
        page = max(page, 1)
        page_size = min(max(page_size, 1), 100)
        admins, total = self._admins.list_administrators(
            page=page,
            page_size=page_size,
            search=search,
            include_deleted=include_deleted,
            role=role,
        )
        return SystemAdminPage(
            items=[self._to_read(admin) for admin in admins],
            page=page,
            page_size=page_size,
            total=total,
            has_more=page * page_size < total,
        )

    def get_administrator(
        self,
        actor: AdminActor,
        admin_id: uuid.UUID,
    ) -> SystemAdminRead:
        self._auth.authorize_actor(actor)
        return self._to_read(self._get_target_or_raise(admin_id))

    def list_soft_deleted(
        self,
        actor: AdminActor,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        include_restored: bool = False,
    ) -> SoftDeletedAdminPage:
        self._auth.authorize_actor(actor)
        page = max(page, 1)
        page_size = min(max(page_size, 1), 100)
        records, total = self._admins.list_soft_deleted(
            page=page,
            page_size=page_size,
            search=search,
            status=None if include_restored else RestorationStatus.PENDING,
        )
        return SoftDeletedAdminPage(
            items=[self._soft_to_read(record) for record in records],
            page=page,
            page_size=page_size,
            total=total,
            has_more=page * page_size < total,
        )

    def get_soft_deleted(
        self,
        actor: AdminActor,
        record_id: uuid.UUID,
    ) -> SoftDeletedAdminRead:
        self._auth.authorize_actor(actor)
        record = self._admins.get_soft_deleted(record_id)
        if record is None:
            raise NotFoundError("Soft-deleted administrator record not found.")
        return self._soft_to_read(record)

    # ------------------------------------------------------------------
    # Create
    # ------------------------------------------------------------------
    def create_system_admin(
        self,
        actor: AdminActor,
        payload: SystemAdminCreate,
    ) -> AdminProvisionResult:
        self._auth.authorize_actor(actor)
        email = str(payload.email).strip().lower()
        username = payload.username.strip()
        correlation_id = self._begin_audit(
            actor=actor,
            action_type=AuditActionType.ACCOUNT_MANAGEMENT,
            severity=AuditSeverity.HIGH,
            description="System Administrator registration attempt.",
            target_entity="administrator",
            target_id=email,
            metadata={
                "email": email,
                "username": username,
                "role": AdminRoleType.SYSTEM_ADMIN.value,
                "accountStatus": payload.account_status.value,
            },
        )

        uid: str | None = None
        try:
            if self._users.get_by_email(email) is not None:
                raise ConflictError("An account with this email address already exists.")
            if self._users.get_by_username(username) is not None:
                raise ConflictError("That username is already in use.")

            role = self._get_system_admin_role()
            display_name = f"{payload.first_name.strip()} {payload.last_name.strip()}".strip()

            uid, setup_link = self._identity.provision_admin_identity(
                email=email,
                display_name=display_name,
            )

            if payload.account_status != AdminStatus.ACTIVE:
                # A new administrator created in a non-active state must not be able
                # to sign in before the Super Admin activates the account.
                self._identity.set_admin_disabled(uid=uid, disabled=True)

            self._sync_admin_profile(
                uid=uid,
                first_name=payload.first_name.strip(),
                last_name=payload.last_name.strip(),
                email=email,
                status=payload.account_status.value,
            )
            self._sync_user_profile(
                uid=uid,
                first_name=payload.first_name.strip(),
                last_name=payload.last_name.strip(),
                email=email,
                username=username,
                account_status=self._map_status(payload.account_status).value,
            )

            user = User(
                firebase_uid=uid,
                email=email,
                username=username,
                first_name=payload.first_name.strip(),
                last_name=payload.last_name.strip(),
                account_status=self._map_status(payload.account_status),
                email_verified=False,
                phone_verified=False,
            )
            self._session.add(user)
            self._session.flush()

            admin = Administrator(
                user_id=user.id,
                role_id=role.id,
                admin_role=AdminRoleType.SYSTEM_ADMIN,
                status=payload.account_status,
                contact_number=payload.contact_number.strip(),
                created_by_id=actor.admin_id,
                last_modified_by_id=actor.admin_id,
            )
            self._session.add(admin)
            self._session.flush()
            admin_id = admin.id
            self._session.commit()

            admin = self._get_target_or_raise(admin_id)
            self._succeed_audit(
                actor=actor,
                action_type=AuditActionType.ACCOUNT_MANAGEMENT,
                severity=AuditSeverity.HIGH,
                description="System Administrator registered successfully.",
                target_entity="administrator",
                target_id=str(admin_id),
                correlation_id=correlation_id,
                metadata={
                    "email": email,
                    "username": username,
                    "role": AdminRoleType.SYSTEM_ADMIN.value,
                    "accountStatus": payload.account_status.value,
                },
            )
            return AdminProvisionResult(
                administrator=self._to_read(admin),
                setup_link=setup_link,
                requires_password_setup=True,
            )
        except Exception as exc:
            if uid is not None:
                self._identity.delete_admin_identity(uid=uid)
            self._fail_audit(
                actor=actor,
                action_type=AuditActionType.ACCOUNT_MANAGEMENT,
                severity=AuditSeverity.HIGH,
                description="System Administrator registration failed.",
                target_entity="administrator",
                target_id=email,
                correlation_id=correlation_id,
                reason=str(exc),
                metadata={"email": email, "username": username},
            )
            if isinstance(exc, AdminModuleError):
                raise
            if isinstance(exc, IdentityProviderError):
                raise self._translate_provider_error(
                    exc, "Unable to provision the administrator authentication identity."
                ) from exc
            raise

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def update_system_admin(
        self,
        actor: AdminActor,
        admin_id: uuid.UUID,
        payload: SystemAdminUpdate,
    ) -> SystemAdminRead:
        self._auth.authorize_actor(actor)
        target = self._get_target_or_raise(admin_id)
        if target.deleted_at is not None:
            raise ConflictError("Soft-deleted administrators must be restored before editing.")

        correlation_id = self._begin_audit(
            actor=actor,
            action_type=AuditActionType.ACCOUNT_MANAGEMENT,
            severity=AuditSeverity.MEDIUM,
            description="Administrator details update attempt.",
            target_entity="administrator",
            target_id=str(admin_id),
            metadata={"requestedFields": sorted(payload.model_dump(exclude_none=True).keys())},
        )

        previous_status = target.status
        previous_email = target.user.email
        previous_username = target.user.username
        provider_changed = False

        try:
            target = self._get_target_or_raise(admin_id)
            user = target.user

            if payload.account_status is not None and target.id == actor.admin_id:
                if payload.account_status != AdminStatus.ACTIVE:
                    raise ConflictError(
                        "Administrators cannot suspend or deactivate their own account."
                    )

            if payload.email is not None:
                new_email = str(payload.email).strip().lower()
                if new_email != user.email:
                    existing = self._users.get_by_email(new_email)
                    if existing is not None and existing.id != user.id:
                        raise ConflictError("An account with this email address already exists.")
                    if user.firebase_uid:
                        try:
                            self._identity.update_admin_email(
                                uid=user.firebase_uid,
                                email=new_email,
                            )
                        except IdentityProviderError as exc:
                            raise self._translate_provider_error(
                                exc,
                                "Unable to update the authentication provider email.",
                            ) from exc
                        provider_changed = True
                    user.email = new_email

            if payload.username is not None:
                new_username = payload.username.strip()
                if new_username.lower() != user.username.lower():
                    existing = self._users.get_by_username(new_username)
                    if existing is not None and existing.id != user.id:
                        raise ConflictError("That username is already in use.")
                    user.username = new_username

            if payload.first_name is not None:
                user.first_name = payload.first_name.strip()
            if payload.last_name is not None:
                user.last_name = payload.last_name.strip()
            if payload.contact_number is not None:
                target.contact_number = payload.contact_number.strip()

            if (
                payload.account_status is not None
                and payload.account_status != target.status
            ):
                new_status = payload.account_status
                if (
                    target.admin_role == AdminRoleType.SUPER_ADMIN
                    and target.status == AdminStatus.ACTIVE
                    and new_status != AdminStatus.ACTIVE
                    and self._admins.count_active_super_admins() <= 1
                ):
                    raise ConflictError(
                        "The final active Super Admin account cannot be suspended."
                    )
                if user.firebase_uid:
                    try:
                        self._identity.set_admin_disabled(
                            uid=user.firebase_uid,
                            disabled=new_status != AdminStatus.ACTIVE,
                        )
                    except IdentityProviderError as exc:
                        raise self._translate_provider_error(
                            exc,
                            "Unable to synchronize the account status with the "
                            "authentication provider.",
                        ) from exc
                    provider_changed = True
                target.status = new_status
                user.account_status = self._map_status(new_status)
                if new_status == AdminStatus.SUSPENDED:
                    target.suspended_at = utc_now()
                    target.suspension_reason = "Suspended by Super Admin."
                else:
                    target.suspended_at = None
                    target.suspension_reason = None

            target.last_modified_by_id = actor.admin_id
            user.updated_at = utc_now()
            target.updated_at = utc_now()
            self._session.commit()

            refreshed = self._get_target_or_raise(admin_id)
            if refreshed.user.firebase_uid:
                try:
                    self._sync_admin_profile(
                        uid=refreshed.user.firebase_uid,
                        first_name=refreshed.user.first_name,
                        last_name=refreshed.user.last_name,
                        email=refreshed.user.email,
                        status=refreshed.status.value,
                        role=refreshed.admin_role.value,
                    )
                    self._sync_user_profile(
                        uid=refreshed.user.firebase_uid,
                        first_name=refreshed.user.first_name,
                        last_name=refreshed.user.last_name,
                        email=refreshed.user.email,
                        username=refreshed.user.username,
                        account_status=refreshed.user.account_status.value,
                    )
                except Exception:
                    # The authoritative SQL record and provider status already agree;
                    # Firestore is a compatibility mirror for the existing UI.
                    pass

            self._succeed_audit(
                actor=actor,
                action_type=AuditActionType.ACCOUNT_MANAGEMENT,
                severity=AuditSeverity.MEDIUM,
                description="Administrator details updated successfully.",
                target_entity="administrator",
                target_id=str(admin_id),
                correlation_id=correlation_id,
                metadata={
                    "previousEmail": previous_email,
                    "email": refreshed.user.email,
                    "previousUsername": previous_username,
                    "username": refreshed.user.username,
                    "previousStatus": previous_status.value,
                    "accountStatus": refreshed.status.value,
                },
            )
            return self._to_read(refreshed)
        except Exception as exc:
            if provider_changed and previous_email:
                # Best-effort provider rollback so authentication state is not left ahead
                # of the rolled-back SQL transaction.
                try:
                    if target.user.firebase_uid:
                        self._identity.update_admin_email(
                            uid=target.user.firebase_uid,
                            email=previous_email,
                        )
                        if previous_status == AdminStatus.ACTIVE:
                            self._identity.set_admin_disabled(
                                uid=target.user.firebase_uid,
                                disabled=False,
                            )
                        else:
                            self._identity.set_admin_disabled(
                                uid=target.user.firebase_uid,
                                disabled=True,
                            )
                except Exception:
                    pass
            self._fail_audit(
                actor=actor,
                action_type=AuditActionType.ACCOUNT_MANAGEMENT,
                severity=AuditSeverity.MEDIUM,
                description="Administrator details update failed.",
                target_entity="administrator",
                target_id=str(admin_id),
                correlation_id=correlation_id,
                reason=str(exc),
            )
            if isinstance(exc, AdminModuleError):
                raise
            raise

    # ------------------------------------------------------------------
    # Account recovery
    # ------------------------------------------------------------------
    def initiate_account_recovery(
        self,
        actor: AdminActor,
        admin_id: uuid.UUID,
    ) -> AdminRecoveryResult:
        self._auth.authorize_actor(actor)
        target = self._get_target_or_raise(admin_id)
        if target.deleted_at is not None:
            raise ConflictError(
                "Soft-deleted administrators cannot initiate recovery. Restore the account first."
            )

        correlation_id = self._begin_audit(
            actor=actor,
            action_type=AuditActionType.ACCOUNT_RECOVERY,
            severity=AuditSeverity.MEDIUM,
            description="Administrator account recovery attempt.",
            target_entity="administrator",
            target_id=str(admin_id),
            metadata={"email": target.user.email},
        )

        requested_at = utc_now()
        try:
            link = self._identity.generate_admin_recovery_link(email=target.user.email)
            self._succeed_audit(
                actor=actor,
                action_type=AuditActionType.ACCOUNT_RECOVERY,
                severity=AuditSeverity.MEDIUM,
                description="Administrator recovery link generated by the authentication provider.",
                target_entity="administrator",
                target_id=str(admin_id),
                correlation_id=correlation_id,
                metadata={"email": target.user.email, "provider": "firebase_auth"},
            )
            return AdminRecoveryResult(
                administrator_id=target.id,
                email=target.user.email,
                recovery_link=link,
                requested_at=requested_at,
            )
        except Exception as exc:
            self._fail_audit(
                actor=actor,
                action_type=AuditActionType.ACCOUNT_RECOVERY,
                severity=AuditSeverity.MEDIUM,
                description="Administrator account recovery failed.",
                target_entity="administrator",
                target_id=str(admin_id),
                correlation_id=correlation_id,
                reason=str(exc),
                metadata={"email": target.user.email, "provider": "firebase_auth"},
            )
            if isinstance(exc, AdminModuleError):
                raise
            if isinstance(exc, IdentityProviderError):
                raise self._translate_provider_error(
                    exc, "Unable to initiate account recovery."
                ) from exc
            raise

    # ------------------------------------------------------------------
    # Soft delete / restore
    # ------------------------------------------------------------------
    def soft_delete_system_admin(
        self,
        actor: AdminActor,
        admin_id: uuid.UUID,
        reason: str,
    ) -> SoftDeletedAdminRead:
        self._auth.authorize_actor(actor)
        clean_reason = (reason or "").strip()
        target = self._get_target_or_raise(admin_id)
        previous_status = target.status
        snapshot = {
            "firstName": target.user.first_name,
            "lastName": target.user.last_name,
            "email": target.user.email,
            "username": target.user.username,
            "contactNumber": target.contact_number,
            "role": target.admin_role.value,
            "previousAccountStatus": previous_status.value,
        }
        correlation_id = self._begin_audit(
            actor=actor,
            action_type=AuditActionType.ACCOUNT_MANAGEMENT,
            severity=AuditSeverity.CRITICAL,
            description="System Administrator soft-delete attempt.",
            target_entity="administrator",
            target_id=str(admin_id),
            metadata={"reason": clean_reason, **snapshot},
        )

        provider_disabled = False
        try:
            if len(clean_reason) < 5:
                raise ValidationError(
                    "A deletion reason of at least 5 characters is required."
                )
            if admin_id == actor.admin_id:
                raise ConflictError("Super Admins cannot soft-delete their own account.")

            target = self._get_target_or_raise(admin_id)
            if target.deleted_at is not None:
                raise ConflictError("This administrator account is already soft-deleted.")
            if self._admins.get_pending_deletion(admin_id) is not None:
                raise ConflictError(
                    "An active deletion record already exists for this account."
                )
            if (
                target.admin_role == AdminRoleType.SUPER_ADMIN
                and target.status == AdminStatus.ACTIVE
                and self._admins.count_active_super_admins() <= 1
            ):
                raise ConflictError(
                    "The final active Super Admin account cannot be soft-deleted."
                )

            user = target.user
            if user.firebase_uid:
                try:
                    self._identity.set_admin_disabled(uid=user.firebase_uid, disabled=True)
                except IdentityProviderError as exc:
                    raise self._translate_provider_error(
                        exc, "Unable to disable administrator access in the provider."
                    ) from exc
                provider_disabled = True

            now = utc_now()
            target.status = AdminStatus.SUSPENDED
            target.deleted_at = now
            target.deleted_by_id = actor.admin_id
            target.deletion_reason = clean_reason
            target.suspended_at = now
            target.suspension_reason = clean_reason
            target.last_modified_by_id = actor.admin_id

            user.account_status = AccountStatus.DEACTIVATED
            user.deleted_at = now
            user.updated_at = now

            record = SoftDeletedAdministrator(
                original_admin_id=target.id,
                user_id=user.id,
                first_name=user.first_name,
                last_name=user.last_name,
                email=user.email,
                username=user.username,
                contact_number=target.contact_number,
                original_role=target.admin_role,
                deletion_date=now,
                deleted_by_id=actor.admin_id,
                deletion_reason=clean_reason,
                previous_account_status=previous_status,
                restoration_status=RestorationStatus.PENDING,
            )
            self._session.add(record)
            self._session.flush()
            record_id = record.id
            self._session.commit()

            if user.firebase_uid:
                try:
                    self._sync_admin_profile(
                        uid=user.firebase_uid,
                        first_name=user.first_name,
                        last_name=user.last_name,
                        email=user.email,
                        status="suspended",
                        role=target.admin_role.value,
                    )
                    self._sync_user_profile(
                        uid=user.firebase_uid,
                        first_name=user.first_name,
                        last_name=user.last_name,
                        email=user.email,
                        username=user.username,
                        account_status=user.account_status.value,
                    )
                except Exception:
                    pass

            self._succeed_audit(
                actor=actor,
                action_type=AuditActionType.ACCOUNT_MANAGEMENT,
                severity=AuditSeverity.CRITICAL,
                description="System Administrator soft-deleted successfully.",
                target_entity="administrator",
                target_id=str(admin_id),
                correlation_id=correlation_id,
                metadata={
                    "reason": clean_reason,
                    "softDeletedRecordId": str(record_id),
                    **snapshot,
                },
            )
            stored = self._admins.get_soft_deleted(record_id)
            if stored is None:
                raise NotFoundError("Soft-deleted administrator record was not persisted.")
            return self._soft_to_read(stored)
        except Exception as exc:
            if provider_disabled:
                try:
                    self._identity.set_admin_disabled(uid=target.user.firebase_uid, disabled=False)
                except Exception:
                    pass
            self._fail_audit(
                actor=actor,
                action_type=AuditActionType.ACCOUNT_MANAGEMENT,
                severity=AuditSeverity.CRITICAL,
                description="System Administrator soft-delete failed.",
                target_entity="administrator",
                target_id=str(admin_id),
                correlation_id=correlation_id,
                reason=str(exc),
                metadata={"reason": clean_reason, **snapshot},
            )
            if isinstance(exc, AdminModuleError):
                raise
            raise

    def restore_system_admin(
        self,
        actor: AdminActor,
        record_id: uuid.UUID,
    ) -> SystemAdminRead:
        self._auth.authorize_actor(actor)
        record = self._admins.get_soft_deleted(record_id)
        if record is None:
            raise NotFoundError("Soft-deleted administrator record not found.")
        if record.restoration_status != RestorationStatus.PENDING:
            raise ConflictError("This deletion record has already been processed.")

        target = self._get_target_or_raise(record.original_admin_id)
        if target.deleted_at is None:
            raise ConflictError("The administrator account is not currently soft-deleted.")

        correlation_id = self._begin_audit(
            actor=actor,
            action_type=AuditActionType.ACCOUNT_MANAGEMENT,
            severity=AuditSeverity.HIGH,
            description="System Administrator restoration attempt.",
            target_entity="administrator",
            target_id=str(target.id),
            metadata={
                "softDeletedRecordId": str(record_id),
                "email": record.email,
            },
        )

        provider_enabled = False
        try:
            if not target.user.firebase_uid:
                raise ProviderError(
                    "The administrator has no authentication provider reference."
                )

            try:
                provider_status = self._identity.get_admin_identity(
                    uid=target.user.firebase_uid
                )
            except IdentityProviderError as exc:
                raise self._translate_provider_error(
                    exc, "Unable to verify authentication provider state before restore."
                ) from exc

            provider_disabled_before_restore = bool(provider_status.get("disabled"))

            restored_status = record.previous_account_status
            try:
                self._identity.set_admin_disabled(
                    uid=target.user.firebase_uid,
                    disabled=restored_status != AdminStatus.ACTIVE,
                )
            except IdentityProviderError as exc:
                raise self._translate_provider_error(
                    exc, "Unable to reactivate administrator access in the provider."
                ) from exc
            provider_enabled = True

            now = utc_now()
            target.status = restored_status
            target.deleted_at = None
            target.deleted_by_id = None
            target.deletion_reason = None
            target.last_modified_by_id = actor.admin_id
            if restored_status == AdminStatus.ACTIVE:
                target.suspended_at = None
                target.suspension_reason = None
            target.user.account_status = self._map_status(restored_status)
            target.user.deleted_at = None
            target.user.updated_at = now
            target.updated_at = now

            record.restoration_date = now
            record.restored_by_id = actor.admin_id
            record.restoration_status = RestorationStatus.RESTORED
            self._session.commit()

            try:
                self._sync_admin_profile(
                    uid=target.user.firebase_uid,
                    first_name=target.user.first_name,
                    last_name=target.user.last_name,
                    email=target.user.email,
                    status=restored_status.value,
                    role=target.admin_role.value,
                )
                self._sync_user_profile(
                    uid=target.user.firebase_uid,
                    first_name=target.user.first_name,
                    last_name=target.user.last_name,
                    email=target.user.email,
                    username=target.user.username,
                    account_status=target.user.account_status.value,
                )
            except Exception:
                pass

            refreshed = self._get_target_or_raise(target.id)
            self._succeed_audit(
                actor=actor,
                action_type=AuditActionType.ACCOUNT_MANAGEMENT,
                severity=AuditSeverity.HIGH,
                description="System Administrator restored successfully.",
                target_entity="administrator",
                target_id=str(target.id),
                correlation_id=correlation_id,
                metadata={
                    "softDeletedRecordId": str(record_id),
                    "email": record.email,
                    "providerDisabledBeforeRestore": provider_disabled_before_restore,
                    "restorationStatus": RestorationStatus.RESTORED.value,
                },
            )
            return self._to_read(refreshed)
        except Exception as exc:
            if provider_enabled:
                try:
                    self._identity.set_admin_disabled(
                        uid=target.user.firebase_uid,
                        disabled=True,
                    )
                except Exception:
                    pass
            self._fail_audit(
                actor=actor,
                action_type=AuditActionType.ACCOUNT_MANAGEMENT,
                severity=AuditSeverity.HIGH,
                description="System Administrator restoration failed.",
                target_entity="administrator",
                target_id=str(target.id),
                correlation_id=correlation_id,
                reason=str(exc),
                metadata={"softDeletedRecordId": str(record_id), "email": record.email},
            )
            if isinstance(exc, AdminModuleError):
                raise
            raise

    # ------------------------------------------------------------------
    # Audit trail reads
    # ------------------------------------------------------------------
    def list_audit_trail(
        self,
        actor: AdminActor,
        *,
        page: int = 1,
        page_size: int = 20,
        user: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        status: Any = None,
        action_type: Any = None,
        severity: Any = None,
        actor_role: str | None = None,
        target_entity: str | None = None,
        target_id: str | None = None,
    ) -> AuditTrailPage:
        self._auth.authorize_actor(actor)
        page = max(page, 1)
        page_size = min(max(page_size, 1), 100)
        records, total = self._audit.query(
            page=page,
            page_size=page_size,
            user=user,
            start_date=start_date,
            end_date=end_date,
            status=status,
            action_type=action_type,
            severity=severity,
            actor_role=actor_role,
            target_entity=target_entity,
            target_id=target_id,
        )
        return AuditTrailPage(
            items=[self._audit_to_read(record) for record in records],
            page=page,
            page_size=page_size,
            total=total,
            has_more=page * page_size < total,
        )

    def get_audit_record(
        self,
        actor: AdminActor,
        audit_id: uuid.UUID,
    ) -> AuditTrailRead:
        self._auth.authorize_actor(actor)
        record = self._audit.get(audit_id)
        if record is None:
            raise NotFoundError("Audit record not found.")
        return self._audit_to_read(record)
