from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.base import NotificationType
from app.models.base.mixins import utc_now
from app.models.bookings import Booking
from app.models.communications import Conversation, Message
from app.models.identity import User
from app.models.inquiries import InquiryService, ServiceInquiry
from app.repositories.messaging_repository import (
    ConversationRepository,
    MessageRepository,
)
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
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from app.services.notification_service import (
    NotificationService,
    PushNotificationAdapter,
)


def _preview_text(body: str, limit: int = 120) -> str:
    collapsed = " ".join(body.split())
    if len(collapsed) <= limit:
        return collapsed
    return f"{collapsed[: limit - 3].rstrip()}..."


def _participant_names(conversation: Conversation) -> tuple[str, str]:
    customer_name = "Customer"
    if conversation.customer is not None:
        customer_name = (
            conversation.customer.full_name or conversation.customer.email
        )
    vendor_name = "Vendor"
    if conversation.vendor is not None:
        vendor_name = conversation.vendor.business_name
    return customer_name, vendor_name


def _require_participant(
    repo: ConversationRepository,
    current_user: User,
    conversation_id: uuid.UUID,
) -> Conversation:
    conversation = repo.get_by_id(conversation_id)
    if conversation is None:
        raise NotFoundError("Conversation not found.")

    is_customer = conversation.customer_id == current_user.id
    is_vendor = (
        current_user.vendor_profile is not None
        and current_user.vendor_profile.deleted_at is None
        and conversation.vendor_id == current_user.vendor_profile.id
    )
    if not (is_customer or is_vendor):
        raise AuthorizationError(
            "You do not have permission to access this conversation."
        )
    return conversation


