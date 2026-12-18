import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Enum, Index, String, Text, event
from sqlalchemy.orm import Mapped, Mapper, mapped_column

from app.models.base import AuditActionType, AuditSeverity, AuditStatus, BaseEntity
from app.models.base.mixins import utc_now


class AuditTrailImmutableError(RuntimeError):
    """Raised when an attempt is made to mutate an append-only audit record."""


class AuditTrail(BaseEntity):
    """System-wide, append-only audit record.

    Actor identity (``user_id``, ``user_name`` and ``actor_role``) is snapshotted
    at write time so historical records remain meaningful after profile changes.
    The record has no credential fields and must never contain secrets or tokens.
    """

    __tablename__ = "audit_trails"
    __table_args__ = (
        Index("ix_audit_trails_user_date", "user_id", "date_time"),
        Index("ix_audit_trails_status_date", "status", "date_time"),
        Index("ix_audit_trails_action_date", "action_type", "date_time"),
        Index("ix_audit_trails_severity_date", "severity", "date_time"),
        Index("ix_audit_trails_actor_date", "actor_role", "date_time"),
        Index("ix_audit_trails_target", "target_entity", "target_id"),
        Index("ix_audit_trails_correlation", "correlation_id"),
    )

    user_id: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        index=True,
    )
    user_name: Mapped[str] = mapped_column(String(200), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    date_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
        index=True,
    )
    status: Mapped[AuditStatus] = mapped_column(
        Enum(AuditStatus, native_enum=False, length=16),
        nullable=False,
        index=True,
    )
    action_type: Mapped[AuditActionType] = mapped_column(
        Enum(AuditActionType, native_enum=False, length=48),
        nullable=False,
        index=True,
    )
    severity: Mapped[AuditSeverity] = mapped_column(
        Enum(AuditSeverity, native_enum=False, length=16),
        nullable=False,
        index=True,
    )
    target_entity: Mapped[str | None] = mapped_column(String(80), nullable=True)
    target_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    event_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        "metadata",
        JSON,
        nullable=True,
    )
    correlation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    def __repr__(self) -> str:
        return (
            f"<AuditTrail(id={self.id}, status={self.status}, "
            f"action={self.action_type}, severity={self.severity})>"
        )


@event.listens_for(AuditTrail, "before_update")
def _block_audit_update(_mapper: Mapper[Any], _connection: Any, _target: AuditTrail) -> None:
    raise AuditTrailImmutableError("Audit trail records are append-only and cannot be updated.")


@event.listens_for(AuditTrail, "before_delete")
def _block_audit_delete(_mapper: Mapper[Any], _connection: Any, _target: AuditTrail) -> None:
    raise AuditTrailImmutableError("Audit trail records are append-only and cannot be deleted.")
