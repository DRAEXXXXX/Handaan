from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.base import BookingStatus, NotificationType
from app.models.base.mixins import utc_now
from app.models.bookings import Booking
from app.models.communications import Complaint, Rating, Review, SupportTicket
from app.models.identity import User
from app.models.vendors import VendorProfile
from app.repositories.reviews_support_repository import (
    ReviewRepository,
    SupportRepository,
)
from app.schemas.reviews_support import (
    ComplaintCreateRequest,
    ComplaintPageRead,
    ComplaintRead,
    PublicVendorReviewsPageRead,
    RatingSummaryRead,
    ReviewCreateRequest,
    ReviewPageRead,
    ReviewRead,
    SupportTicketCreateRequest,
    SupportTicketPageRead,
    SupportTicketRead,
    VendorReviewResponseRequest,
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
from app.services.rating_aggregation_service import RatingAggregationService


class ReviewService:
    """Authoritative SQL review submission, vendor responses, and public rating feeds."""

    def __init__(
        self,
        session: Session,
        *,
        push_adapter: PushNotificationAdapter | None = None,
    ) -> None:
        self._session = session
        self._reviews = ReviewRepository(session)
        self._ratings = RatingAggregationService(session)
        self._notifications = NotificationService(session, push_adapter=push_adapter)

    @staticmethod
    def _serialize_review(review: Review) -> ReviewRead:
        customer_name = "Customer"
        if review.customer is not None:
            customer_name = review.customer.full_name or review.customer.email
        vendor_name = review.vendor.business_name if review.vendor else "Vendor"
        booking_reference = (
            review.booking.booking_reference if review.booking else ""
        )
        service_id = review.booking.service_id if review.booking else None
        service_name = (
            review.booking.service.name
            if review.booking is not None and review.booking.service is not None
            else None
        )
        return ReviewRead(
            id=review.id,
            booking_id=review.booking_id,
            booking_reference=booking_reference,
            service_id=service_id,
            service_name=service_name,
            customer_id=review.customer_id,
            customer_name=customer_name,
            vendor_id=review.vendor_id,
            vendor_name=vendor_name,
            rating_score=review.rating_score,
            title=review.title,
            comment=review.comment,
            is_published=review.is_published,
            vendor_response=review.vendor_response,
            vendor_responded_at=review.vendor_responded_at,
            created_at=review.created_at,
        )

    @staticmethod
    def _serialize_rating_summary(
        vendor_id: uuid.UUID,
        rating: Rating | None,
    ) -> RatingSummaryRead:
        if rating is None:
            return RatingSummaryRead(
                vendor_id=vendor_id,
                average_score=Decimal("0.00"),
                total_reviews=0,
            )
        return RatingSummaryRead(
            vendor_id=vendor_id,
            average_score=rating.average_score,
            total_reviews=rating.total_reviews,
            five_star_count=rating.five_star_count,
            four_star_count=rating.four_star_count,
            three_star_count=rating.three_star_count,
            two_star_count=rating.two_star_count,
            one_star_count=rating.one_star_count,
        )

    def submit_review(
        self,
        customer: User,
        booking_id: uuid.UUID,
        payload: ReviewCreateRequest,
    ) -> ReviewRead:
        booking = self._session.scalar(
            select(Booking)
            .options(joinedload(Booking.vendor), joinedload(Booking.service))
            .where(Booking.id == booking_id)
        )
        if booking is None:
            raise NotFoundError("Booking not found.")
        if booking.customer_id != customer.id:
            raise AuthorizationError(
                "You can only submit a review for your own booking."
            )
        if booking.booking_status != BookingStatus.COMPLETED:
            raise ValidationError(
                "Reviews can only be submitted for completed bookings."
            )

        existing = self._reviews.get_by_booking_and_customer(
            booking.id,
            customer.id,
        )
        if existing is not None:
            raise ConflictError(
                "You have already submitted a review for this booking."
            )

        try:
            created = self._reviews.create(
                booking_id=booking.id,
                customer_id=customer.id,
                vendor_id=booking.vendor_id,
                rating_score=payload.rating_score,
                title=payload.title,
                comment=payload.comment,
            )
            self._ratings.recalculate_vendor_rating(booking.vendor_id)
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError(
                "A review already exists for this booking."
            ) from exc

        pending_notifications = []
        vendor_user_id = booking.vendor.user_id if booking.vendor else None
        if vendor_user_id is not None and vendor_user_id != customer.id:
            reviewer_label = customer.full_name or customer.email
            notification = self._notifications.create_in_transaction(
                user_id=vendor_user_id,
                notification_type=NotificationType.REVIEW_RECEIVED,
                title=f"New {payload.rating_score}-star review received",
                body=f"{reviewer_label} reviewed {booking.booking_reference}.",
                reference_entity="review",
                reference_id=str(created.id),
            )
            if notification is not None:
                pending_notifications.append(notification)

        self._session.commit()
        if pending_notifications:
            self._notifications.dispatch_push_for_notifications(
                pending_notifications
            )

        loaded = self._reviews.get_by_id(created.id)
        assert loaded is not None
        return self._serialize_review(loaded)

    def list_my_reviews(
        self,
        customer: User,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> ReviewPageRead:
        rows, total = self._reviews.list_for_customer(
            customer.id,
            page=page,
            page_size=page_size,
        )
        return ReviewPageRead(
            items=[self._serialize_review(row) for row in rows],
            page=page,
            page_size=page_size,
            total=total,
            has_more=(page * page_size) < total,
        )

    def get_review(
        self,
        current_user: User,
        review_id: uuid.UUID,
    ) -> ReviewRead:
        review = self._reviews.get_by_id(review_id)
        if review is None:
            raise NotFoundError("Review not found.")

        is_owner = review.customer_id == current_user.id
        is_vendor = (
            current_user.vendor_profile is not None
            and current_user.vendor_profile.deleted_at is None
            and review.vendor_id == current_user.vendor_profile.id
        )
        if not review.is_published and not (is_owner or is_vendor):
            raise AuthorizationError(
                "You do not have permission to view this review."
            )
        return self._serialize_review(review)

    def list_public_vendor_reviews(
        self,
        vendor_id: uuid.UUID,
        *,
        service_id: uuid.UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PublicVendorReviewsPageRead:
        vendor = self._session.scalar(
            select(VendorProfile).where(
                VendorProfile.id == vendor_id,
                VendorProfile.is_active.is_(True),
                VendorProfile.deleted_at.is_(None),
            )
        )
        if vendor is None:
            raise NotFoundError("Vendor profile not found.")

        rating = self._reviews.get_rating_summary(vendor.id)
        rows, total = self._reviews.list_for_vendor(
            vendor.id,
            published_only=True,
            service_id=service_id,
            page=page,
            page_size=page_size,
        )
        return PublicVendorReviewsPageRead(
            rating_summary=self._serialize_rating_summary(vendor.id, rating),
            items=[self._serialize_review(row) for row in rows],
            page=page,
            page_size=page_size,
            total=total,
            has_more=(page * page_size) < total,
        )

    def list_vendor_reviews(
        self,
        vendor: VendorProfile,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> PublicVendorReviewsPageRead:
        rating = self._reviews.get_rating_summary(vendor.id)
        rows, total = self._reviews.list_for_vendor(
            vendor.id,
            published_only=True,
            page=page,
            page_size=page_size,
        )
        return PublicVendorReviewsPageRead(
            rating_summary=self._serialize_rating_summary(vendor.id, rating),
            items=[self._serialize_review(row) for row in rows],
            page=page,
            page_size=page_size,
            total=total,
            has_more=(page * page_size) < total,
        )

    def submit_vendor_response(
        self,
        vendor_user: User,
        vendor: VendorProfile,
        review_id: uuid.UUID,
        payload: VendorReviewResponseRequest,
    ) -> ReviewRead:
        review = self._reviews.get_by_id(review_id)
        if review is None:
            raise NotFoundError("Review not found.")
        if review.vendor_id != vendor.id:
            raise AuthorizationError(
                "You can only respond to reviews on your own vendor profile."
            )
        if not review.is_published:
            raise ValidationError(
                "Cannot respond to an unpublished or hidden review."
            )
        if review.vendor_response is not None:
            raise ConflictError(
                "A vendor response has already been submitted for this review."
            )

        review.vendor_response = payload.response
        review.vendor_responded_at = utc_now()

        pending_notifications = []
        if review.customer_id != vendor_user.id:
            notification = self._notifications.create_in_transaction(
                user_id=review.customer_id,
                notification_type=NotificationType.VENDOR_UPDATE,
                title=f"{vendor.business_name} replied to your review",
                body=payload.response[:140],
                reference_entity="review",
                reference_id=str(review.id),
            )
            if notification is not None:
                pending_notifications.append(notification)

        self._session.commit()
        if pending_notifications:
            self._notifications.dispatch_push_for_notifications(
                pending_notifications
            )

        refreshed = self._reviews.get_by_id(review.id)
        assert refreshed is not None
        return self._serialize_review(refreshed)


class SupportService:
    """Authoritative SQL user support ticket and complaint filing workflows."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._repo = SupportRepository(session)

    @staticmethod
    def _serialize_ticket(ticket: SupportTicket) -> SupportTicketRead:
        return SupportTicketRead(
            id=ticket.id,
            ticket_reference=ticket.ticket_reference,
            user_id=ticket.user_id,
            subject=ticket.subject,
            description=ticket.description,
            priority=ticket.priority,
            status=ticket.status,
            resolution_notes=ticket.resolution_notes,
            resolved_at=ticket.resolved_at,
            created_at=ticket.created_at,
        )

    @staticmethod
    def _serialize_complaint(complaint: Complaint) -> ComplaintRead:
        return ComplaintRead(
            id=complaint.id,
            booking_id=complaint.booking_id,
            booking_reference=(
                complaint.booking.booking_reference
                if complaint.booking is not None
                else None
            ),
            complainant_id=complaint.complainant_id,
            against_user_id=complaint.against_user_id,
            subject=complaint.subject,
            description=complaint.description,
            status=complaint.status,
            resolution_notes=complaint.resolution_notes,
            escalated_for_refund=complaint.escalated_for_refund,
            resolved_at=complaint.resolved_at,
            created_at=complaint.created_at,
        )

    def submit_ticket(
        self,
        current_user: User,
        payload: SupportTicketCreateRequest,
    ) -> SupportTicketRead:
        ticket_ref = f"TKT-{uuid.uuid4().hex[:10].upper()}"
        ticket = self._repo.create_ticket(
            ticket_reference=ticket_ref,
            user_id=current_user.id,
            subject=payload.subject,
            description=payload.description,
            priority=payload.priority,
        )
        self._session.commit()
        self._session.refresh(ticket)
        return self._serialize_ticket(ticket)

    def list_my_tickets(
        self,
        current_user: User,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> SupportTicketPageRead:
        rows, total = self._repo.list_tickets_for_user(
            current_user.id,
            page=page,
            page_size=page_size,
        )
        return SupportTicketPageRead(
            items=[self._serialize_ticket(row) for row in rows],
            page=page,
            page_size=page_size,
            total=total,
            has_more=(page * page_size) < total,
        )

    def get_my_ticket(
        self,
        current_user: User,
        ticket_id: uuid.UUID,
    ) -> SupportTicketRead:
        ticket = self._repo.get_ticket_by_id(ticket_id)
        if ticket is None:
            raise NotFoundError("Support ticket not found.")
        if ticket.user_id != current_user.id:
            raise AuthorizationError(
                "You do not have permission to access this support ticket."
            )
        return self._serialize_ticket(ticket)

    def submit_complaint(
        self,
        current_user: User,
        payload: ComplaintCreateRequest,
    ) -> ComplaintRead:
        against_user_id: uuid.UUID | None = None
        if payload.booking_id is not None:
            booking = self._session.scalar(
                select(Booking)
                .options(joinedload(Booking.vendor))
                .where(Booking.id == payload.booking_id)
            )
            if booking is None:
                raise NotFoundError("Booking not found.")
            is_customer = booking.customer_id == current_user.id
            is_vendor = (
                current_user.vendor_profile is not None
                and current_user.vendor_profile.deleted_at is None
                and booking.vendor_id == current_user.vendor_profile.id
            )
            if not (is_customer or is_vendor):
                raise AuthorizationError(
                    "You can only file complaints for bookings you participate in."
                )

            derived_against = (
                booking.vendor.user_id
                if is_customer and booking.vendor is not None
                else booking.customer_id
            )
            if (
                payload.against_user_id is not None
                and payload.against_user_id != derived_against
            ):
                raise ValidationError(
                    "against_user_id does not match the booking counterpart."
                )
            against_user_id = derived_against
        elif payload.against_user_id is not None:
            raise ValidationError(
                "booking_id is required when filing a complaint against another user."
            )

        complaint = self._repo.create_complaint(
            complainant_id=current_user.id,
            booking_id=payload.booking_id,
            against_user_id=against_user_id,
            subject=payload.subject,
            description=payload.description,
        )
        self._session.commit()
        loaded = self._repo.get_complaint_by_id(complaint.id)
        assert loaded is not None
        return self._serialize_complaint(loaded)

    def list_my_complaints(
        self,
        current_user: User,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> ComplaintPageRead:
        rows, total = self._repo.list_complaints_for_user(
            current_user.id,
            page=page,
            page_size=page_size,
        )
        return ComplaintPageRead(
            items=[self._serialize_complaint(row) for row in rows],
            page=page,
            page_size=page_size,
            total=total,
            has_more=(page * page_size) < total,
        )

    def get_my_complaint(
        self,
        current_user: User,
        complaint_id: uuid.UUID,
    ) -> ComplaintRead:
        complaint = self._repo.get_complaint_by_id(complaint_id)
        if complaint is None:
            raise NotFoundError("Complaint not found.")
        if complaint.complainant_id != current_user.id:
            raise AuthorizationError(
                "You do not have permission to access this complaint."
            )
        return self._serialize_complaint(complaint)