class ConversationService:
    """Authoritative SQL conversation lifecycle and participant-scoped access."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._conversations = ConversationRepository(session)
        self._messages = MessageRepository(session)

    def _serialize(
        self,
        conversation: Conversation,
        current_user_id: uuid.UUID,
    ) -> ConversationRead:
        customer_name, vendor_name = _participant_names(conversation)
        last_msg = self._messages.get_last_message(conversation.id)
        unread_count = self._messages.count_unread_for_user(
            conversation.id,
            current_user_id,
        )
        return ConversationRead(
            id=conversation.id,
            customer_id=conversation.customer_id,
            customer_name=customer_name,
            vendor_id=conversation.vendor_id,
            vendor_name=vendor_name,
            booking_id=conversation.booking_id,
            inquiry_id=conversation.inquiry_id,
            subject=conversation.subject,
            last_message_at=conversation.last_message_at,
            last_message_preview=(
                _preview_text(last_msg.body) if last_msg is not None else None
            ),
            unread_count=unread_count,
            created_at=conversation.created_at,
        )

    def create_or_get_conversation(
        self,
        current_user: User,
        payload: ConversationCreateRequest,
    ) -> ConversationRead:
        if payload.booking_id is not None:
            conversation = self._create_or_get_for_booking(
                current_user,
                payload,
            )
        elif payload.inquiry_id is not None:
            conversation = self._create_or_get_for_inquiry(
                current_user,
                payload,
            )
        else:
            raise ValidationError("Either booking_id or inquiry_id is required.")
        return self._serialize(conversation, current_user.id)

    def _create_or_get_for_booking(
        self,
        current_user: User,
        payload: ConversationCreateRequest,
    ) -> Conversation:
        assert payload.booking_id is not None
        booking = self._session.scalar(
            select(Booking)
            .options(
                joinedload(Booking.vendor),
                joinedload(Booking.accepted_quotation),
            )
            .where(Booking.id == payload.booking_id)
        )
        if booking is None:
            raise NotFoundError("Booking not found.")

        is_customer = booking.customer_id == current_user.id
        is_vendor = (
            current_user.vendor_profile is not None
            and current_user.vendor_profile.deleted_at is None
            and current_user.vendor_profile.id == booking.vendor_id
        )
        if not (is_customer or is_vendor):
            raise AuthorizationError(
                "You do not have permission to message participants of this booking."
            )

        if payload.vendor_id is not None and payload.vendor_id != booking.vendor_id:
            raise ValidationError("vendor_id does not match this booking.")
        if payload.inquiry_id is not None:
            linked_inquiry_id = (
                booking.accepted_quotation.inquiry_id
                if booking.accepted_quotation is not None
                else None
            )
            if linked_inquiry_id != payload.inquiry_id:
                raise ValidationError("inquiry_id does not match this booking.")

        existing = self._conversations.get_by_booking_id(booking.id)
        if existing is not None:
            return existing

        try:
            created = self._conversations.create(
                customer_id=booking.customer_id,
                vendor_id=booking.vendor_id,
                booking_id=booking.id,
                inquiry_id=None,
                subject=payload.subject or f"Booking {booking.booking_reference}",
            )
            self._session.commit()
            loaded = self._conversations.get_by_id(created.id)
            return loaded or created
        except IntegrityError:
            self._session.rollback()
            existing_after_race = self._conversations.get_by_booking_id(booking.id)
            if existing_after_race is not None:
                return existing_after_race
            raise

    def _create_or_get_for_inquiry(
        self,
        current_user: User,
        payload: ConversationCreateRequest,
    ) -> Conversation:
        assert payload.inquiry_id is not None
        inquiry = self._session.scalar(
            select(ServiceInquiry)
            .options(
                joinedload(ServiceInquiry.requested_services).joinedload(
                    InquiryService.service
                ),
                joinedload(ServiceInquiry.quotations),
            )
            .where(ServiceInquiry.id == payload.inquiry_id)
        )
        if inquiry is None:
            raise NotFoundError("Inquiry not found.")

        linked_vendor_ids = {
            item.service.vendor_id
            for item in inquiry.requested_services
            if item.service is not None
        } | {quotation.vendor_id for quotation in inquiry.quotations}

        is_customer = inquiry.customer_id == current_user.id
        vendor_profile = current_user.vendor_profile
        is_eligible_vendor = (
            vendor_profile is not None
            and vendor_profile.deleted_at is None
            and vendor_profile.is_active
            and vendor_profile.id in linked_vendor_ids
        )

        if not (is_customer or is_eligible_vendor):
            raise AuthorizationError(
                "You do not have permission to message participants of this inquiry."
            )

        if is_customer:
            if payload.vendor_id is not None:
                if payload.vendor_id not in linked_vendor_ids:
                    raise AuthorizationError(
                        "The selected vendor is not associated with this inquiry."
                    )
                target_vendor_id = payload.vendor_id
            elif len(linked_vendor_ids) == 1:
                target_vendor_id = next(iter(linked_vendor_ids))
            else:
                raise ValidationError(
                    "vendor_id is required to start a conversation for this inquiry."
                )
        else:
            assert vendor_profile is not None
            if payload.vendor_id is not None and payload.vendor_id != vendor_profile.id:
                raise AuthorizationError(
                    "Vendors cannot start conversations on behalf of another vendor."
                )
            target_vendor_id = vendor_profile.id

        existing = self._conversations.get_by_inquiry_id(inquiry.id)
        if existing is not None:
            if existing.customer_id != inquiry.customer_id or (
                not is_customer and existing.vendor_id != target_vendor_id
            ):
                raise ConflictError(
                    "A conversation already exists for this inquiry."
                )
            if payload.vendor_id is not None and existing.vendor_id != target_vendor_id:
                raise ConflictError(
                    "A conversation already exists for this inquiry with another vendor."
                )
            return existing

        try:
            created = self._conversations.create(
                customer_id=inquiry.customer_id,
                vendor_id=target_vendor_id,
                inquiry_id=inquiry.id,
                booking_id=None,
                subject=payload.subject
                or f"{inquiry.event_type.value.replace('_', ' ').title()} Inquiry",
            )
            self._session.commit()
            loaded = self._conversations.get_by_id(created.id)
            return loaded or created
        except IntegrityError:
            self._session.rollback()
            existing_after_race = self._conversations.get_by_inquiry_id(inquiry.id)
            if existing_after_race is not None:
                if (
                    existing_after_race.customer_id == current_user.id
                    or (
                        vendor_profile is not None
                        and existing_after_race.vendor_id == vendor_profile.id
                    )
                ):
                    return existing_after_race
                raise ConflictError("A conversation already exists for this inquiry.")
            raise

    def list_conversations(
        self,
        current_user: User,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> ConversationPageRead:
        vendor_id = (
            current_user.vendor_profile.id
            if current_user.vendor_profile is not None
            and current_user.vendor_profile.deleted_at is None
            else None
        )
        rows, total = self._conversations.list_for_user(
            current_user.id,
            vendor_id=vendor_id,
            page=page,
            page_size=page_size,
        )
        items = [self._serialize(row, current_user.id) for row in rows]
        return ConversationPageRead(
            items=items,
            page=page,
            page_size=page_size,
            total=total,
            has_more=(page * page_size) < total,
        )

    def get_conversation(
        self,
        current_user: User,
        conversation_id: uuid.UUID,
    ) -> ConversationRead:
        conversation = _require_participant(
            self._conversations,
            current_user,
            conversation_id,
        )
        return self._serialize(conversation, current_user.id)

    def mark_conversation_read(
        self,
        current_user: User,
        conversation_id: uuid.UUID,
    ) -> ConversationMarkReadResponse:
        conversation = _require_participant(
            self._conversations,
            current_user,
            conversation_id,
        )
        updated_count = self._messages.mark_incoming_read(
            conversation.id,
            current_user.id,
        )
        self._session.commit()
        return ConversationMarkReadResponse(
            conversation_id=conversation.id,
            updated_count=updated_count,
        )


class MessageService:
    """Authoritative SQL messaging with transactional NEW_MESSAGE notifications."""

    def __init__(
        self,
        session: Session,
        *,
        push_adapter: PushNotificationAdapter | None = None,
    ) -> None:
        self._session = session
        self._conversations = ConversationRepository(session)
        self._messages = MessageRepository(session)
        self._notifications = NotificationService(session, push_adapter=push_adapter)

    @staticmethod
    def _serialize_message(
        message: Message,
        conversation: Conversation,
    ) -> MessageRead:
        vendor_user_id = (
            conversation.vendor.user_id if conversation.vendor is not None else None
        )
        is_vendor_sender = (
            vendor_user_id is not None and message.sender_user_id == vendor_user_id
        )
        if is_vendor_sender and conversation.vendor is not None:
            sender_name = conversation.vendor.business_name
            sender_role = "vendor"
        elif message.sender is not None:
            sender_name = message.sender.full_name or message.sender.email
            sender_role = "customer"
        else:
            sender_name = "Participant"
            sender_role = "customer"

        return MessageRead(
            id=message.id,
            conversation_id=message.conversation_id,
            sender_user_id=message.sender_user_id,
            sender_name=sender_name,
            sender_role=sender_role,
            body=message.body,
            is_read=message.is_read,
            sent_at=message.sent_at,
        )

    def list_messages(
        self,
        current_user: User,
        conversation_id: uuid.UUID,
        *,
        page: int = 1,
        page_size: int = 50,
    ) -> MessagePageRead:
        conversation = _require_participant(
            self._conversations,
            current_user,
            conversation_id,
        )
        rows, total = self._messages.list_for_conversation(
            conversation.id,
            page=page,
            page_size=page_size,
        )
        items = [self._serialize_message(row, conversation) for row in rows]
        return MessagePageRead(
            items=items,
            page=page,
            page_size=page_size,
            total=total,
            has_more=(page * page_size) < total,
        )

    def send_message(
        self,
        current_user: User,
        conversation_id: uuid.UUID,
        payload: MessageCreateRequest,
    ) -> MessageRead:
        conversation = _require_participant(
            self._conversations,
            current_user,
            conversation_id,
        )
        now = utc_now()
        message = self._messages.create(
            conversation_id=conversation.id,
            sender_user_id=current_user.id,
            body=payload.body,
            sent_at=now,
        )
        conversation.last_message_at = now

        vendor_user_id = (
            conversation.vendor.user_id if conversation.vendor is not None else None
        )
        if current_user.id == conversation.customer_id:
            recipient_user_id = vendor_user_id
            sender_label = current_user.full_name or current_user.email
        else:
            recipient_user_id = conversation.customer_id
            sender_label = (
                conversation.vendor.business_name
                if conversation.vendor is not None
                else (current_user.full_name or current_user.email)
            )

        pending_notifications = []
        if recipient_user_id is not None and recipient_user_id != current_user.id:
            notification = self._notifications.create_in_transaction(
                user_id=recipient_user_id,
                notification_type=NotificationType.NEW_MESSAGE,
                title=f"New message from {sender_label}",
                body=_preview_text(payload.body, limit=140),
                reference_entity="message",
                reference_id=str(message.id),
            )
            if notification is not None:
                pending_notifications.append(notification)

        self._session.commit()
        self._session.refresh(message)
        if pending_notifications:
            self._notifications.dispatch_push_for_notifications(
                pending_notifications
            )

        return self._serialize_message(message, conversation)
