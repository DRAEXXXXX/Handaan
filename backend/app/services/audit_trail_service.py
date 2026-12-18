import uuid
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.models.base import (
    ActorRole,
    AuditActionType,
    AuditSeverity,
    AuditStatus,
)
from app.models.identity import AuditTrail
from app.models.base.mixins import utc_now
from app.repositories.audit_trail_repository import AuditTrailRepository
from app.services.admin_authorization import AdminActor

_SENSITIVE_KEY_MARKERS = (
    "password",
    "passwd",
    "secret",
    "token",
    "credential",
    "authorization",
    "api_key",
    "apikey",
    "recovery_link",
    "reset_link",
    "setup_link",
)


def sanitize_audit_metadata(value: Any) -> Any:
    """Recursively strip secrets, credentials, links and tokens from audit metadata."""
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for key, item in value.items():
            key_text = str(key).lower()
            if any(marker in key_text for marker in _SENSITIVE_KEY_MARKERS):
                continue
            cleaned[str(key)] = sanitize_audit_metadata(item)
        return cleaned
    if isinstance(value, (list, tuple)):
        return [sanitize_audit_metadata(item) for item in value]
    return value


class AuditTrailService:
    """Centralized append-only audit logging for every audited operation."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._repo = AuditTrailRepository(session)

    @staticmethod
    def new_correlation_id() -> str:
        return str(uuid.uuid4())

    def record(
        self,
        *,
        actor: AdminActor | None,
        status: AuditStatus,
        action_type: AuditActionType,
        severity: AuditSeverity,
        description: str | None = None,
        target_entity: str | None = None,
        target_id: str | None = None,
        failure_reason: str | None = None,
        metadata: dict[str, Any] | None = None,
        correlation_id: str | None = None,
        user_id: str | None = None,
        user_name: str | None = None,
        actor_role: str | None = None,
        date_time: datetime | None = None,
    ) -> AuditTrail:
        record = AuditTrail(
            user_id=user_id if user_id is not None else (
                str(actor.user_id) if actor else "system"
            ),
            user_name=user_name if user_name is not None else (
                actor.user_name if actor else "Handaan System"
            ),
            actor_role=actor_role if actor_role is not None else (
                actor.actor_role_value if actor else ActorRole.SYSTEM.value
            ),
            date_time=date_time or utc_now(),
            status=status,
            action_type=action_type,
            severity=severity,
            target_entity=target_entity,
            target_id=target_id,
            description=description,
            failure_reason=failure_reason,
            event_metadata=sanitize_audit_metadata(metadata) if metadata else None,
            correlation_id=correlation_id or self.new_correlation_id(),
        )
        self._session.add(record)
        self._session.flush()
        return record

    def record_attempt(
        self,
        *,
        actor: AdminActor | None,
        action_type: AuditActionType,
        severity: AuditSeverity,
        description: str | None = None,
        target_entity: str | None = None,
        target_id: str | None = None,
        metadata: dict[str, Any] | None = None,
        correlation_id: str | None = None,
        user_id: str | None = None,
        user_name: str | None = None,
        actor_role: str | None = None,
    ) -> AuditTrail:
        return self.record(
            actor=actor,
            status=AuditStatus.ATTEMPT,
            action_type=action_type,
            severity=severity,
            description=description,
            target_entity=target_entity,
            target_id=target_id,
            metadata=metadata,
            correlation_id=correlation_id,
            user_id=user_id,
            user_name=user_name,
            actor_role=actor_role,
        )

    def record_success(
        self,
        *,
        actor: AdminActor | None,
        action_type: AuditActionType,
        severity: AuditSeverity,
        description: str | None = None,
        target_entity: str | None = None,
        target_id: str | None = None,
        metadata: dict[str, Any] | None = None,
        correlation_id: str | None = None,
        user_id: str | None = None,
        user_name: str | None = None,
        actor_role: str | None = None,
    ) -> AuditTrail:
        return self.record(
            actor=actor,
            status=AuditStatus.SUCCESS,
            action_type=action_type,
            severity=severity,
            description=description,
            target_entity=target_entity,
            target_id=target_id,
            metadata=metadata,
            correlation_id=correlation_id,
            user_id=user_id,
            user_name=user_name,
            actor_role=actor_role,
        )

    def record_failure(
        self,
        *,
        actor: AdminActor | None,
        action_type: AuditActionType,
        severity: AuditSeverity,
        failure_reason: str,
        description: str | None = None,
        target_entity: str | None = None,
        target_id: str | None = None,
        metadata: dict[str, Any] | None = None,
        correlation_id: str | None = None,
        user_id: str | None = None,
        user_name: str | None = None,
        actor_role: str | None = None,
    ) -> AuditTrail:
        return self.record(
            actor=actor,
            status=AuditStatus.FAILED,
            action_type=action_type,
            severity=severity,
            description=description,
            target_entity=target_entity,
            target_id=target_id,
            failure_reason=failure_reason,
            metadata=metadata,
            correlation_id=correlation_id,
            user_id=user_id,
            user_name=user_name,
            actor_role=actor_role,
        )

    def record_user_action(
        self,
        *,
        user_id: str | None,
        user_name: str,
        actor_role: str,
        action_type: AuditActionType,
        severity: AuditSeverity = AuditSeverity.INFO,
        status: AuditStatus = AuditStatus.SUCCESS,
        description: str | None = None,
        target_entity: str | None = None,
        target_id: str | None = None,
        failure_reason: str | None = None,
        metadata: dict[str, Any] | None = None,
        correlation_id: str | None = None,
    ) -> AuditTrail:
        """Record an audited action performed by a customer, vendor, or system webhook."""
        return self.record(
            actor=None,
            status=status,
            action_type=action_type,
            severity=severity,
            description=description,
            target_entity=target_entity,
            target_id=target_id,
            failure_reason=failure_reason,
            metadata=metadata,
            correlation_id=correlation_id,
            user_id=user_id,
            user_name=user_name,
            actor_role=actor_role,
        )

    def get(self, audit_id: uuid.UUID) -> AuditTrail | None:
        return self._repo.get_by_id(audit_id)

    def query(self, **filters: Any) -> tuple[list[AuditTrail], int]:
        return self._repo.query(**filters)
