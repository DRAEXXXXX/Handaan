from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies import get_current_user, get_notification_service
from app.models.identity import User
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
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])

CurrentUserDep = Annotated[User, Depends(get_current_user)]
NotificationServiceDep = Annotated[
    NotificationService,
    Depends(get_notification_service),
]


@router.get("", response_model=NotificationPageRead)
def list_notifications(
    current_user: CurrentUserDep,
    service: NotificationServiceDep,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    unread_only: bool = Query(default=False),
) -> NotificationPageRead:
    return service.list_notifications(
        current_user.id,
        page=page,
        page_size=page_size,
        unread_only=unread_only,
    )


@router.get("/unread-count", response_model=UnreadCountRead)
def get_unread_count(
    current_user: CurrentUserDep,
    service: NotificationServiceDep,
) -> UnreadCountRead:
    return service.get_unread_count(current_user.id)


@router.patch("/{notification_id}/read", response_model=NotificationRead)
def mark_notification_read(
    notification_id: uuid.UUID,
    current_user: CurrentUserDep,
    service: NotificationServiceDep,
) -> NotificationRead:
    try:
        return service.mark_read(current_user.id, notification_id)
    except NotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post("/read-all", response_model=MarkAllReadResponse)
def mark_all_notifications_read(
    current_user: CurrentUserDep,
    service: NotificationServiceDep,
) -> MarkAllReadResponse:
    return service.mark_all_read(current_user.id)


@router.get("/preferences", response_model=NotificationPreferenceRead)
def get_notification_preferences(
    current_user: CurrentUserDep,
    service: NotificationServiceDep,
) -> NotificationPreferenceRead:
    return service.get_preferences(current_user.id)


@router.put("/preferences", response_model=NotificationPreferenceRead)
def update_notification_preferences(
    payload: NotificationPreferenceUpdate,
    current_user: CurrentUserDep,
    service: NotificationServiceDep,
) -> NotificationPreferenceRead:
    return service.update_preferences(current_user.id, payload)


@router.post(
    "/device-tokens",
    response_model=DeviceTokenStatusResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_device_token(
    payload: DeviceTokenRegisterRequest,
    current_user: CurrentUserDep,
    service: NotificationServiceDep,
) -> DeviceTokenStatusResponse:
    return service.register_device_token(current_user.id, payload)


@router.delete("/device-tokens", response_model=DeviceTokenStatusResponse)
def deactivate_device_token(
    payload: DeviceTokenDeactivateRequest,
    current_user: CurrentUserDep,
    service: NotificationServiceDep,
) -> DeviceTokenStatusResponse:
    try:
        return service.deactivate_device_token(current_user.id, payload)
    except NotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
