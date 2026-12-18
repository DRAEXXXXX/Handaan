from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Sequence

from sqlalchemy import and_, desc, func, or_, select, update
from sqlalchemy.orm import Session

from app.models.administration import FirebaseSyncRecord
from app.models.base import FirebaseSyncStatus, FirebaseSyncType
from app.repositories.base import BaseRepository


class FirebaseSyncRepository(BaseRepository[FirebaseSyncRecord]):
    """Data-access layer for durable SQL-to-Firebase synchronization records."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, FirebaseSyncRecord)

    def get_by_idempotency_key(self, idempotency_key: str) -> FirebaseSyncRecord | None:
        stmt = select(FirebaseSyncRecord).where(
            FirebaseSyncRecord.idempotency_key == idempotency_key
        )
        return self._session.scalar(stmt)

    def list_open_for_target(
        self,
        *,
        sync_type: FirebaseSyncType,
        target_entity: str,
        target_id: str,
    ) -> list[FirebaseSyncRecord]:
        stmt = select(FirebaseSyncRecord).where(
            FirebaseSyncRecord.sync_type == sync_type,
            FirebaseSyncRecord.target_entity == target_entity,
            FirebaseSyncRecord.target_id == target_id,
            FirebaseSyncRecord.status.in_(
                [
                    FirebaseSyncStatus.PENDING,
                    FirebaseSyncStatus.FAILED,
                ]
            ),
        )
        return list(self._session.scalars(stmt).all())

    def list_records(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        status: FirebaseSyncStatus | None = None,
        sync_type: FirebaseSyncType | None = None,
        allowed_sync_types: Sequence[FirebaseSyncType] | None = None,
        target_entity: str | None = None,
        target_id: str | None = None,
        user_id: uuid.UUID | None = None,
    ) -> tuple[list[FirebaseSyncRecord], int]:
        filters = []
        if status is not None:
            filters.append(FirebaseSyncRecord.status == status)
        if sync_type is not None:
            filters.append(FirebaseSyncRecord.sync_type == sync_type)
        if allowed_sync_types is not None:
            if not allowed_sync_types:
                return [], 0
            filters.append(FirebaseSyncRecord.sync_type.in_(list(allowed_sync_types)))
        if target_entity:
            filters.append(FirebaseSyncRecord.target_entity == target_entity.strip())
        if target_id:
            filters.append(FirebaseSyncRecord.target_id == target_id.strip())
        if user_id is not None:
            filters.append(FirebaseSyncRecord.user_id == user_id)

        total = int(
            self._session.scalar(
                select(func.count(FirebaseSyncRecord.id)).where(*filters)
            )
            or 0
        )
        stmt = (
            select(FirebaseSyncRecord)
            .where(*filters)
            .order_by(desc(FirebaseSyncRecord.created_at))
            .offset(max(page - 1, 0) * page_size)
            .limit(page_size)
        )
        return list(self._session.scalars(stmt).all()), total

    def count_by_status(self) -> dict[FirebaseSyncStatus, int]:
        rows = self._session.execute(
            select(FirebaseSyncRecord.status, func.count(FirebaseSyncRecord.id)).group_by(
                FirebaseSyncRecord.status
            )
        ).all()
        return {status: int(cnt) for status, cnt in rows}

    def list_due_retry_candidates(
        self,
        *,
        limit: int = 50,
        now: datetime | None = None,
        respect_backoff: bool = True,
        allowed_sync_types: Sequence[FirebaseSyncType] | None = None,
    ) -> list[FirebaseSyncRecord]:
        current = now or datetime.now(timezone.utc)
        filters = [
            FirebaseSyncRecord.status.in_(
                [FirebaseSyncStatus.PENDING, FirebaseSyncStatus.FAILED]
            )
        ]
        if respect_backoff:
            filters.append(
                or_(
                    FirebaseSyncRecord.next_retry_at.is_(None),
                    FirebaseSyncRecord.next_retry_at <= current,
                )
            )
        if allowed_sync_types is not None:
            if not allowed_sync_types:
                return []
            filters.append(FirebaseSyncRecord.sync_type.in_(list(allowed_sync_types)))

        stmt = (
            select(FirebaseSyncRecord)
            .where(*filters)
            .order_by(FirebaseSyncRecord.created_at.asc())
            .limit(max(1, min(limit, 200)))
        )
        return list(self._session.scalars(stmt).all())

    def try_claim_for_processing(
        self,
        sync_id: uuid.UUID,
        *,
        claim_token: str,
        now: datetime | None = None,
        stale_lock_seconds: int = 300,
    ) -> bool:
        """Atomically claim a PENDING/FAILED (or stale IN_PROGRESS) record."""
        current = now or datetime.now(timezone.utc)
        stale_cutoff = current - timedelta(seconds=stale_lock_seconds)
        stmt = (
            update(FirebaseSyncRecord)
            .where(
                FirebaseSyncRecord.id == sync_id,
                or_(
                    FirebaseSyncRecord.status.in_(
                        [
                            FirebaseSyncStatus.PENDING,
                            FirebaseSyncStatus.FAILED,
                        ]
                    ),
                    and_(
                        FirebaseSyncRecord.status == FirebaseSyncStatus.IN_PROGRESS,
                        or_(
                            FirebaseSyncRecord.claimed_at.is_(None),
                            FirebaseSyncRecord.claimed_at <= stale_cutoff,
                        ),
                    ),
                ),
            )
            .values(
                status=FirebaseSyncStatus.IN_PROGRESS,
                claimed_by=claim_token,
                claimed_at=current,
            )
            .execution_options(synchronize_session=False)
        )
        result = self._session.execute(stmt)
        self._session.commit()
        return int(result.rowcount or 0) == 1
