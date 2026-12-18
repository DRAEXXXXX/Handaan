import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseEntity, FirebaseSyncStatus, FirebaseSyncType


class FirebaseSyncRecord(BaseEntity):
    """Durable, idempotent tracking record for SQL-to-Firebase synchronizations.

    Stores non-sensitive references needed to safely reconstruct desired
    Firebase Auth or Firestore state from authoritative SQL tables during
    immediate dispatch, retries, and reconciliation.
    """

    __tablename__ = "firebase_sync_records"
    __table_args__ = (
        UniqueConstraint(
            "idempotency_key",
            name="uq_firebase_sync_records_idempotency_key",
        ),
        Index(
            "ix_firebase_sync_status_next_retry",
            "status",
            "next_retry_at",
        ),
        Index(
            "ix_firebase_sync_target",
            "sync_type",
            "target_entity",
            "target_id",
        ),
    )

    sync_type: Mapped[FirebaseSyncType] = mapped_column(
        Enum(FirebaseSyncType, native_enum=False, length=48),
        nullable=False,
        index=True,
    )
    target_entity: Mapped[str] = mapped_column(String(64), nullable=False)
    target_id: Mapped[str] = mapped_column(String(128), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    firebase_uid: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        index=True,
    )
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False)
    desired_state: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[FirebaseSyncStatus] = mapped_column(
        Enum(FirebaseSyncStatus, native_enum=False, length=32),
        default=FirebaseSyncStatus.PENDING,
        nullable=False,
        index=True,
    )
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    last_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    last_attempt_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    next_retry_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    claimed_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    claimed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    requested_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("administrators.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
