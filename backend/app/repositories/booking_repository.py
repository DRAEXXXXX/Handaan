import uuid
from datetime import date

from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from app.models.base import BookingStatus
from app.models.bookings import Booking
from app.models.events import Event
from app.models.inquiries import InquiryService, Quotation, ServiceInquiry
from app.repositories.base import BaseRepository

ACTIVE_HOLDING_BOOKING_STATUSES = (
    BookingStatus.PENDING_CONFIRMATION,
    BookingStatus.AWAITING_PAYMENT,
    BookingStatus.CONFIRMED,
    BookingStatus.IN_PROGRESS,
)


class BookingRepository(BaseRepository[Booking]):
    """Repository for customer/vendor events, inquiries, quotations, and bookings."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, Booking)

    def get_event_by_id(self, event_id: uuid.UUID) -> Event | None:
        stmt = (
            select(Event)
            .options(selectinload(Event.location))
            .where(Event.id == event_id, Event.deleted_at.is_(None))
        )
        return self._session.scalar(stmt)

    def list_customer_events(self, customer_id: uuid.UUID) -> list[Event]:
        stmt = (
            select(Event)
            .options(selectinload(Event.location))
            .where(Event.owner_id == customer_id, Event.deleted_at.is_(None))
            .order_by(desc(Event.event_date), desc(Event.created_at))
        )
        return list(self._session.scalars(stmt).all())

    def get_inquiry_detail(self, inquiry_id: uuid.UUID) -> ServiceInquiry | None:
        stmt = (
            select(ServiceInquiry)
            .options(
                selectinload(ServiceInquiry.customer),
                selectinload(ServiceInquiry.event),
                selectinload(ServiceInquiry.requested_services).selectinload(
                    InquiryService.service
                ),
                selectinload(ServiceInquiry.quotations).selectinload(Quotation.items),
                selectinload(ServiceInquiry.quotations).selectinload(Quotation.vendor),
                selectinload(ServiceInquiry.quotations).selectinload(Quotation.booking),
            )
            .where(ServiceInquiry.id == inquiry_id)
        )
        return self._session.scalar(stmt)

    def list_customer_inquiries(self, customer_id: uuid.UUID) -> list[ServiceInquiry]:
        stmt = (
            select(ServiceInquiry)
            .options(
                selectinload(ServiceInquiry.event),
                selectinload(ServiceInquiry.requested_services).selectinload(
                    InquiryService.service
                ),
                selectinload(ServiceInquiry.quotations).selectinload(Quotation.items),
                selectinload(ServiceInquiry.quotations).selectinload(Quotation.vendor),
                selectinload(ServiceInquiry.quotations).selectinload(Quotation.booking),
            )
            .where(ServiceInquiry.customer_id == customer_id)
            .order_by(desc(ServiceInquiry.created_at))
        )
        return list(self._session.scalars(stmt).all())

    def list_vendor_inquiries(self, vendor_id: uuid.UUID) -> list[ServiceInquiry]:
        stmt = (
            select(ServiceInquiry)
            .options(
                selectinload(ServiceInquiry.customer),
                selectinload(ServiceInquiry.event),
                selectinload(ServiceInquiry.requested_services).selectinload(
                    InquiryService.service
                ),
                selectinload(ServiceInquiry.quotations).selectinload(Quotation.items),
                selectinload(ServiceInquiry.quotations).selectinload(Quotation.vendor),
                selectinload(ServiceInquiry.quotations).selectinload(Quotation.booking),
            )
            .where(
                ServiceInquiry.id.in_(
                    select(InquiryService.inquiry_id)
                    .join(
                        InquiryService.service,
                    )
                    .where(InquiryService.service.has(vendor_id=vendor_id))
                )
                | ServiceInquiry.id.in_(
                    select(Quotation.inquiry_id).where(Quotation.vendor_id == vendor_id)
                )
            )
            .order_by(desc(ServiceInquiry.created_at))
        )
        return list(self._session.scalars(stmt).all())

    def get_quotation_detail(self, quotation_id: uuid.UUID) -> Quotation | None:
        stmt = (
            select(Quotation)
            .options(
                selectinload(Quotation.items),
                selectinload(Quotation.vendor),
                selectinload(Quotation.booking),
                selectinload(Quotation.inquiry).selectinload(ServiceInquiry.event),
                selectinload(Quotation.inquiry).selectinload(
                    ServiceInquiry.requested_services
                ),
                selectinload(Quotation.inquiry).selectinload(ServiceInquiry.quotations),
            )
            .where(Quotation.id == quotation_id)
        )
        return self._session.scalar(stmt)

    def list_vendor_quotations(self, vendor_id: uuid.UUID) -> list[Quotation]:
        stmt = (
            select(Quotation)
            .options(
                selectinload(Quotation.items),
                selectinload(Quotation.inquiry),
                selectinload(Quotation.booking),
            )
            .where(Quotation.vendor_id == vendor_id)
            .order_by(desc(Quotation.created_at))
        )
        return list(self._session.scalars(stmt).all())

    def get_booking_detail(self, booking_id: uuid.UUID) -> Booking | None:
        stmt = (
            select(Booking)
            .options(
                selectinload(Booking.customer),
                selectinload(Booking.vendor),
                selectinload(Booking.service),
                selectinload(Booking.service_package),
                selectinload(Booking.event),
                selectinload(Booking.accepted_quotation).selectinload(Quotation.items),
                selectinload(Booking.status_history),
                selectinload(Booking.schedules),
                selectinload(Booking.requirements),
                selectinload(Booking.payments),
                selectinload(Booking.transactions),
            )
            .where(Booking.id == booking_id)
        )
        return self._session.scalar(stmt)

    def list_customer_bookings(self, customer_id: uuid.UUID) -> list[Booking]:
        stmt = (
            select(Booking)
            .options(
                selectinload(Booking.vendor),
                selectinload(Booking.service),
                selectinload(Booking.service_package),
                selectinload(Booking.event),
                selectinload(Booking.accepted_quotation).selectinload(Quotation.items),
                selectinload(Booking.status_history),
                selectinload(Booking.payments),
                selectinload(Booking.transactions),
            )
            .where(Booking.customer_id == customer_id)
            .order_by(desc(Booking.created_at))
        )
        return list(self._session.scalars(stmt).all())

    def list_vendor_bookings(self, vendor_id: uuid.UUID) -> list[Booking]:
        stmt = (
            select(Booking)
            .options(
                selectinload(Booking.customer),
                selectinload(Booking.service),
                selectinload(Booking.service_package),
                selectinload(Booking.event),
                selectinload(Booking.accepted_quotation).selectinload(Quotation.items),
                selectinload(Booking.status_history),
                selectinload(Booking.payments),
                selectinload(Booking.transactions),
            )
            .where(Booking.vendor_id == vendor_id)
            .order_by(desc(Booking.created_at))
        )
        return list(self._session.scalars(stmt).all())

    def find_conflicting_service_booking(
        self,
        *,
        service_id: uuid.UUID,
        service_date: date,
        exclude_booking_id: uuid.UUID | None = None,
    ) -> Booking | None:
        stmt = select(Booking).where(
            Booking.service_id == service_id,
            Booking.service_date == service_date,
            Booking.booking_status.in_(ACTIVE_HOLDING_BOOKING_STATUSES),
        )
        if exclude_booking_id is not None:
            stmt = stmt.where(Booking.id != exclude_booking_id)
        return self._session.scalar(stmt)
