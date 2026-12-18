import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.base import (
    AccountStatus,
    ActorRole,
    AdminRoleType,
    AdminStatus,
    AuditActionType,
    AuditSeverity,
)
from app.models.identity import Administrator, Permission
from app.repositories.admin_repository import AdminRepository
from app.repositories.user_repository import UserRepository
from app.services.errors import AuthorizationError

CONFIDENTIAL_SYSTEM_ADMIN_PERMISSIONS: frozenset[str] = frozenset(
    {"review_verifications", "review_vendor_applications"}
)

OPERATIONAL_SYSTEM_ADMIN_PERMISSIONS: frozenset[str] = frozenset(
    {
        "moderate_services",
        "manage_customers",
        "manage_support",
        "customer_recovery",
    }
)


@dataclass(frozen=True)
class AdminActor:
    """Historical actor snapshot used by audit writes and authorization checks."""

    admin_id: uuid.UUID
    user_id: uuid.UUID
    user_name: str
    role: AdminRoleType
    email: str
    firebase_uid: str | None = None
    permissions: tuple[str, ...] = ()

    @property
    def actor_role_value(self) -> str:
        return self.role.value


def actor_from_administrator(
    admin: Administrator,
    *,
    permissions: tuple[str, ...] = (),
) -> AdminActor:
    user = admin.user
    return AdminActor(
        admin_id=admin.id,
        user_id=admin.user_id,
        user_name=user.full_name if user else "Unknown Administrator",
        role=admin.admin_role,
        email=user.email if user else "",
        firebase_uid=user.firebase_uid if user else None,
        permissions=permissions,
    )


