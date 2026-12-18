from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Protocol

import firebase_admin
from firebase_admin import messaging

from app.services.firebase_identity_service import FirebaseIdentityService

logger = logging.getLogger("handaan.push_notifications")


@dataclass(frozen=True)
class PushDeliveryResult:
    """Sanitized summary of an FCM push attempt (never includes raw tokens)."""

    attempted_count: int
    sent_count: int
    failed_count: int
    invalid_tokens: tuple[str, ...] = ()


class PushNotificationAdapter(Protocol):
    """Injectable transport contract for Firebase Cloud Messaging push delivery."""

    def send_to_tokens(
        self,
        tokens: list[str],
        *,
        title: str,
        body: str,
        data: dict[str, str] | None = None,
    ) -> PushDeliveryResult:
        """Send a push payload to active device tokens."""


class FirebaseMessagingAdapter:
    """Production/staging FCM adapter backed by `firebase_admin.messaging`."""

    def __init__(
        self,
        *,
        identity_service: FirebaseIdentityService | None = None,
    ) -> None:
        self._identity = identity_service or FirebaseIdentityService()

    def send_to_tokens(
        self,
        tokens: list[str],
        *,
        title: str,
        body: str,
        data: dict[str, str] | None = None,
    ) -> PushDeliveryResult:
        if not tokens:
            return PushDeliveryResult(attempted_count=0, sent_count=0, failed_count=0)

        try:
            if not firebase_admin._apps:
                self._identity.ensure_initialized()
        except Exception:
            logger.warning(
                "FCM push skipped: Firebase Admin SDK is not configured or unavailable."
            )
            return PushDeliveryResult(
                attempted_count=len(tokens),
                sent_count=0,
                failed_count=len(tokens),
            )

        sent_count = 0
        failed_count = 0
        invalid_tokens: list[str] = []
        payload_data = {k: str(v) for k, v in (data or {}).items()}

        for token in tokens:
            msg = messaging.Message(
                token=token,
                notification=messaging.Notification(title=title, body=body),
                data=payload_data,
            )
            try:
                messaging.send(msg)
                sent_count += 1
            except messaging.UnregisteredError:
                failed_count += 1
                invalid_tokens.append(token)
            except Exception as exc:
                failed_count += 1
                err_name = type(exc).__name__.lower()
                err_text = str(exc).lower()
                if "unregistered" in err_name or "invalid-registration-token" in err_text:
                    invalid_tokens.append(token)
                else:
                    logger.warning(
                        "FCM push delivery failed with %s.",
                        type(exc).__name__,
                    )

        return PushDeliveryResult(
            attempted_count=len(tokens),
            sent_count=sent_count,
            failed_count=failed_count,
            invalid_tokens=tuple(invalid_tokens),
        )
