import uuid
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.base import AuditActionType, AuditSeverity, AuditStatus
from app.models.identity import AuditTrail
from app.repositories.base import BaseRepository


class AuditTrailRepository(BaseRepository[AuditTrail]):
    """Read/append repository for the append-only system-wide audit trail."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, AuditTrail)

    def get_by_id(self, audit_id: uuid.UUID) -> AuditTrail | None:
        return self._session.get(AuditTrail, audit_id)

    def query(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        user: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        status: AuditStatus | None = None,
        action_type: AuditActionType | None = None,
        severity: AuditSeverity | None = None,
        actor_role: str | None = None,
        target_entity: str | None = None,
        target_id: str | None = None,
    ) -> tuple[list[AuditTrail], int]:
        filters = []
        if user:
            pattern = f"%{user.strip().lower()}%"
            filters.append(
                or_(
                    func.lower(AuditTrail.user_id).like(pattern),
                    func.lower(AuditTrail.user_name).like(pattern),
                )
            )
        if start_date is not None:
            filters.append(AuditTrail.date_time >= start_date)
        if end_date is not None:
            filters.append(AuditTrail.date_time <= end_date)
        if status is not None:
            filters.append(AuditTrail.status == status)
        if action_type is not None:
            filters.append(AuditTrail.action_type == action_type)
        if severity is not None:
            filters.append(AuditTrail.severity == severity)
        if actor_role:
            filters.append(AuditTrail.actor_role == actor_role.strip().lower())
        if target_entity:
            filters.append(AuditTrail.target_entity == target_entity.strip())
        if target_id:
            filters.append(AuditTrail.target_id == target_id.strip())

        count_stmt = select(func.count(AuditTrail.id)).where(*filters)
        total = int(self._session.scalar(count_stmt) or 0)

        stmt = (
            select(AuditTrail)
            .where(*filters)
            .order_by(AuditTrail.date_time.desc(), AuditTrail.created_at.desc())
            .offset(max(page - 1, 0) * page_size)
            .limit(page_size)
        )
        return list(self._session.scalars(stmt).all()), total
