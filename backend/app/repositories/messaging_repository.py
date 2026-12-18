from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.models.communications import Conversation, Message
from app.models.vendors import VendorProfile


class ConversationRepository:
    """Data access layer for customer-vendor conversations."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, conversation_id: uuid.UUID) -> Conversation | None:
        stmt = (
            select(Conversation)
            .options(
                joinedload(Conversation.customer),
                joinedload(Conversation.vendor).joinedload(VendorProfile.user),
            )
            .where(Conversation.id == conversation_id)
        )
        return self._session.scalar(stmt)

    def get_by_booking_id(self, booking_id: uuid.UUID) -> Conversation | None:
        stmt = (
            select(Conversation)
            .options(
                joinedload(Conversation.customer),
                joinedload(Conversation.vendor).joinedload(VendorProfile.user),
            )
            .where(Conversation.booking_id == booking_id)
        )
        return self._session.scalar(stmt)

    def get_by_inquiry_id(self, inquiry_id: uuid.UUID) -> Conversation | None:
        stmt = (
            select(Conversation)
            .options(
                joinedload(Conversation.customer),
                joinedload(Conversation.vendor).joinedload(VendorProfile.user),
            )
            .where(Conversation.inquiry_id == inquiry_id)
        )
        return self._session.scalar(stmt)

    def list_for_user(
        self,
        user_id: uuid.UUID,
        *,
        vendor_id: uuid.UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Conversation], int]:
        if vendor_id is not None:
            ownership_filter = or_(
                Conversation.customer_id == user_id,
                Conversation.vendor_id == vendor_id,
            )
        else:
            ownership_filter = Conversation.customer_id == user_id

        total = int(
            self._session.scalar(
                select(func.count(Conversation.id)).where(ownership_filter)
            )
            or 0
        )
        stmt = (
            select(Conversation)
            .options(
                joinedload(Conversation.customer),
                joinedload(Conversation.vendor).joinedload(VendorProfile.user),
            )
            .where(ownership_filter)
            .order_by(
                Conversation.last_message_at.desc().nulls_last(),
                Conversation.created_at.desc(),
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self._session.scalars(stmt).unique().all()), total

    def create(
        self,
        *,
        customer_id: uuid.UUID,
        vendor_id: uuid.UUID,
        inquiry_id: uuid.UUID | None = None,
        booking_id: uuid.UUID | None = None,
        subject: str | None = None,
    ) -> Conversation:
        conversation = Conversation(
            customer_id=customer_id,
            vendor_id=vendor_id,
            inquiry_id=inquiry_id,
            booking_id=booking_id,
            subject=subject,
        )
        self._session.add(conversation)
        self._session.flush()
        return conversation


class MessageRepository:
    """Data access layer for conversation messages."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_for_conversation(
        self,
        conversation_id: uuid.UUID,
        *,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[Message], int]:
        total = int(
            self._session.scalar(
                select(func.count(Message.id)).where(
                    Message.conversation_id == conversation_id
                )
            )
            or 0
        )
        stmt = (
            select(Message)
            .options(joinedload(Message.sender))
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.sent_at.desc(), Message.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        # Return messages within the page in chronological order (oldest -> newest).
        items = list(self._session.scalars(stmt).all())
        items.reverse()
        return items, total

    def count_unread_for_user(
        self,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> int:
        return int(
            self._session.scalar(
                select(func.count(Message.id)).where(
                    Message.conversation_id == conversation_id,
                    Message.sender_user_id != user_id,
                    Message.is_read.is_(False),
                )
            )
            or 0
        )

    def get_last_message(self, conversation_id: uuid.UUID) -> Message | None:
        stmt = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.sent_at.desc(), Message.created_at.desc())
            .limit(1)
        )
        return self._session.scalar(stmt)

    def mark_incoming_read(
        self,
        conversation_id: uuid.UUID,
        reader_user_id: uuid.UUID,
    ) -> int:
        result = self._session.execute(
            update(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.sender_user_id != reader_user_id,
                Message.is_read.is_(False),
            )
            .values(is_read=True)
        )
        self._session.flush()
        return int(result.rowcount or 0)

    def create(
        self,
        *,
        conversation_id: uuid.UUID,
        sender_user_id: uuid.UUID,
        body: str,
        sent_at: datetime,
    ) -> Message:
        message = Message(
            conversation_id=conversation_id,
            sender_user_id=sender_user_id,
            body=body,
            is_read=False,
            sent_at=sent_at,
        )
        self._session.add(message)
        self._session.flush()
        return message
