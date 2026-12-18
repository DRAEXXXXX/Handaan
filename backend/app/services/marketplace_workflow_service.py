from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.administration import AccountRestriction
from app.models.base import (
    AccountStatus,
    AuditActionType,
    AuditSeverity,
    AuditStatus,
    BookingParticipantRole,
    BookingStatus,
    BookingType,
    EventStatus,
    EventType,
    InquiryStatus,
    NotificationType,
    PaymentStatus,
    PricingMethod,
    QuotationStatus,
    RestrictionType,
    ServiceStatus,
)
from app.models.bookings import (
    Booking,
    BookingParticipant,
    BookingRequirement,
    BookingStatusHistory,
)
from app.models.events import Event, EventLocation
from app.models.identity import User
from app.models.inquiries import InquiryService, Quotation, QuotationItem, ServiceInquiry
from app.models.marketplace import Service, ServiceAvailability, ServiceCategory, ServicePackage
from app.models.vendors import VendorProfile
from app.repositories.booking_repository import BookingRepository
from app.repositories.marketplace_repository import MarketplaceRepository
from app.schemas.milestone3 import (
    BookingDetailRead,
    BookingStatusHistoryRead,
    BookingStatusUpdateRequest,
    DirectBookingCreateRequest,
    EventInlineCreate,
    EventSummaryRead,
    InquiryCreateRequest,
    InquiryServiceItemRead,
    MarketplaceServiceDetailRead,
    MaskedPayoutAccountRead,
    QuotationCreateRequest,
    QuotationDetailRead,
    QuotationItemDetailRead,
    ServiceAvailabilityRead,
    ServiceAvailabilityUpsertRequest,
    ServiceCategoryDetailRead,
    ServiceCreateRequest,
    ServiceImageRead,
    ServiceInquiryRead,
    ServicePackageCreateRequest,
    ServicePackageDetailRead,
    ServicePricingRead,
    ServiceUpdateRequest,
    VendorDashboardSummaryRead,
)
from app.services.audit_trail_service import AuditTrailService
from app.services.errors import (
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from app.services.notification_service import NotificationService
from app.services.payment_service import PaymentService
from app.services.push_notification_adapter import PushNotificationAdapter


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def find_active_booking_hold(
    session: Session,
    user_id: uuid.UUID,
    *,
    now: datetime | None = None,
) -> AccountRestriction | None:
    """Return an active, in-window BOOKING_HOLD restriction for the given user, if any."""
    current = _as_utc(now or _utc_now())
    stmt = (
        select(AccountRestriction)
        .where(
            AccountRestriction.user_id == user_id,
            AccountRestriction.restriction_type == RestrictionType.BOOKING_HOLD,
            AccountRestriction.is_active.is_(True),
        )
        .order_by(AccountRestriction.starts_at.desc())
    )
    for restriction in session.scalars(stmt).all():
        starts_at = _as_utc(restriction.starts_at)
        ends_at = (
            _as_utc(restriction.ends_at) if restriction.ends_at is not None else None
        )
        if starts_at <= current and (ends_at is None or ends_at > current):
            return restriction
    return None


def _reference(prefix: str) -> str:
    return f"{prefix}-{_utc_now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"


class MarketplaceWorkflowService:
    """Domain service governing Milestone 3 catalog, inquiries, quotations, and bookings."""

    def __init__(
        self,
        session: Session,
        *,
        push_adapter: PushNotificationAdapter | None = None,
    ) -> None:
        self._session = session
        self._marketplace = MarketplaceRepository(session)
        self._bookings = BookingRepository(session)
        self._payments = PaymentService(session, push_adapter=push_adapter)
        self._audit = AuditTrailService(session)
        self._notifications = NotificationService(session, push_adapter=push_adapter)

    def _ensure_booking_eligible(self, customer: User) -> None:
        """Defense-in-depth enforcement preserving suspension and BOOKING_HOLD blocks."""
        if customer.account_status in {
            AccountStatus.SUSPENDED,
            AccountStatus.DEACTIVATED,
        }:
            raise AuthorizationError("This account is suspended or deactivated.")
        if find_active_booking_hold(self._session, customer.id) is not None:
            raise AuthorizationError(
                "Your account currently has an active booking hold and cannot create new inquiries or bookings."
            )

    # ------------------------------------------------------------------
    # Public & Authenticated Marketplace Catalog
    # ------------------------------------------------------------------

    def list_categories(self) -> list[ServiceCategoryDetailRead]:
        return [
            ServiceCategoryDetailRead.model_validate(cat)
            for cat in self._marketplace.list_categories()
        ]

    def list_public_services(
        self,
        *,
        category_slug: str | None = None,
        pricing_method: PricingMethod | None = None,
        query: str | None = None,
    ) -> list[MarketplaceServiceDetailRead]:
        services = self._marketplace.list_active_services(
            category_slug=category_slug,
            pricing_method=pricing_method,
            query=query,
        )
        return [self._serialize_service(srv) for srv in services]

    def get_public_service(self, service_id: uuid.UUID) -> MarketplaceServiceDetailRead:
        service = self._marketplace.get_service_detail(service_id)
        if (
            service is None
            or service.status != ServiceStatus.ACTIVE
            or service.vendor is None
            or not service.vendor.is_active
            or service.vendor.deleted_at is not None
        ):
            raise NotFoundError("Marketplace service not found.")
        return self._serialize_service(service)

    # ------------------------------------------------------------------
    # Customer Events
    # ------------------------------------------------------------------

    def list_customer_events(self, customer: User) -> list[EventSummaryRead]:
        events = self._bookings.list_customer_events(customer.id)
        return [self._serialize_event(ev) for ev in events]

    def create_customer_event(
        self,
        customer: User,
        payload: EventInlineCreate,
    ) -> EventSummaryRead:
        event = self._create_event_record(
            customer=customer,
            payload=payload,
            status=EventStatus.PLANNING,
        )
        self._session.commit()
        loaded = self._bookings.get_event_by_id(event.id)
        assert loaded is not None
        return self._serialize_event(loaded)

    # ------------------------------------------------------------------
    # Custom Inquiry Workflow
    # ------------------------------------------------------------------

    def create_inquiry(
        self,
        customer: User,
        payload: InquiryCreateRequest,
    ) -> ServiceInquiryRead:
        self._ensure_booking_eligible(customer)
        event = self._resolve_or_create_event(
            customer=customer,
            event_id=payload.event_id,
            inline_event=payload.event,
            fallback_type=payload.event_type or EventType.OTHER,
            fallback_date=payload.event_date,
            fallback_location=payload.event_location_summary,
            event_status=EventStatus.OPEN_FOR_INQUIRIES,
        )
        inquiry_date = payload.event_date or event.event_date
        if inquiry_date < date.today():
            raise ValidationError("Event date must not be in the past.")

        resolved_services: list[tuple[Service | None, str, str | None]] = []
        for item in payload.requested_services:
            service: Service | None = None
            if item.service_id is not None:
                service = self._require_active_service(item.service_id)
            resolved_services.append(
                (
                    service,
                    item.service_category_name.strip(),
                    item.notes.strip() if item.notes else None,
                )
            )
        if not resolved_services:
            for category_name in payload.requested_categories:
                resolved_services.append((None, category_name.strip(), None))

        inquiry = ServiceInquiry(
            customer_id=customer.id,
            event_id=event.id,
            event_type=payload.event_type or event.event_type,
            requested_categories=[c.strip() for c in payload.requested_categories],
            event_date=inquiry_date,
            event_location_summary=payload.event_location_summary.strip(),
            budget_amount=payload.budget_amount,
            description=payload.description.strip(),
            attachment_references=[],
            status=InquiryStatus.SUBMITTED,
            submitted_at=_utc_now(),
        )
        self._session.add(inquiry)
        self._session.flush()

        for service, cat_name, notes in resolved_services:
            self._session.add(
                InquiryService(
                    inquiry_id=inquiry.id,
                    service_id=service.id if service is not None else None,
                    service_category_name=cat_name,
                    notes=notes,
                )
            )

        self._audit.record_user_action(
            user_id=customer.firebase_uid,
            user_name=customer.email,
            actor_role="customer",
            action_type=AuditActionType.INQUIRY_MANAGEMENT,
            severity=AuditSeverity.INFO,
            status=AuditStatus.SUCCESS,
            description=f"Submitted service inquiry for {inquiry.event_type.value}.",
            target_entity="service_inquiry",
            target_id=str(inquiry.id),
            metadata={
                "eventDate": inquiry.event_date.isoformat(),
                "serviceCount": len(resolved_services),
            },
        )
        pending_notifs = []
        notified_vendor_users: set[uuid.UUID] = set()
        for service, _cat_name, _notes in resolved_services:
            if service is not None and service.vendor.user_id not in notified_vendor_users:
                notified_vendor_users.add(service.vendor.user_id)
                notif = self._notifications.create_in_transaction(
                    user_id=service.vendor.user_id,
                    notification_type=NotificationType.INQUIRY_RESPONSE,
                    title="New Service Inquiry",
                    body=f"{customer.full_name} submitted an inquiry for {inquiry.event_type.value} on {inquiry.event_date.isoformat()}.",
                    reference_entity="service_inquiry",
                    reference_id=str(inquiry.id),
                )
                if notif is not None:
                    pending_notifs.append(notif)
        self._session.commit()
        self._notifications.dispatch_push_for_notifications(pending_notifs)
        loaded = self._bookings.get_inquiry_detail(inquiry.id)
        assert loaded is not None
        return self._serialize_inquiry(loaded)

    def list_customer_inquiries(self, customer: User) -> list[ServiceInquiryRead]:
        return [
            self._serialize_inquiry(inq)
            for inq in self._bookings.list_customer_inquiries(customer.id)
        ]

    def list_vendor_inquiries(self, vendor: VendorProfile) -> list[ServiceInquiryRead]:
        return [
            self._serialize_inquiry(inq, vendor_scope_id=vendor.id)
            for inq in self._bookings.list_vendor_inquiries(vendor.id)
        ]

    def cancel_inquiry(
        self,
        customer: User,
        inquiry_id: uuid.UUID,
    ) -> ServiceInquiryRead:
        inquiry = self._bookings.get_inquiry_detail(inquiry_id)
        if inquiry is None:
            raise NotFoundError("Service inquiry not found.")
        if inquiry.customer_id != customer.id:
            raise AuthorizationError("You do not own this inquiry.")
        if inquiry.status == InquiryStatus.ACCEPTED:
            raise ConflictError("Accepted inquiries with active bookings cannot be cancelled.")
        if inquiry.status == InquiryStatus.CANCELLED:
            return self._serialize_inquiry(inquiry)

        inquiry.status = InquiryStatus.CANCELLED
        for quote in inquiry.quotations:
            if quote.status in {QuotationStatus.DRAFT, QuotationStatus.SENT, QuotationStatus.REVISED}:
                quote.status = QuotationStatus.DECLINED
        self._audit.record_user_action(
            user_id=customer.firebase_uid,
            user_name=customer.email,
            actor_role="customer",
            action_type=AuditActionType.INQUIRY_MANAGEMENT,
            severity=AuditSeverity.INFO,
            status=AuditStatus.SUCCESS,
            description=f"Cancelled service inquiry {inquiry.id}.",
            target_entity="service_inquiry",
            target_id=str(inquiry.id),
        )
        self._session.commit()
        refreshed = self._bookings.get_inquiry_detail(inquiry.id)
        assert refreshed is not None
        return self._serialize_inquiry(refreshed)

    def submit_quotation(
        self,
        vendor: VendorProfile,
        inquiry_id: uuid.UUID,
        payload: QuotationCreateRequest,
    ) -> QuotationDetailRead:
        inquiry = self._bookings.get_inquiry_detail(inquiry_id)
        if inquiry is None:
            raise NotFoundError("Service inquiry not found.")
        if inquiry.status not in {InquiryStatus.SUBMITTED, InquiryStatus.QUOTED}:
            raise ConflictError(
                f"Cannot submit a quotation when inquiry is in '{inquiry.status}' state."
            )
        vendor_targeted = any(
            req.service is not None and req.service.vendor_id == vendor.id
            for req in inquiry.requested_services
        )
        if not vendor_targeted:
            raise AuthorizationError(
                "This inquiry does not target any service belonging to your vendor profile."
            )
        if payload.valid_until < date.today():
            raise ValidationError("Quotation validity date must not be in the past.")

        subtotal = Decimal("0.00")
        prepared_items: list[tuple[uuid.UUID | None, str, str | None, int, Decimal, Decimal]] = []
        for item in payload.items:
            resolved_service_id = item.service_id
            if resolved_service_id is not None:
                srv = self._require_active_service(resolved_service_id)
                if srv.vendor_id != vendor.id:
                    raise AuthorizationError(
                        "Quotation line items can only reference your own services."
                    )
            else:
                matching = next(
                    (
                        req.service_id
                        for req in inquiry.requested_services
                        if req.service is not None and req.service.vendor_id == vendor.id
                    ),
                    None,
                )
                resolved_service_id = matching

            line_total = (item.unit_price * item.quantity).quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP,
            )
            subtotal += line_total
            prepared_items.append(
                (
                    resolved_service_id,
                    item.item_name.strip(),
                    item.description.strip() if item.description else None,
                    item.quantity,
                    item.unit_price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
                    line_total,
                )
            )

        total = (
            subtotal + payload.additional_charges - payload.discount_amount
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if total <= Decimal("0.00"):
            raise ValidationError("Quotation total amount must be greater than zero.")

        for existing in inquiry.quotations:
            if existing.vendor_id == vendor.id and existing.status in {
                QuotationStatus.SENT,
                QuotationStatus.REVISED,
            }:
                existing.status = QuotationStatus.REVISED

        quotation = Quotation(
            inquiry_id=inquiry.id,
            vendor_id=vendor.id,
            quotation_reference=_reference("QT"),
            subtotal_amount=subtotal,
            additional_charges=payload.additional_charges.quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            ),
            discount_amount=payload.discount_amount.quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            ),
            total_amount=total,
            currency="PHP",
            valid_until=payload.valid_until,
            terms_and_conditions=(
                payload.terms_and_conditions.strip()
                if payload.terms_and_conditions
                else None
            ),
            status=QuotationStatus.SENT,
        )
        self._session.add(quotation)
        self._session.flush()

        for srv_id, name, desc, qty, unit_price, line_total in prepared_items:
            self._session.add(
                QuotationItem(
                    quotation_id=quotation.id,
                    service_id=srv_id,
                    item_name=name,
                    description=desc,
                    quantity=qty,
                    unit_price=unit_price,
                    line_total=line_total,
                )
            )

        inquiry.status = InquiryStatus.QUOTED
        self._audit.record_user_action(
            user_id=str(vendor.user_id),
            user_name=vendor.business_name,
            actor_role="vendor",
            action_type=AuditActionType.QUOTATION_MANAGEMENT,
            severity=AuditSeverity.INFO,
            status=AuditStatus.SUCCESS,
            description=f"Submitted quotation {quotation.quotation_reference} for inquiry {inquiry.id}.",
            target_entity="quotation",
            target_id=str(quotation.id),
            metadata={"totalAmount": str(quotation.total_amount)},
        )
        notif = self._notifications.create_in_transaction(
            user_id=inquiry.customer_id,
            notification_type=NotificationType.QUOTATION_RECEIVED,
            title="New Quotation Received",
            body=f"{vendor.business_name} sent quotation {quotation.quotation_reference} (PHP {quotation.total_amount:,.2f}).",
            reference_entity="quotation",
            reference_id=str(quotation.id),
        )
        self._session.commit()
        if notif is not None:
            self._notifications.dispatch_push_for_notifications([notif])
        loaded = self._bookings.get_quotation_detail(quotation.id)
        assert loaded is not None
        return self._serialize_quotation(loaded)

    def accept_quotation(
        self,
        customer: User,
        quotation_id: uuid.UUID,
    ) -> BookingDetailRead:
        self._ensure_booking_eligible(customer)
        quotation = self._bookings.get_quotation_detail(quotation_id)
        if quotation is None:
            raise NotFoundError("Quotation not found.")
        inquiry = quotation.inquiry
        if inquiry.customer_id != customer.id:
            raise AuthorizationError("You can only accept quotations for your own inquiries.")
        if quotation.booking is not None:
            raise ConflictError("A booking already exists for this quotation.")
        if quotation.status not in {QuotationStatus.SENT, QuotationStatus.REVISED}:
            raise ConflictError(
                f"Cannot accept a quotation with status '{quotation.status}'."
            )
        if quotation.valid_until < date.today():
            quotation.status = QuotationStatus.EXPIRED
            self._session.commit()
            raise ValidationError("This quotation has expired.")

        primary_service_id = next(
            (item.service_id for item in quotation.items if item.service_id is not None),
            None,
        ) or next(
            (
                req.service_id
                for req in inquiry.requested_services
                if req.service_id is not None
            ),
            None,
        )
        if primary_service_id is None:
            vendor_services = self._marketplace.list_vendor_services(quotation.vendor_id)
            active_vendor_service = next(
                (s for s in vendor_services if s.status == ServiceStatus.ACTIVE),
                None,
            )
            if active_vendor_service is None:
                raise ValidationError(
                    "Unable to resolve an active vendor service for this quotation."
                )
            primary_service_id = active_vendor_service.id

        service = self._require_active_service(primary_service_id)
        self._ensure_service_date_available(
            service=service,
            service_date=inquiry.event_date,
        )

        event_id = inquiry.event_id
        if event_id is None:
            created_event = self._create_event_record(
                customer=customer,
                payload=EventInlineCreate(
                    event_type=inquiry.event_type,
                    event_name=f"{service.name} Celebration",
                    event_date=inquiry.event_date,
                    expected_attendees=50,
                    city=inquiry.event_location_summary[:120],
                    province="Philippines",
                ),
                status=EventStatus.OPEN_FOR_INQUIRIES,
            )
            event_id = created_event.id
            inquiry.event_id = event_id

        booking = Booking(
            booking_reference=_reference("BK"),
            booking_type=BookingType.QUOTATION,
            customer_id=customer.id,
            vendor_id=quotation.vendor_id,
            service_id=service.id,
            service_package_id=None,
            event_id=event_id,
            accepted_quotation_id=quotation.id,
            booked_at=_utc_now(),
            service_date=inquiry.event_date,
            agreed_amount=quotation.total_amount,
            currency=quotation.currency,
            payment_status=PaymentStatus.PENDING,
            booking_status=BookingStatus.AWAITING_PAYMENT,
        )
        self._session.add(booking)
        self._session.flush()

        quotation.status = QuotationStatus.ACCEPTED
        inquiry.status = InquiryStatus.ACCEPTED
        for sibling in inquiry.quotations:
            if sibling.id != quotation.id and sibling.status in {
                QuotationStatus.SENT,
                QuotationStatus.REVISED,
            }:
                sibling.status = QuotationStatus.DECLINED

        self._session.add(
            BookingStatusHistory(
                booking_id=booking.id,
                previous_status=None,
                new_status=BookingStatus.AWAITING_PAYMENT,
                changed_by_user_id=customer.id,
                reason=f"Booking created from accepted quotation {quotation.quotation_reference}.",
            )
        )
        self._session.add(
            BookingParticipant(
                booking_id=booking.id,
                user_id=customer.id,
                participant_role=BookingParticipantRole.CUSTOMER,
                full_name=customer.full_name,
                email=customer.email,
            )
        )
        self._audit.record_user_action(
            user_id=customer.firebase_uid,
            user_name=customer.email,
            actor_role="customer",
            action_type=AuditActionType.BOOKING_MANAGEMENT,
            severity=AuditSeverity.INFO,
            status=AuditStatus.SUCCESS,
            description=f"Accepted quotation {quotation.quotation_reference} into booking {booking.booking_reference}.",
            target_entity="booking",
            target_id=str(booking.id),
            metadata={"quotationId": str(quotation.id), "amount": str(booking.agreed_amount)},
        )
        notif = self._notifications.create_in_transaction(
            user_id=quotation.vendor.user_id,
            notification_type=NotificationType.BOOKING_UPDATE,
            title="Quotation Accepted & Booking Created",
            body=f"{customer.full_name} accepted quotation {quotation.quotation_reference} (Booking {booking.booking_reference}).",
            reference_entity="booking",
            reference_id=str(booking.id),
        )
        self._session.commit()
        if notif is not None:
            self._notifications.dispatch_push_for_notifications([notif])
        loaded = self._bookings.get_booking_detail(booking.id)
        assert loaded is not None
        return self._serialize_booking(loaded)

    def decline_quotation(
        self,
        customer: User,
        quotation_id: uuid.UUID,
    ) -> QuotationDetailRead:
        quotation = self._bookings.get_quotation_detail(quotation_id)
        if quotation is None:
            raise NotFoundError("Quotation not found.")
        if quotation.inquiry.customer_id != customer.id:
            raise AuthorizationError("You can only decline quotations for your own inquiries.")
        if quotation.status not in {QuotationStatus.SENT, QuotationStatus.REVISED}:
            raise ConflictError(
                f"Cannot decline a quotation with status '{quotation.status}'."
            )
        quotation.status = QuotationStatus.DECLINED
        self._audit.record_user_action(
            user_id=customer.firebase_uid,
            user_name=customer.email,
            actor_role="customer",
            action_type=AuditActionType.QUOTATION_MANAGEMENT,
            severity=AuditSeverity.INFO,
            status=AuditStatus.SUCCESS,
            description=f"Declined quotation {quotation.quotation_reference}.",
            target_entity="quotation",
            target_id=str(quotation.id),
        )
        notif = self._notifications.create_in_transaction(
            user_id=quotation.vendor.user_id,
            notification_type=NotificationType.QUOTATION_RECEIVED,
            title="Quotation Declined",
            body=f"{customer.full_name} declined quotation {quotation.quotation_reference}.",
            reference_entity="quotation",
            reference_id=str(quotation.id),
        )
        self._session.commit()
        if notif is not None:
            self._notifications.dispatch_push_for_notifications([notif])
        loaded = self._bookings.get_quotation_detail(quotation.id)
        assert loaded is not None
        return self._serialize_quotation(loaded)

    # ------------------------------------------------------------------
    # Direct Booking Workflow (Option A: booking_type=DIRECT, accepted_quotation_id=None)
    # ------------------------------------------------------------------

    def create_direct_booking(
        self,
        customer: User,
        payload: DirectBookingCreateRequest,
    ) -> BookingDetailRead:
        self._ensure_booking_eligible(customer)
        if payload.service_date < date.today():
            raise ValidationError("Service date must not be in the past.")

        service = self._require_active_service(payload.service_id)
        if service.pricing_method == PricingMethod.CUSTOM_QUOTATION:
            raise ValidationError(
                "This service uses custom quotations. Submit a Custom Inquiry instead of Direct Booking."
            )

        selected_package: ServicePackage | None = None
        if payload.service_package_id is not None:
            selected_package = self._marketplace.get_package_for_service(
                package_id=payload.service_package_id,
                service_id=service.id,
            )
            if selected_package is None or not selected_package.is_active:
                raise NotFoundError("Selected service package is unavailable.")
            agreed_amount = selected_package.price.quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        else:
            if service.pricing_method in {
                PricingMethod.PER_PERSON,
                PricingMethod.HOURLY,
            }:
                agreed_amount = (service.starting_price * payload.quantity).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
            else:
                agreed_amount = service.starting_price.quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )

        if agreed_amount <= Decimal("0.00"):
            raise ValidationError("Booking amount must be positive.")

        self._ensure_service_date_available(
            service=service,
            service_date=payload.service_date,
        )

        event = self._resolve_or_create_event(
            customer=customer,
            event_id=payload.event_id,
            inline_event=payload.event,
            fallback_type=EventType.OTHER,
            fallback_date=payload.service_date,
            fallback_location=service.service_coverage,
            event_status=EventStatus.PLANNING,
        )

        booking = Booking(
            booking_reference=_reference("BK"),
            booking_type=BookingType.DIRECT,
            customer_id=customer.id,
            vendor_id=service.vendor_id,
            service_id=service.id,
            service_package_id=(
                selected_package.id if selected_package is not None else None
            ),
            event_id=event.id,
            accepted_quotation_id=None,
            booked_at=_utc_now(),
            service_date=payload.service_date,
            agreed_amount=agreed_amount,
            currency="PHP",
            payment_status=PaymentStatus.PENDING,
            booking_status=BookingStatus.AWAITING_PAYMENT,
        )
        self._session.add(booking)
        self._session.flush()

        if payload.requirement_notes and payload.requirement_notes.strip():
            self._session.add(
                BookingRequirement(
                    booking_id=booking.id,
                    requirement_text=payload.requirement_notes.strip(),
                    is_fulfilled=False,
                )
            )
        self._session.add(
            BookingStatusHistory(
                booking_id=booking.id,
                previous_status=None,
                new_status=BookingStatus.AWAITING_PAYMENT,
                changed_by_user_id=customer.id,
                reason="Direct booking created; awaiting payment settlement.",
            )
        )
        self._session.add(
            BookingParticipant(
                booking_id=booking.id,
                user_id=customer.id,
                participant_role=BookingParticipantRole.CUSTOMER,
                full_name=customer.full_name,
                email=customer.email,
            )
        )
        self._audit.record_user_action(
            user_id=customer.firebase_uid,
            user_name=customer.email,
            actor_role="customer",
            action_type=AuditActionType.BOOKING_MANAGEMENT,
            severity=AuditSeverity.INFO,
            status=AuditStatus.SUCCESS,
            description=f"Created direct booking {booking.booking_reference}.",
            target_entity="booking",
            target_id=str(booking.id),
            metadata={"amount": str(booking.agreed_amount), "serviceId": str(service.id)},
        )
        notif = self._notifications.create_in_transaction(
            user_id=service.vendor.user_id,
            notification_type=NotificationType.BOOKING_UPDATE,
            title="New Direct Booking Received",
            body=f"{customer.full_name} created direct booking {booking.booking_reference} for {service.name}.",
            reference_entity="booking",
            reference_id=str(booking.id),
        )
        self._session.commit()
        if notif is not None:
            self._notifications.dispatch_push_for_notifications([notif])
        loaded = self._bookings.get_booking_detail(booking.id)
        assert loaded is not None
        return self._serialize_booking(loaded)

    # ------------------------------------------------------------------
    # Booking Reads & Status Management
    # ------------------------------------------------------------------

    def list_customer_bookings(self, customer: User) -> list[BookingDetailRead]:
        return [
            self._serialize_booking(bk)
            for bk in self._bookings.list_customer_bookings(customer.id)
        ]

    def list_vendor_bookings(self, vendor: VendorProfile) -> list[BookingDetailRead]:
        return [
            self._serialize_booking(bk)
            for bk in self._bookings.list_vendor_bookings(vendor.id)
        ]

    def get_booking_for_user(
        self,
        actor: User,
        booking_id: uuid.UUID,
    ) -> BookingDetailRead:
        booking = self._bookings.get_booking_detail(booking_id)
        if booking is None:
            raise NotFoundError("Booking not found.")
        vendor_id = actor.vendor_profile.id if actor.vendor_profile is not None else None
        if booking.customer_id != actor.id and (
            vendor_id is None or booking.vendor_id != vendor_id
        ):
            raise AuthorizationError("You do not have access to this booking.")
        return self._serialize_booking(booking)

    def cancel_customer_booking(
        self,
        customer: User,
        booking_id: uuid.UUID,
        reason: str | None = None,
    ) -> BookingDetailRead:
        booking = self._bookings.get_booking_detail(booking_id)
        if booking is None:
            raise NotFoundError("Booking not found.")
        if booking.customer_id != customer.id:
            raise AuthorizationError("Only the booking customer can cancel this booking.")
        if booking.booking_status not in {
            BookingStatus.PENDING_CONFIRMATION,
            BookingStatus.AWAITING_PAYMENT,
        }:
            raise ConflictError(
                f"Bookings in status '{booking.booking_status}' cannot be cancelled directly."
            )
        if booking.payment_status == PaymentStatus.PAID:
            raise ConflictError("Paid bookings cannot be cancelled without a refund workflow.")

        prev = booking.booking_status
        booking.booking_status = BookingStatus.CANCELLED
        booking.payment_status = PaymentStatus.CANCELLED
        booking.cancellation_reason = (reason or "Cancelled by customer").strip()
        self._session.add(
            BookingStatusHistory(
                booking_id=booking.id,
                previous_status=prev,
                new_status=BookingStatus.CANCELLED,
                changed_by_user_id=customer.id,
                reason=booking.cancellation_reason,
            )
        )
        self._audit.record_user_action(
            user_id=customer.firebase_uid,
            user_name=customer.email,
            actor_role="customer",
            action_type=AuditActionType.BOOKING_MANAGEMENT,
            severity=AuditSeverity.INFO,
            status=AuditStatus.SUCCESS,
            description=f"Cancelled booking {booking.booking_reference}.",
            target_entity="booking",
            target_id=str(booking.id),
            metadata={"reason": booking.cancellation_reason},
        )
        notif = self._notifications.create_in_transaction(
            user_id=booking.vendor.user_id,
            notification_type=NotificationType.BOOKING_UPDATE,
            title="Booking Cancelled",
            body=f"Booking {booking.booking_reference} was cancelled by {customer.full_name}.",
            reference_entity="booking",
            reference_id=str(booking.id),
        )
        self._session.commit()
        if notif is not None:
            self._notifications.dispatch_push_for_notifications([notif])
        loaded = self._bookings.get_booking_detail(booking.id)
        assert loaded is not None
        return self._serialize_booking(loaded)

    def update_vendor_booking_status(
        self,
        vendor: VendorProfile,
        actor_user: User,
        booking_id: uuid.UUID,
        payload: BookingStatusUpdateRequest,
    ) -> BookingDetailRead:
        booking = self._bookings.get_booking_detail(booking_id)
        if booking is None:
            raise NotFoundError("Booking not found.")
        if booking.vendor_id != vendor.id:
            raise AuthorizationError("This booking does not belong to your vendor profile.")

        allowed_transitions: dict[BookingStatus, set[BookingStatus]] = {
            BookingStatus.CONFIRMED: {BookingStatus.IN_PROGRESS, BookingStatus.COMPLETED},
            BookingStatus.IN_PROGRESS: {BookingStatus.COMPLETED},
        }
        target = payload.new_status
        if target not in allowed_transitions.get(booking.booking_status, set()):
            raise ConflictError(
                f"Cannot transition booking from '{booking.booking_status}' to '{target}'."
            )
        if booking.payment_status != PaymentStatus.PAID:
            raise ConflictError(
                "Vendor execution transitions require verified payment settlement first."
            )

        prev = booking.booking_status
        booking.booking_status = target
        self._session.add(
            BookingStatusHistory(
                booking_id=booking.id,
                previous_status=prev,
                new_status=target,
                changed_by_user_id=actor_user.id,
                reason=(payload.reason or f"Vendor marked booking {target}").strip(),
            )
        )
        self._audit.record_user_action(
            user_id=actor_user.firebase_uid,
            user_name=actor_user.email,
            actor_role="vendor",
            action_type=AuditActionType.BOOKING_MANAGEMENT,
            severity=AuditSeverity.INFO,
            status=AuditStatus.SUCCESS,
            description=f"Updated booking {booking.booking_reference} status to {target.value}.",
            target_entity="booking",
            target_id=str(booking.id),
            metadata={"previousStatus": prev.value, "newStatus": target.value},
        )
        status_label = target.value.replace("_", " ").title()
        notif = self._notifications.create_in_transaction(
            user_id=booking.customer_id,
            notification_type=NotificationType.BOOKING_UPDATE,
            title=f"Booking {status_label}",
            body=f"{vendor.business_name} updated booking {booking.booking_reference} to {status_label}.",
            reference_entity="booking",
            reference_id=str(booking.id),
        )
        self._session.commit()
        if notif is not None:
            self._notifications.dispatch_push_for_notifications([notif])
        loaded = self._bookings.get_booking_detail(booking.id)
        assert loaded is not None
        return self._serialize_booking(loaded)

    # ------------------------------------------------------------------
    # Approved Vendor Portal Operations
    # ------------------------------------------------------------------

    def get_vendor_dashboard_summary(
        self,
        vendor: VendorProfile,
    ) -> VendorDashboardSummaryRead:
        services = self._marketplace.list_vendor_services(vendor.id)
        inquiries = self._bookings.list_vendor_inquiries(vendor.id)
        bookings = self._bookings.list_vendor_bookings(vendor.id)
        payouts = self._payments.list_raw_vendor_payouts(vendor.id)
        payout_accounts = self._payments.list_masked_vendor_payout_accounts(vendor.id)
        fee_rate = self._payments.get_platform_fee_rate_percent()

        settled_gross = sum(
            (
                bk.agreed_amount
                for bk in bookings
                if bk.payment_status == PaymentStatus.PAID
            ),
            Decimal("0.00"),
        )
        pending_payout = sum(
            (
                p.amount
                for p in payouts
                if p.status.value in {"pending", "scheduled", "processing"}
            ),
            Decimal("0.00"),
        )
        return VendorDashboardSummaryRead(
            vendor_id=vendor.id,
            business_name=vendor.business_name,
            service_coverage=vendor.service_coverage,
            average_rating=vendor.average_rating,
            total_reviews=vendor.total_reviews,
            active_services_count=sum(
                1 for srv in services if srv.status == ServiceStatus.ACTIVE
            ),
            total_services_count=len(services),
            open_inquiries_count=sum(
                1
                for inq in inquiries
                if inq.status in {InquiryStatus.SUBMITTED, InquiryStatus.QUOTED}
            ),
            active_bookings_count=sum(
                1
                for bk in bookings
                if bk.booking_status
                in {
                    BookingStatus.AWAITING_PAYMENT,
                    BookingStatus.CONFIRMED,
                    BookingStatus.IN_PROGRESS,
                }
            ),
            completed_bookings_count=sum(
                1 for bk in bookings if bk.booking_status == BookingStatus.COMPLETED
            ),
            settled_gross_amount=settled_gross,
            pending_payout_amount=pending_payout,
            platform_fee_rate_percent=fee_rate,
            payout_accounts=[
                MaskedPayoutAccountRead(
                    payout_method=acc.payout_method,
                    masked_account_number=acc.masked_account_number,
                    verification_status=acc.verification_status.value,
                )
                for acc in payout_accounts
            ],
        )

    def list_vendor_services(
        self,
        vendor: VendorProfile,
    ) -> list[MarketplaceServiceDetailRead]:
        services = self._marketplace.list_vendor_services(vendor.id)
        return [self._serialize_service(srv, override_vendor=vendor) for srv in services]

    def create_vendor_service(
        self,
        vendor: VendorProfile,
        payload: ServiceCreateRequest,
    ) -> MarketplaceServiceDetailRead:
        category = self._session.scalar(
            select(ServiceCategory).where(
                ServiceCategory.id == payload.category_id,
                ServiceCategory.is_active.is_(True),
            )
        )
        if category is None:
            raise NotFoundError("Service category not found.")

        if payload.status not in {ServiceStatus.DRAFT, ServiceStatus.PENDING_REVIEW}:
            raise ValidationError(
                "Newly created vendor services must be saved as 'draft' or submitted as 'pending_review'."
            )

        service = Service(
            vendor_id=vendor.id,
            category_id=category.id,
            name=payload.name.strip(),
            description=payload.description.strip(),
            specialty=payload.specialty.strip(),
            starting_price=payload.starting_price.quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            ),
            pricing_method=payload.pricing_method,
            status=payload.status,
            service_coverage=payload.service_coverage.strip(),
            additional_requirements=(
                payload.additional_requirements.strip()
                if payload.additional_requirements
                else None
            ),
        )
        self._session.add(service)
        self._session.flush()
        self._audit.record_user_action(
            user_id=str(vendor.user_id),
            user_name=vendor.business_name,
            actor_role="vendor",
            action_type=AuditActionType.SERVICE_MANAGEMENT,
            severity=AuditSeverity.INFO,
            status=AuditStatus.SUCCESS,
            description=f"Created vendor service listing '{service.name}' ({service.status.value}).",
            target_entity="service",
            target_id=str(service.id),
        )
        self._session.commit()
        loaded = self._marketplace.get_service_detail(service.id)
        assert loaded is not None
        return self._serialize_service(loaded)

    def update_vendor_service(
        self,
        vendor: VendorProfile,
        service_id: uuid.UUID,
        payload: ServiceUpdateRequest,
    ) -> MarketplaceServiceDetailRead:
        service = self._marketplace.get_service_detail(service_id)
        if service is None:
            raise NotFoundError("Service not found.")
        if service.vendor_id != vendor.id:
            raise AuthorizationError("You can only manage services owned by your vendor profile.")

        if payload.name is not None:
            service.name = payload.name.strip()
        if payload.description is not None:
            service.description = payload.description.strip()
        if payload.specialty is not None:
            service.specialty = payload.specialty.strip()
        if payload.starting_price is not None:
            service.starting_price = payload.starting_price.quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        if payload.pricing_method is not None:
            service.pricing_method = payload.pricing_method
        if payload.service_coverage is not None:
            service.service_coverage = payload.service_coverage.strip()
        if payload.additional_requirements is not None:
            service.additional_requirements = payload.additional_requirements.strip() or None
        if payload.status is not None and payload.status != service.status:
            if payload.status == ServiceStatus.ACTIVE:
                raise AuthorizationError(
                    "Only an authorized System Administrator can approve a service listing into active status."
                )
            if payload.status not in {
                ServiceStatus.DRAFT,
                ServiceStatus.PENDING_REVIEW,
                ServiceStatus.PAUSED,
                ServiceStatus.ARCHIVED,
            }:
                raise ValidationError(
                    f"Vendors cannot directly transition a service to '{payload.status}'."
                )
            if (
                payload.status == ServiceStatus.PAUSED
                and service.status != ServiceStatus.ACTIVE
            ):
                raise ValidationError("Only active listings can be paused by a vendor.")
            service.status = payload.status

        self._audit.record_user_action(
            user_id=str(vendor.user_id),
            user_name=vendor.business_name,
            actor_role="vendor",
            action_type=AuditActionType.SERVICE_MANAGEMENT,
            severity=AuditSeverity.INFO,
            status=AuditStatus.SUCCESS,
            description=f"Updated vendor service listing '{service.name}'.",
            target_entity="service",
            target_id=str(service.id),
            metadata={"status": service.status.value},
        )
        self._session.commit()
        loaded = self._marketplace.get_service_detail(service.id)
        assert loaded is not None
        return self._serialize_service(loaded)

    def create_vendor_package(
        self,
        vendor: VendorProfile,
        service_id: uuid.UUID,
        payload: ServicePackageCreateRequest,
    ) -> ServicePackageDetailRead:
        service = self._marketplace.get_service_detail(service_id)
        if service is None:
            raise NotFoundError("Service not found.")
        if service.vendor_id != vendor.id:
            raise AuthorizationError("You can only add packages to your own services.")

        package = ServicePackage(
            service_id=service.id,
            package_name=payload.package_name.strip(),
            description=payload.description.strip(),
            included_items=[item.strip() for item in payload.included_items if item.strip()],
            exclusions=[item.strip() for item in payload.exclusions if item.strip()],
            price=payload.price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            is_active=payload.is_active,
        )
        self._session.add(package)
        self._session.commit()
        self._session.refresh(package)
        return ServicePackageDetailRead.model_validate(package)

    def upsert_service_availability(
        self,
        vendor: VendorProfile,
        service_id: uuid.UUID,
        payload: ServiceAvailabilityUpsertRequest,
    ) -> ServiceAvailabilityRead:
        service = self._marketplace.get_service_detail(service_id)
        if service is None:
            raise NotFoundError("Service not found.")
        if service.vendor_id != vendor.id:
            raise AuthorizationError("You can only manage availability for your own services.")

        existing = self._marketplace.get_availability_slot(
            service_id=service.id,
            target_date=payload.available_date,
        )
        if existing is None:
            existing = ServiceAvailability(
                service_id=service.id,
                available_date=payload.available_date,
                start_time=payload.start_time,
                end_time=payload.end_time,
                is_available=payload.is_available,
                notes=payload.notes.strip() if payload.notes else None,
            )
            self._session.add(existing)
        else:
            existing.is_available = payload.is_available
            existing.start_time = payload.start_time
            existing.end_time = payload.end_time
            existing.notes = payload.notes.strip() if payload.notes else None

        self._session.commit()
        self._session.refresh(existing)
        return ServiceAvailabilityRead.model_validate(existing)

    # ------------------------------------------------------------------
    # Internal Helpers
    # ------------------------------------------------------------------

    def _require_active_service(self, service_id: uuid.UUID) -> Service:
        service = self._marketplace.get_service_detail(service_id)
        if (
            service is None
            or service.status != ServiceStatus.ACTIVE
            or service.vendor is None
            or not service.vendor.is_active
            or service.vendor.deleted_at is not None
        ):
            raise NotFoundError("Target service is unavailable or inactive.")
        return service

    def _ensure_service_date_available(
        self,
        *,
        service: Service,
        service_date: date,
    ) -> None:
        slot = self._marketplace.get_availability_slot(
            service_id=service.id,
            target_date=service_date,
        )
        if slot is not None and not slot.is_available:
            raise ConflictError(
                f"{service.name} is marked unavailable on {service_date.isoformat()}."
            )
        conflict = self._bookings.find_conflicting_service_booking(
            service_id=service.id,
            service_date=service_date,
        )
        if conflict is not None:
            raise ConflictError(
                f"{service.name} already has an active booking on {service_date.isoformat()}."
            )

    def _resolve_or_create_event(
        self,
        *,
        customer: User,
        event_id: uuid.UUID | None,
        inline_event: EventInlineCreate | None,
        fallback_type: EventType,
        fallback_date: date | None,
        fallback_location: str,
        event_status: EventStatus,
    ) -> Event:
        if event_id is not None:
            event = self._bookings.get_event_by_id(event_id)
            if event is None:
                raise NotFoundError("Referenced event not found.")
            if event.owner_id != customer.id:
                raise AuthorizationError("You can only link bookings to your own events.")
            return event

        if inline_event is not None:
            return self._create_event_record(
                customer=customer,
                payload=inline_event,
                status=event_status,
            )

        if fallback_date is None:
            raise ValidationError("Provide either an existing event_id or event details.")

        return self._create_event_record(
            customer=customer,
            payload=EventInlineCreate(
                event_type=fallback_type,
                event_name=f"{fallback_type.value.replace('_', ' ').title()} Event",
                event_date=fallback_date,
                expected_attendees=50,
                city=fallback_location[:120] or "Metro Manila",
                province="Philippines",
            ),
            status=event_status,
        )

    def _create_event_record(
        self,
        *,
        customer: User,
        payload: EventInlineCreate,
        status: EventStatus,
    ) -> Event:
        if payload.event_date < date.today():
            raise ValidationError("Event date must not be in the past.")
        event = Event(
            owner_id=customer.id,
            event_type=payload.event_type,
            custom_event_type=(
                payload.custom_event_type.strip()
                if payload.custom_event_type
                else None
            ),
            event_name=payload.event_name.strip(),
            event_date=payload.event_date,
            expected_attendees=payload.expected_attendees,
            description=payload.description.strip() if payload.description else None,
            status=status,
        )
        self._session.add(event)
        self._session.flush()
        self._session.add(
            EventLocation(
                event_id=event.id,
                venue_name=payload.venue_name.strip() if payload.venue_name else None,
                street_line="To be confirmed",
                city=payload.city.strip(),
                province=payload.province.strip(),
            )
        )
        return event

    @staticmethod
    def _serialize_event(event: Event) -> EventSummaryRead:
        loc = event.location
        if loc is not None:
            parts = [p for p in [loc.venue_name, loc.city, loc.province] if p]
            summary = ", ".join(parts)
        else:
            summary = "Location TBD"
        return EventSummaryRead(
            id=event.id,
            event_type=event.event_type,
            event_name=event.event_name,
            event_date=event.event_date,
            expected_attendees=event.expected_attendees,
            status=event.status,
            location_summary=summary,
        )

    @staticmethod
    def _serialize_service(
        service: Service,
        *,
        override_vendor: VendorProfile | None = None,
    ) -> MarketplaceServiceDetailRead:
        vendor = override_vendor or service.vendor
        return MarketplaceServiceDetailRead(
            id=service.id,
            vendor_id=service.vendor_id,
            category_id=service.category_id,
            category_name=service.category.name if service.category else "",
            category_slug=service.category.slug if service.category else "",
            vendor_business_name=vendor.business_name if vendor else "",
            vendor_rating=vendor.average_rating if vendor else Decimal("0.00"),
            vendor_review_count=vendor.total_reviews if vendor else 0,
            name=service.name,
            description=service.description,
            specialty=service.specialty,
            starting_price=service.starting_price,
            pricing_method=service.pricing_method,
            status=service.status,
            service_coverage=service.service_coverage,
            additional_requirements=service.additional_requirements,
            supports_direct_booking=(
                service.pricing_method != PricingMethod.CUSTOM_QUOTATION
            ),
            packages=[
                ServicePackageDetailRead.model_validate(pkg)
                for pkg in service.packages
                if pkg.is_active
            ],
            pricing_tiers=[
                ServicePricingRead.model_validate(tier)
                for tier in service.pricing_tiers
            ],
            availabilities=[
                ServiceAvailabilityRead.model_validate(slot)
                for slot in sorted(
                    service.availabilities, key=lambda s: s.available_date
                )
            ],
            images=[ServiceImageRead.model_validate(img) for img in service.images],
        )

    def _serialize_quotation(self, quotation: Quotation) -> QuotationDetailRead:
        return QuotationDetailRead(
            id=quotation.id,
            inquiry_id=quotation.inquiry_id,
            vendor_id=quotation.vendor_id,
            vendor_business_name=(
                quotation.vendor.business_name if quotation.vendor else ""
            ),
            quotation_reference=quotation.quotation_reference,
            subtotal_amount=quotation.subtotal_amount,
            additional_charges=quotation.additional_charges,
            discount_amount=quotation.discount_amount,
            total_amount=quotation.total_amount,
            currency=quotation.currency,
            valid_until=quotation.valid_until,
            terms_and_conditions=quotation.terms_and_conditions,
            status=quotation.status,
            booking_id=quotation.booking.id if quotation.booking else None,
            items=[
                QuotationItemDetailRead(
                    id=item.id,
                    service_id=item.service_id,
                    item_name=item.item_name,
                    description=item.description,
                    quantity=item.quantity,
                    unit_price=item.unit_price,
                    line_total=item.line_total,
                )
                for item in quotation.items
            ],
        )

    def _serialize_inquiry(
        self,
        inquiry: ServiceInquiry,
        *,
        vendor_scope_id: uuid.UUID | None = None,
    ) -> ServiceInquiryRead:
        quotations = inquiry.quotations
        if vendor_scope_id is not None:
            quotations = [q for q in quotations if q.vendor_id == vendor_scope_id]

        return ServiceInquiryRead(
            id=inquiry.id,
            customer_id=inquiry.customer_id,
            customer_name=inquiry.customer.full_name if inquiry.customer else "",
            event_id=inquiry.event_id,
            event_name=inquiry.event.event_name if inquiry.event else None,
            event_type=inquiry.event_type,
            requested_categories=list(inquiry.requested_categories or []),
            event_date=inquiry.event_date,
            event_location_summary=inquiry.event_location_summary,
            budget_amount=inquiry.budget_amount,
            description=inquiry.description,
            status=inquiry.status,
            submitted_at=inquiry.submitted_at,
            requested_services=[
                InquiryServiceItemRead(
                    id=req.id,
                    service_id=req.service_id,
                    service_name=req.service.name if req.service else None,
                    service_category_name=req.service_category_name,
                    notes=req.notes,
                )
                for req in inquiry.requested_services
            ],
            quotations=[self._serialize_quotation(q) for q in quotations],
        )

    @staticmethod
    def _serialize_booking(booking: Booking) -> BookingDetailRead:
        latest_payment = (
            max(booking.payments, key=lambda p: p.created_at)
            if booking.payments
            else None
        )
        latest_tx = (
            max(booking.transactions, key=lambda t: t.created_at)
            if booking.transactions
            else None
        )
        checkout_url = None
        if latest_tx is not None and isinstance(latest_tx.financial_snapshot, dict):
            raw_url = latest_tx.financial_snapshot.get("invoice_url")
            if raw_url:
                checkout_url = str(raw_url)

        return BookingDetailRead(
            id=booking.id,
            booking_reference=booking.booking_reference,
            booking_type=booking.booking_type,
            customer_id=booking.customer_id,
            customer_name=booking.customer.full_name if booking.customer else "",
            vendor_id=booking.vendor_id,
            vendor_business_name=(
                booking.vendor.business_name if booking.vendor else ""
            ),
            service_id=booking.service_id,
            service_name=booking.service.name if booking.service else "",
            service_package_id=booking.service_package_id,
            service_package_name=(
                booking.service_package.package_name
                if booking.service_package
                else None
            ),
            event_id=booking.event_id,
            event_name=booking.event.event_name if booking.event else "",
            accepted_quotation_id=booking.accepted_quotation_id,
            quotation_reference=(
                booking.accepted_quotation.quotation_reference
                if booking.accepted_quotation
                else None
            ),
            booked_at=booking.booked_at,
            service_date=booking.service_date,
            agreed_amount=booking.agreed_amount,
            currency=booking.currency,
            payment_status=booking.payment_status,
            booking_status=booking.booking_status,
            cancellation_reason=booking.cancellation_reason,
            latest_payment_id=latest_payment.id if latest_payment else None,
            latest_payment_url=checkout_url,
            status_history=[
                BookingStatusHistoryRead(
                    id=hist.id,
                    previous_status=hist.previous_status,
                    new_status=hist.new_status,
                    reason=hist.reason,
                    changed_at=hist.changed_at,
                )
                for hist in sorted(booking.status_history, key=lambda h: h.changed_at)
            ],
        )
