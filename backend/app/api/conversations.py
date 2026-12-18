from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies import (
    get_conversation_service,
    get_current_user,
    get_message_service,
)
from app.models.identity import User
from app.schemas.messaging import (
    ConversationCreateRequest,
    ConversationMarkReadResponse,
    ConversationPageRead,
    ConversationRead,
    MessageCreateRequest,
    MessagePageRead,
    MessageRead,
)
from app.services.errors import (
    AdminModuleError,
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from app.services.messaging_service import ConversationService, MessageService

router = APIRouter(prefix="/api/conversations", tags=["Conversations"])

CurrentUserDep = Annotated[User, Depends(get_current_user)]
ConversationServiceDep = Annotated[
    ConversationService,
    Depends(get_conversation_service),
]
MessageServiceDep = Annotated[
    MessageService,
    Depends(get_message_service),
]


def _raise_http(exc: AdminModuleError) -> HTTPException:
    if isinstance(exc, AuthorizationError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, NotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, ConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, ValidationError):
        return HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.post("", response_model=ConversationRead)
def create_or_get_conversation(
    payload: ConversationCreateRequest,
    current_user: CurrentUserDep,
    service: ConversationServiceDep,
) -> ConversationRead:
    try:
        return service.create_or_get_conversation(current_user, payload)
    except AdminModuleError as exc:
        raise _raise_http(exc) from exc


@router.get("", response_model=ConversationPageRead)
def list_conversations(
    current_user: CurrentUserDep,
    service: ConversationServiceDep,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> ConversationPageRead:
    return service.list_conversations(
        current_user,
        page=page,
        page_size=page_size,
    )


@router.get("/{conversation_id}", response_model=ConversationRead)
def get_conversation(
    conversation_id: uuid.UUID,
    current_user: CurrentUserDep,
    service: ConversationServiceDep,
) -> ConversationRead:
    try:
        return service.get_conversation(current_user, conversation_id)
    except AdminModuleError as exc:
        raise _raise_http(exc) from exc


@router.get("/{conversation_id}/messages", response_model=MessagePageRead)
def list_conversation_messages(
    conversation_id: uuid.UUID,
    current_user: CurrentUserDep,
    service: MessageServiceDep,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> MessagePageRead:
    try:
        return service.list_messages(
            current_user,
            conversation_id,
            page=page,
            page_size=page_size,
        )
    except AdminModuleError as exc:
        raise _raise_http(exc) from exc


@router.patch("/{conversation_id}/read", response_model=ConversationMarkReadResponse)
def mark_conversation_read(
    conversation_id: uuid.UUID,
    current_user: CurrentUserDep,
    service: ConversationServiceDep,
) -> ConversationMarkReadResponse:
    try:
        return service.mark_conversation_read(current_user, conversation_id)
    except AdminModuleError as exc:
        raise _raise_http(exc) from exc


@router.post(
    "/{conversation_id}/messages",
    response_model=MessageRead,
    status_code=status.HTTP_201_CREATED,
)
def send_conversation_message(
    conversation_id: uuid.UUID,
    payload: MessageCreateRequest,
    current_user: CurrentUserDep,
    service: MessageServiceDep,
) -> MessageRead:
    try:
        return service.send_message(current_user, conversation_id, payload)
    except AdminModuleError as exc:
        raise _raise_http(exc) from exc