class AdminAuthorizationService:
    """Backend authorization that never relies on frontend navigation guards."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._admins = AdminRepository(session)
        self._users = UserRepository(session)

    def _record_authorization_failure(
        self,
        *,
        firebase_uid: str,
        reason: str,
        target_entity: str = "admin_api",
    ) -> None:
        """Persist a failed privileged-access attempt without trusting the caller."""
        from app.services.audit_trail_service import AuditTrailService

        user = self._users.get_by_firebase_uid(firebase_uid)
        admin = self._admins.get_by_user_id(user.id) if user is not None else None
        actor_role = (
            admin.admin_role.value if admin is not None else ActorRole.UNKNOWN.value
        )
        try:
            AuditTrailService(self._session).record_failure(
                actor=None,
                user_id=str(user.id) if user is not None else (firebase_uid or None),
                user_name=user.full_name if user is not None else "Unknown User",
                actor_role=actor_role,
                action_type=AuditActionType.ADMINISTRATIVE_ACTION,
                severity=AuditSeverity.HIGH,
                description="Unauthorized privileged operation attempt.",
                target_entity=target_entity,
                failure_reason=reason,
            )
            self._session.commit()
        except Exception:
            # Auditing must never mask the original authorization decision.
            self._session.rollback()

    def _resolve_permissions(self, admin: Administrator) -> tuple[str, ...]:
        """Resolve role permissions while keeping confidential KYC/tax permissions System-Admin-only."""
        role = admin.role
        codes: set[str] = set()
        if role is not None and role.permission_links:
            for link in role.permission_links:
                if link.permission is not None and link.permission.code:
                    codes.add(link.permission.code)
        elif admin.admin_role == AdminRoleType.SYSTEM_ADMIN:
            codes.update(CONFIDENTIAL_SYSTEM_ADMIN_PERMISSIONS)

        if admin.admin_role == AdminRoleType.SUPER_ADMIN:
            # Decision 5: Super Admins never gain confidential KYC/biometric/vendor tax permissions.
            codes.difference_update(CONFIDENTIAL_SYSTEM_ADMIN_PERMISSIONS)
            return tuple(sorted(codes))

        if admin.admin_role == AdminRoleType.SYSTEM_ADMIN:
            # Grant Milestone 4 operational permissions unless an explicit Permission row exists and is omitted.
            for op_perm in OPERATIONAL_SYSTEM_ADMIN_PERMISSIONS:
                exists = self._session.scalar(
                    select(Permission.id).where(Permission.code == op_perm)
                )
                if exists is None:
                    codes.add(op_perm)

        return tuple(sorted(codes))

    def resolve_active_super_admin(self, firebase_uid: str) -> AdminActor:
        if not firebase_uid:
            raise AuthorizationError("Authentication is required.")

        user = self._users.get_by_firebase_uid(firebase_uid)
        if user is None:
            reason = "Administrator account not found."
            self._record_authorization_failure(
                firebase_uid=firebase_uid,
                reason=reason,
                target_entity="super_admin_api",
            )
            raise AuthorizationError(reason)

        admin = self._admins.get_by_user_id(user.id)
        if admin is None:
            reason = "Administrator privileges are required."
            self._record_authorization_failure(
                firebase_uid=firebase_uid,
                reason=reason,
                target_entity="super_admin_api",
            )
            raise AuthorizationError(reason)

        try:
            self.assert_administrator_is_active(admin, user)
        except AuthorizationError as exc:
            self._record_authorization_failure(
                firebase_uid=firebase_uid,
                reason=str(exc),
                target_entity="super_admin_api",
            )
            raise
        if admin.admin_role != AdminRoleType.SUPER_ADMIN:
            reason = "Super Admin privileges are required."
            self._record_authorization_failure(
                firebase_uid=firebase_uid,
                reason=reason,
                target_entity="super_admin_api",
            )
            raise AuthorizationError(reason)

        return actor_from_administrator(
            admin,
            permissions=self._resolve_permissions(admin),
        )

    def resolve_active_system_admin(
        self,
        firebase_uid: str,
        *,
        required_permission: str | None = None,
    ) -> AdminActor:
        """Resolve an active System Administrator and enforce granular permission boundaries.

        Strict role separation (Decision 5): Super Admins are denied access to
        System Admin confidential verification, vendor review, and operational routes.
        """
        if not firebase_uid:
            raise AuthorizationError("Authentication is required.")

        user = self._users.get_by_firebase_uid(firebase_uid)
        if user is None:
            reason = "System Administrator account not found."
            self._record_authorization_failure(
                firebase_uid=firebase_uid,
                reason=reason,
                target_entity="system_admin_api",
            )
            raise AuthorizationError(reason)

        admin = self._admins.get_by_user_id(user.id)
        if admin is None:
            reason = "System Administrator privileges are required."
            self._record_authorization_failure(
                firebase_uid=firebase_uid,
                reason=reason,
                target_entity="system_admin_api",
            )
            raise AuthorizationError(reason)

        try:
            self.assert_administrator_is_active(admin, user)
        except AuthorizationError as exc:
            self._record_authorization_failure(
                firebase_uid=firebase_uid,
                reason=str(exc),
                target_entity="system_admin_api",
            )
            raise

        if admin.admin_role != AdminRoleType.SYSTEM_ADMIN:
            reason = (
                "Super Admins cannot access System Administrator operational or "
                "confidential review routes."
                if admin.admin_role == AdminRoleType.SUPER_ADMIN
                else "System Administrator privileges are required."
            )
            self._record_authorization_failure(
                firebase_uid=firebase_uid,
                reason=reason,
                target_entity="system_admin_api",
            )
            raise AuthorizationError(reason)

        permissions = self._resolve_permissions(admin)
        if required_permission and required_permission not in permissions:
            reason = f"Missing required System Admin permission: {required_permission}."
            self._record_authorization_failure(
                firebase_uid=firebase_uid,
                reason=reason,
                target_entity="system_admin_api",
            )
            raise AuthorizationError(reason)

        return actor_from_administrator(admin, permissions=permissions)

    @staticmethod
    def assert_administrator_is_active(admin: Administrator, user=None) -> None:
        """Reject suspended/soft-deleted accounts even with a live auth session."""
        resolved_user = user if user is not None else admin.user
        if admin.deleted_at is not None or (
            resolved_user is not None and resolved_user.deleted_at is not None
        ):
            raise AuthorizationError(
                "This administrator account has been soft-deleted and cannot access "
                "privileged system functions."
            )
        if admin.status != AdminStatus.ACTIVE:
            raise AuthorizationError(
                "This administrator account is suspended and cannot access privileged "
                "system functions."
            )
        if (
            resolved_user is not None
            and resolved_user.account_status != AccountStatus.ACTIVE
        ):
            raise AuthorizationError(
                "This administrator authentication identity is not active."
            )

    @staticmethod
    def require_super_admin(actor: AdminActor) -> None:
        if actor.role != AdminRoleType.SUPER_ADMIN:
            raise AuthorizationError("Super Admin privileges are required.")

    def authorize_actor(self, actor: AdminActor) -> None:
        """Re-validate the Super Admin actor's live database state before each privileged action."""
        if actor.role != AdminRoleType.SUPER_ADMIN:
            reason = "Super Admin privileges are required."
            self._record_authorization_failure(
                firebase_uid=actor.firebase_uid or "",
                reason=reason,
                target_entity="super_admin_api",
            )
            raise AuthorizationError(reason)

        admin = self._admins.get_with_user(actor.admin_id)
        if admin is None:
            reason = "Administrator account not found."
            self._record_authorization_failure(
                firebase_uid=actor.firebase_uid or "",
                reason=reason,
                target_entity="super_admin_api",
            )
            raise AuthorizationError(reason)

        try:
            self.assert_administrator_is_active(admin)
        except AuthorizationError as exc:
            self._record_authorization_failure(
                firebase_uid=actor.firebase_uid or "",
                reason=str(exc),
                target_entity="super_admin_api",
            )
            raise

    def authorize_system_admin(
        self,
        actor: AdminActor,
        *,
        required_permission: str | None = None,
    ) -> None:
        """Re-validate the System Admin actor's live database state and permissions."""
        if actor.role != AdminRoleType.SYSTEM_ADMIN:
            reason = "System Administrator privileges are required."
            self._record_authorization_failure(
                firebase_uid=actor.firebase_uid or "",
                reason=reason,
                target_entity="system_admin_api",
            )
            raise AuthorizationError(reason)

        admin = self._admins.get_with_user(actor.admin_id)
        if admin is None or admin.admin_role != AdminRoleType.SYSTEM_ADMIN:
            reason = "System Administrator account not found."
            self._record_authorization_failure(
                firebase_uid=actor.firebase_uid or "",
                reason=reason,
                target_entity="system_admin_api",
            )
            raise AuthorizationError(reason)

        try:
            self.assert_administrator_is_active(admin)
        except AuthorizationError as exc:
            self._record_authorization_failure(
                firebase_uid=actor.firebase_uid or "",
                reason=str(exc),
                target_entity="system_admin_api",
            )
            raise

        permissions = self._resolve_permissions(admin)
        if required_permission and required_permission not in permissions:
            reason = f"Missing required System Admin permission: {required_permission}."
            self._record_authorization_failure(
                firebase_uid=actor.firebase_uid or "",
                reason=reason,
                target_entity="system_admin_api",
            )
            raise AuthorizationError(reason)
