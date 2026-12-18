from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.base import ComplaintStatus, TicketPriority, TicketStatus
from app.models.bookings import Booking
from app.models.communications import Complaint, Rating, Review, SupportTicket
from app.models.vendors import VendorProfile


class ReviewRepository:
    """Data access layer for customer reviews and vendor rating summaries."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, review_id: uuid.UUID) -> Review | None:
        stmt = (
            select(Review)
            .options(
                joinedload(Review.booking).joinedload(Booking.service),
                joinedload(Review.customer),
                joinedload(Review.vendor).joinedload(VendorProfile.user),
            )
            .where(Review.id == review_id)
        )
        return self._session.scalar(stmt)

    def get_by_booking_and_customer(
        self,
        booking_id: uuid.UUID,
        customer_id: uuid.UUID,
    ) -> Review | None:
        stmt = select(Review).where(
            Review.booking_id == booking_id,
            Review.customer_id == customer_id,
        )
        return self._session.scalar(stmt)

    def get_rating_summary(self, vendor_id: uuid.UUID) -> Rating | None:
        return self._session.scalar(
            select(Rating).where(Rating.vendor_id == vendor_id)
        )

    def list_for_customer(
        self,
        customer_id: uuid.UUID,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Review], int]:
        total = int(
            self._session.scalar(
                select(func.count(Review.id)).where(
                    Review.customer_id == customer_id
                )
            )
            or 0
        )
        stmt = (
            select(Review)
            .options(
                joinedload(Review.booking).joinedload(Booking.service),
                joinedload(Review.customer),
                joinedload(Review.vendor).joinedload(VendorProfile.user),
            )
            .where(Review.customer_id == customer_id)
            .order_by(Review.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self._session.scalars(stmt).all()), total

    def list_for_vendor(
        self,
        vendor_id: uuid.UUID,
        *,
        published_only: bool = True,
        service_id: uuid.UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Review], int]:
        filters = [Review.vendor_id == vendor_id]
        if published_only:
            filters.append(Review.is_published.is_(True))
        if service_id is not None:
            filters.append(Review.booking.has(Booking.service_id == service_id))

        total = int(
            self._session.scalar(select(func.count(Review.id)).where(*filters))
            or 0
        )
        stmt = (
            select(Review)
            .options(
                joinedload(Review.booking).joinedload(Booking.service),
                joinedload(Review.customer),
                joinedload(Review.vendor).joinedload(VendorProfile.user),
            )
            .where(*filters)
            .order_by(Review.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self._session.scalars(stmt).all()), total

    def create(
        self,
        *,
        booking_id: uuid.UUID,
        customer_id: uuid.UUID,
        vendor_id: uuid.UUID,
        rating_score: int,
        title: str | None,
        comment: str,
    ) -> Review:
        review = Review(
            booking_id=booking_id,
            customer_id=customer_id,
            vendor_id=vendor_id,
            rating_score=rating_score,
            title=title,
            comment=comment,
            is_published=True,
        )
        self._session.add(review)
        self._session.flush()
        return review


class SupportRepository:
    """Data access layer for user-scoped support tickets and complaints."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_ticket_by_id(self, ticket_id: uuid.UUID) -> SupportTicket | None:
        return self._session.scalar(
            select(SupportTicket).where(SupportTicket.id == ticket_id)
        )

    def list_tickets_for_user(
        self,
        user_id: uuid.UUID,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[SupportTicket], int]:
        total = int(
            self._session.scalar(
                select(func.count(SupportTicket.id)).where(
                    SupportTicket.user_id == user_id
                )
            )
            or 0
        )
        stmt = (
            select(SupportTicket)
            .where(SupportTicket.user_id == user_id)
            .order_by(SupportTicket.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self._session.scalars(stmt).all()), total

    def create_ticket(
        self,
        *,
        ticket_reference: str,
        user_id: uuid.UUID,
        subject: str,
        description: str,
        priority: TicketPriority,
    ) -> SupportTicket:
        ticket = SupportTicket(
            ticket_reference=ticket_reference,
            user_id=user_id,
            subject=subject,
            description=description,
            priority=priority,
            status=TicketStatus.OPEN,
        )
        self._session.add(ticket)
        self._session.flush()
        return ticket

    def get_complaint_by_id(self, complaint_id: uuid.UUID) -> Complaint | None:
        return self._session.scalar(
            select(Complaint)
            .options(joinedload(Complaint.booking))
            .where(Complaint.id == complaint_id)
        )

    def list_complaints_for_user(
        self,
        user_id: uuid.UUID,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Complaint], int]:
        total = int(
            self._session.scalar(
                select(func.count(Complaint.id)).where(
                    Complaint.complainant_id == user_id
                )
            )
            or 0
        )
        stmt = (
            select(Complaint)
            .options(joinedload(Complaint.booking))
            .where(Complaint.complainant_id == user_id)
            .order_by(Complaint.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self._session.scalars(stmt).all()), total

    def create_complaint(
        self,
        *,
        complainant_id: uuid.UUID,
        booking_id: uuid.UUID | None,
        against_user_id: uuid.UUID | None,
        subject: str,
        description: str,
    ) -> Complaint:
        complaint = Complaint(
            complainant_id=complainant_id,
            booking_id=booking_id,
            against_user_id=against_user_id,
            subject=subject,
            description=description,
            status=ComplaintStatus.SUBMITTED,
        )
        self._session.add(complaint)
        self._session.flush()
        return complaint
