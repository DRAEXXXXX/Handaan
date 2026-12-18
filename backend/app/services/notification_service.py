from __future__ import annotations

import logging
import uuid
from collections.abc import Sequence
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.base import NotificationType
from app.models.communications import (
    DeviceToken,
    Notification,
    NotificationPreference,
)
from app.repositories.notification_repository import NotificationRepository
from app.schemas.notifications import (
    DeviceTokenDeactivateRequest,
    DeviceTokenRegisterRequest,
    DeviceTokenStatusResponse,
    MarkAllReadResponse,
    NotificationPageRead,
    NotificationPreferenceRead,
    NotificationPreferenceUpdate,
    NotificationRead,
    UnreadCountRead,
)
from app.services.errors import NotFoundError
from app.services.push_notification_adapter import (
    FirebaseMessagingAdapter,
    PushDeliveryResult,
    PushNotificationAdapter,
)

logger = logging.getLogger("handaan.notifications")

_BOOKING_EVENT_TYPES: frozenset[NotificationType] = frozenset(
    {
        NotificationType.BOOKING_UPDATE,
        NotificationType.INQUIRY_RESPONSE,
        NotificationType.QUOTATION_RECEIVED,
        NotificationType.PAYMENT_UPDATE,
    }
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class NotificationService:
    """Authoritative SQL notification management with best-effort post-commit FCM delivery."""

    def __init__(
        self,
        session: Session,
        *,
        push_adapter: PushNotificationAdapter | None = None,
    ) -> None:
        self._session = session
        self._repo = NotificationRepository(session)
        self._push_adapter = push_adapter or FirebaseMessagingAdapter()

    @staticmethod
    def _is_category_enabled(
        pref: NotificationPreference | None,
        notification_type: NotificationType,
    ) -> bool:
        if pref is None:
            return True
        if notification_type in _BOOKING_EVENT_TYPES:
            return pref.booking_updates_enabled
        if notification_type == NotificationType.NEW_MESSAGE:
            return pref.messages_enabled
        if notification_type == NotificationType.REVIEW_RECEIVED:
            return pref.reviews_enabled
        return True

    def create_in_transaction(
        self,
        *,
        user_id: uuid.UUID,
        notification_type: NotificationType,
        title: str,
        body: str,
        reference_entity: str | None = None,
        reference_id: str | None = None,
    ) -> Notification | None:
        """Persist an in-app notification in the active SQL transaction if enabled and non-duplicate.

        Returns the newly created `Notification` (or `None` if suppressed by user preferences
        or already present as a duplicate).
        """
        pref = self._repo.get_preference(user_id)
        if pref is not None:
            if not pref.in_app_enabled or not self._is_category_enabled(
                pref, notification_type
            ):
                return None

        duplicate = self._repo.find_duplicate(
            user_id=user_id,
            notification_type=notification_type,
            reference_entity=reference_entity,
            reference_id=reference_id,
            title=title,
        )
        if duplicate is not None:
            return None

        notification = Notification(
            user_id=user_id,
            notification_type=notification_type,
            title=title,
            body=body,
            reference_entity=reference_entity,
            reference_id=reference_id,
        )
        self._session.add(notification)
        self._session.flush()
        return notification

    def dispatch_push_for_notifications(
        self,
        notifications: Sequence[Notification],
    ) -> PushDeliveryResult:
        """Best-effort post-commit FCM push dispatch; never raises or rolls back business state."""
        total_attempted = 0
        total_sent = 0
        total_failed = 0
        all_invalid_tokens: list[str] = []

        for notif in notifications:
            try:
                pref = self._repo.get_preference(notif.user_id)
                if pref is not None:
                    if not pref.push_enabled or not self._is_category_enabled(
                        pref, notif.notification_type
                    ):
                        continue

                active_tokens = self._repo.list_active_tokens_for_user(notif.user_id)
                if not active_tokens:
                    continue

                token_strings = [item.token for item in active_tokens]
                data = {
                    "notification_id": str(notif.id),
                    "notification_type": notif.notification_type.value,
                }
                if notif.reference_entity:
                    data["reference_entity"] = notif.reference_entity
                if notif.reference_id:
                    data["reference_id"] = notif.reference_id

                result = self._push_adapter.send_to_tokens(
                    token_strings,
                    title=notif.title,
                    body=notif.body,
                    data=data,
                )
                total_attempted += result.attempted_count
                total_sent += result.sent_count
                total_failed += result.failed_count

                if result.invalid_tokens:
                    all_invalid_tokens.extend(result.invalid_tokens)
                    for invalid_token in result.invalid_tokens:
                        token_row = self._repo.get_device_token(invalid_token)
                        if token_row is not None and token_row.is_active:
                            token_row.is_active = False
                    self._session.commit()
            except Exception as exc:
                logger.warning(
                    "Post-commit push delivery error ignored (%s).",
                    type(exc).__name__,
                )
                try:
                    self._session.rollback()
                except Exception:
                    pass

        return PushDeliveryResult(
            attempted_count=total_attempted,
            sent_count=total_sent,
            failed_count=total_failed,
            invalid_tokens=tuple(all_invalid_tokens),
        )

    def list_notifications(
        self,
        user_id: uuid.UUID,
        *,
        page: int = 1,
        page_size: int = 20,
        unread_only: bool = False,
    ) -> NotificationPageRead:
        safe_page = max(page, 1)
        safe_page_size = min(max(page_size, 1), 100)
        rows, total = self._repo.list_for_user(
            user_id,
            page=safe_page,
            page_size=safe_page_size,
            unread_only=unread_only,
        )
        unread_count = self._repo.count_unread(user_id)
        return NotificationPageRead(
            items=[NotificationRead.model_validate(item) for item in rows],
            page=safe_page,
            page_size=safe_page_size,
            total=total,
            unread_count=unread_count,
            has_more=safe_page * safe_page_size < total,
        )

    def get_unread_count(self, user_id: uuid.UUID) -> UnreadCountRead:
        return UnreadCountRead(unread_count=self._repo.count_unread(user_id))

    def mark_read(
        self,
        user_id: uuid.UUID,
        notification_id: uuid.UUID,
    ) -> NotificationRead:
        notif = self._repo.get_for_user(notification_id, user_id)
        if notif is None:
            raise NotFoundError("Notification not found.")
        if not notif.is_read:
            notif.is_read = True
            notif.read_at = _utc_now()
            self._session.commit()
            self._session.refresh(notif)
        return NotificationRead.model_validate(notif)

    def mark_all_read(self, user_id: uuid.UUID) -> MarkAllReadResponse:
        updated = self._repo.mark_all_read(user_id, read_at=_utc_now())
        self._session.commit()
        return MarkAllReadResponse(updated_count=updated)

    def get_preferences(self, user_id: uuid.UUID) -> NotificationPreferenceRead:
        pref = self._repo.get_or_create_preference(user_id)
        self._session.commit()
        self._session.refresh(pref)
        return NotificationPreferenceRead.model_validate(pref)

    def update_preferences(
        self,
        user_id: uuid.UUID,
        payload: NotificationPreferenceUpdate,
    ) -> NotificationPreferenceRead:
        pref = self._repo.get_or_create_preference(user_id)
        if payload.push_enabled is not None:
            pref.push_enabled = payload.push_enabled
        if payload.in_app_enabled is not None:
            pref.in_app_enabled = payload.in_app_enabled
        if payload.booking_updates_enabled is not None:
            pref.booking_updates_enabled = payload.booking_updates_enabled
        if payload.messages_enabled is not None:
            pref.messages_enabled = payload.messages_enabled
        if payload.reviews_enabled is not None:
            pref.reviews_enabled = payload.reviews_enabled
        self._session.commit()
        self._session.refresh(pref)
        return NotificationPreferenceRead.model_validate(pref)

    def register_device_token(
        self,
        user_id: uuid.UUID,
        payload: DeviceTokenRegisterRequest,
    ) -> DeviceTokenStatusResponse:
        now = _utc_now()
        existing = self._repo.get_device_token(payload.token)
        if existing is None:
            existing = DeviceToken(
                user_id=user_id,
                token=payload.token,
                platform=payload.platform,
                is_active=True,
                last_seen_at=now,
            )
            self._session.add(existing)
        else:
            existing.user_id = user_id
            existing.platform = payload.platform
            existing.is_active = True
            existing.last_seen_at = now

        self._session.commit()
        self._session.refresh(existing)
        return DeviceTokenStatusResponse(
            registered=True,
            platform=existing.platform,
            is_active=existing.is_active,
            last_seen_at=existing.last_seen_at,
        )

    def deactivate_device_token(
        self,
        user_id: uuid.UUID,
        payload: DeviceTokenDeactivateRequest,
    ) -> DeviceTokenStatusResponse:
        existing = self._repo.get_user_device_token(
            user_id=user_id,
            token=payload.token,
        )
        if existing is None:
            raise NotFoundError("Registered device token not found for this account.")
        existing.is_active = False
        existing.last_seen_at = _utc_now()
        self._session.commit()
        self._session.refresh(existing)
        return DeviceTokenStatusResponse(
            registered=True,
            platform=existing.platform,
            is_active=existing.is_active,
            last_seen_at=existing.last_seen_at,
        )
