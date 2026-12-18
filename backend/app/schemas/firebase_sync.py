from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.base import FirebaseSyncStatus, FirebaseSyncType


class FirebaseSyncRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sync_type: FirebaseSyncType
    target_entity: str
    target_id: str
    user_id: uuid.UUID
    firebase_uid: str | None
    idempotency_key: str
    desired_state: str
    status: FirebaseSyncStatus
    attempt_count: int
    max_attempts: int
    last_error: str | None
    last_attempt_at: datetime | None
    next_retry_at: datetime | None
    synced_at: datetime | None
    requested_by_admin_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class FirebaseSyncRecordPageRead(BaseModel):
    items: list[FirebaseSyncRecordRead]
    page: int
    page_size: int
    total: int
    has_more: bool


class FirebaseSyncSummaryRead(BaseModel):
    pending_count: int = 0
    in_progress_count: int = 0
    synced_count: int = 0
    failed_count: int = 0
    permanent_failure_count: int = 0


class SuperAdminFirebaseSyncMonitorRead(BaseModel):
    summary: FirebaseSyncSummaryRead
    items: list[FirebaseSyncRecordRead]
    page: int
    page_size: int
    total: int
    has_more: bool


class FirebaseSyncRetryRequest(BaseModel):
    force: bool = True


class FirebaseSyncBatchRetryRequest(BaseModel):
    limit: int = Field(default=25, ge=1, le=200)
    force: bool = False


class FirebaseSyncRetryResultRead(BaseModel):
    record: FirebaseSyncRecordRead
    executed: bool
    outcome: str


class FirebaseSyncBatchRetryResultRead(BaseModel):
    attempted: int
    synced: int
    failed: int
    permanent_failures: int
    skipped: int
    results: list[FirebaseSyncRetryResultRead]


class ReconciliationBatchRequest(BaseModel):
    limit: int = Field(default=50, ge=1, le=200)


class UserReconciliationItemRead(BaseModel):
    user_id: uuid.UUID
    firebase_uid: str | None
    outcome: str
    discrepancies: list[str]
    sync_record_ids: list[uuid.UUID]
    sanitized_error: str | None = None


class ReconciliationReportRead(BaseModel):
    total_inspected: int
    in_sync: int
    reconciled: int
    failed: int
    skipped: int
    items: list[UserReconciliationItemRead]


class ReconciliationHistoryItemRead(BaseModel):
    audit_id: uuid.UUID
    date_time: datetime
    status: str
    target_entity: str | None
    target_id: str | None
    description: str | None
    failure_reason: str | None
    metadata: dict | None


class ReconciliationHistoryPageRead(BaseModel):
    items: list[ReconciliationHistoryItemRead]
    page: int
    page_size: int
    total: int
    has_more: bool
