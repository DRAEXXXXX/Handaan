from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models.base import NotificationType
from app.models.communications import (
    DeviceToken,
    Notification,
    NotificationPreference,
)


class NotificationRepository:
    """Data access layer for user-scoped notifications, preferences, and device tokens."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_for_user(
        self,
        user_id: uuid.UUID,
        *,
        page: int = 1,
        page_size: int = 20,
        unread_only: bool = False,
    ) -> tuple[list[Notification], int]:
        filters = [Notification.user_id == user_id]
        if unread_only:
            filters.append(Notification.is_read.is_(False))

        total = int(
            self._session.scalar(
                select(func.count(Notification.id)).where(*filters)
            )
            or 0
        )
        stmt = (
            select(Notification)
            .where(*filters)
            .order_by(Notification.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self._session.scalars(stmt).all()), total

    def count_unread(self, user_id: uuid.UUID) -> int:
        return int(
            self._session.scalar(
                select(func.count(Notification.id)).where(
                    Notification.user_id == user_id,
                    Notification.is_read.is_(False),
                )
            )
            or 0
        )

    def get_for_user(
        self,
        notification_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> Notification | None:
        return self._session.scalar(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.user_id == user_id,
            )
        )

    def find_duplicate(
        self,
        *,
        user_id: uuid.UUID,
        notification_type: NotificationType,
        reference_entity: str | None,
        reference_id: str | None,
        title: str,
    ) -> Notification | None:
        stmt = select(Notification).where(
            Notification.user_id == user_id,
            Notification.notification_type == notification_type,
            Notification.title == title,
        )
        if reference_entity is None:
            stmt = stmt.where(Notification.reference_entity.is_(None))
        else:
            stmt = stmt.where(Notification.reference_entity == reference_entity)
        if reference_id is None:
            stmt = stmt.where(Notification.reference_id.is_(None))
        else:
            stmt = stmt.where(Notification.reference_id == reference_id)
        return self._session.scalar(stmt)

    def mark_all_read(
        self,
        user_id: uuid.UUID,
        *,
        read_at: datetime,
    ) -> int:
        result = self._session.execute(
            update(Notification)
            .where(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
            .values(is_read=True, read_at=read_at, updated_at=read_at)
        )
        return int(result.rowcount or 0)

    def get_preference(self, user_id: uuid.UUID) -> NotificationPreference | None:
        return self._session.scalar(
            select(NotificationPreference).where(
                NotificationPreference.user_id == user_id
            )
        )

    def get_or_create_preference(
        self,
        user_id: uuid.UUID,
    ) -> NotificationPreference:
        pref = self.get_preference(user_id)
        if pref is None:
            pref = NotificationPreference(user_id=user_id)
            self._session.add(pref)
            self._session.flush()
        return pref

    def get_device_token(self, token: str) -> DeviceToken | None:
        return self._session.scalar(
            select(DeviceToken).where(DeviceToken.token == token)
        )

    def get_user_device_token(
        self,
        *,
        user_id: uuid.UUID,
        token: str,
    ) -> DeviceToken | None:
        return self._session.scalar(
            select(DeviceToken).where(
                DeviceToken.user_id == user_id,
                DeviceToken.token == token,
            )
        )

    def list_active_tokens_for_user(
        self,
        user_id: uuid.UUID,
    ) -> list[DeviceToken]:
        return list(
            self._session.scalars(
                select(DeviceToken).where(
                    DeviceToken.user_id == user_id,
                    DeviceToken.is_active.is_(True),
                )
            ).all()
        )
