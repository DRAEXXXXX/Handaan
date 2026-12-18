import uuid
from collections.abc import Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.base import AdminRoleType, AdminStatus, RestorationStatus
from app.models.identity import Administrator, SoftDeletedAdministrator, User
from app.repositories.base import BaseRepository


class AdminRepository(BaseRepository[Administrator]):
    """Persistence queries for administrator accounts and soft-deletion history."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, Administrator)

    def get_with_user(self, admin_id: uuid.UUID) -> Administrator | None:
        stmt = (
            select(Administrator)
            .options(joinedload(Administrator.user), joinedload(Administrator.role))
            .where(Administrator.id == admin_id)
        )
        return self._session.scalar(stmt)

    def get_by_user_id(self, user_id: uuid.UUID) -> Administrator | None:
        stmt = (
            select(Administrator)
            .options(joinedload(Administrator.user), joinedload(Administrator.role))
            .where(Administrator.user_id == user_id)
        )
        return self._session.scalar(stmt)

    def get_by_email(self, email: str) -> Administrator | None:
        stmt = (
            select(Administrator)
            .join(Administrator.user)
            .options(joinedload(Administrator.user))
            .where(func.lower(User.email) == email.strip().lower())
        )
        return self._session.scalar(stmt)

    def get_by_username(self, username: str) -> Administrator | None:
        stmt = (
            select(Administrator)
            .join(Administrator.user)
            .options(joinedload(Administrator.user))
            .where(func.lower(User.username) == username.strip().lower())
        )
        return self._session.scalar(stmt)

    def list_administrators(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        include_deleted: bool = False,
        role: AdminRoleType | None = None,
    ) -> tuple[list[Administrator], int]:
        filters = []
        if not include_deleted:
            filters.append(Administrator.deleted_at.is_(None))
        if role is not None:
            filters.append(Administrator.admin_role == role)
        if search:
            pattern = f"%{search.strip().lower()}%"
            filters.append(
                or_(
                    func.lower(User.first_name).like(pattern),
                    func.lower(User.last_name).like(pattern),
                    func.lower(User.email).like(pattern),
                    func.lower(User.username).like(pattern),
                )
            )

        base = select(Administrator).join(Administrator.user).where(*filters)
        count_stmt = select(func.count()).select_from(base.subquery())
        total = int(self._session.scalar(count_stmt) or 0)

        stmt = (
            base.options(joinedload(Administrator.user))
            .order_by(Administrator.created_at.desc())
            .offset(max(page - 1, 0) * page_size)
            .limit(page_size)
        )
        return list(self._session.scalars(stmt).unique().all()), total

    def count_active_super_admins(self) -> int:
        stmt = (
            select(func.count(Administrator.id))
            .join(Administrator.user)
            .where(
                Administrator.admin_role == AdminRoleType.SUPER_ADMIN,
                Administrator.status == AdminStatus.ACTIVE,
                Administrator.deleted_at.is_(None),
                User.deleted_at.is_(None),
            )
        )
        return int(self._session.scalar(stmt) or 0)

    def get_pending_deletion(self, admin_id: uuid.UUID) -> SoftDeletedAdministrator | None:
        stmt = select(SoftDeletedAdministrator).where(
            SoftDeletedAdministrator.original_admin_id == admin_id,
            SoftDeletedAdministrator.restoration_status == RestorationStatus.PENDING,
        )
        return self._session.scalar(stmt)

    def get_soft_deleted(self, record_id: uuid.UUID) -> SoftDeletedAdministrator | None:
        return self._session.get(SoftDeletedAdministrator, record_id)

    def list_soft_deleted(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        status: RestorationStatus | None = RestorationStatus.PENDING,
    ) -> tuple[list[SoftDeletedAdministrator], int]:
        filters = []
        if status is not None:
            filters.append(SoftDeletedAdministrator.restoration_status == status)
        if search:
            pattern = f"%{search.strip().lower()}%"
            filters.append(
                or_(
                    func.lower(SoftDeletedAdministrator.first_name).like(pattern),
                    func.lower(SoftDeletedAdministrator.last_name).like(pattern),
                    func.lower(SoftDeletedAdministrator.email).like(pattern),
                    func.lower(SoftDeletedAdministrator.username).like(pattern),
                )
            )

        count_stmt = select(func.count(SoftDeletedAdministrator.id)).where(*filters)
        total = int(self._session.scalar(count_stmt) or 0)
        stmt = (
            select(SoftDeletedAdministrator)
            .where(*filters)
            .order_by(SoftDeletedAdministrator.deletion_date.desc())
            .offset(max(page - 1, 0) * page_size)
            .limit(page_size)
        )
        return list(self._session.scalars(stmt).all()), total

    def add_soft_deleted(self, record: SoftDeletedAdministrator) -> SoftDeletedAdministrator:
        self._session.add(record)
        self._session.flush()
        return record

    def list_by_ids(self, ids: Sequence[uuid.UUID]) -> list[Administrator]:
        if not ids:
            return []
        stmt = select(Administrator).where(Administrator.id.in_(ids))
        return list(self._session.scalars(stmt).all())
