from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Header, HTTPException, status

from app.api.dependencies import (
    get_current_user,
    get_payment_service,
    get_workflow_service,
    require_booking_eligible_customer,
    require_verified_customer,
)
from app.models.identity import User
from app.schemas.milestone3 import (
    BookingDetailRead,
    DirectBookingCreateRequest,
    EventInlineCreate,
    EventSummaryRead,
    InquiryCreateRequest,
    PaymentInitiateRequest,
    PaymentSessionRead,
    QuotationDetailRead,
    RefundDetailRead,
    RefundRequestCreate,
    ServiceInquiryRead,
    TransactionDetailRead,
    WebhookProcessResult,
)
from app.services.marketplace_workflow_service import MarketplaceWorkflowService
from app.services.payment_service import PaymentService

router = APIRouter(prefix="/api", tags=["Customer Workflows & Payments"])

VerifiedCustomer = Annotated[User, Depends(require_verified_customer)]
BookingEligibleCustomer = Annotated[
    User, Depends(require_booking_eligible_customer)
]
AuthenticatedUser = Annotated[User, Depends(get_current_user)]
WorkflowDep = Annotated[MarketplaceWorkflowService, Depends(get_workflow_service)]
PaymentDep = Annotated[PaymentService, Depends(get_payment_service)]


def _ensure_non_admin_user(user: User) -> None:
    if user.administrator is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrative accounts must use admin audit and monitoring routes.",
        )


@router.get("/events", response_model=list[EventSummaryRead])
def list_customer_events(
    customer: VerifiedCustomer,
    service: WorkflowDep,
) -> list[EventSummaryRead]:
    return service.list_customer_events(customer)


@router.post(
    "/events",
    response_model=EventSummaryRead,
    status_code=status.HTTP_201_CREATED,
)
def create_customer_event(
    payload: EventInlineCreate,
    customer: VerifiedCustomer,
    service: WorkflowDep,
) -> EventSummaryRead:
    return service.create_customer_event(customer, payload)


@router.get("/inquiries", response_model=list[ServiceInquiryRead])
def list_customer_inquiries(
    customer: VerifiedCustomer,
    service: WorkflowDep,
) -> list[ServiceInquiryRead]:
    return service.list_customer_inquiries(customer)


@router.post(
    "/inquiries",
    response_model=ServiceInquiryRead,
    status_code=status.HTTP_201_CREATED,
)
def create_inquiry(
    payload: InquiryCreateRequest,
    customer: BookingEligibleCustomer,
    service: WorkflowDep,
) -> ServiceInquiryRead:
    return service.create_inquiry(customer, payload)


@router.post("/inquiries/{inquiry_id}/cancel", response_model=ServiceInquiryRead)
def cancel_inquiry(
    inquiry_id: uuid.UUID,
    customer: VerifiedCustomer,
    service: WorkflowDep,
) -> ServiceInquiryRead:
    return service.cancel_inquiry(customer, inquiry_id)


@router.post("/quotations/{quotation_id}/accept", response_model=BookingDetailRead)
def accept_quotation(
    quotation_id: uuid.UUID,
    customer: BookingEligibleCustomer,
    service: WorkflowDep,
) -> BookingDetailRead:
    return service.accept_quotation(customer, quotation_id)


@router.post("/quotations/{quotation_id}/decline", response_model=QuotationDetailRead)
def decline_quotation(
    quotation_id: uuid.UUID,
    customer: VerifiedCustomer,
    service: WorkflowDep,
) -> QuotationDetailRead:
    return service.decline_quotation(customer, quotation_id)


@router.get("/bookings", response_model=list[BookingDetailRead])
def list_customer_bookings(
    current_user: AuthenticatedUser,
    service: WorkflowDep,
) -> list[BookingDetailRead]:
    _ensure_non_admin_user(current_user)
    return service.list_customer_bookings(current_user)


@router.post(
    "/bookings/direct",
    response_model=BookingDetailRead,
    status_code=status.HTTP_201_CREATED,
)
def create_direct_booking(
    payload: DirectBookingCreateRequest,
    customer: BookingEligibleCustomer,
    service: WorkflowDep,
) -> BookingDetailRead:
    return service.create_direct_booking(customer, payload)


@router.get("/bookings/{booking_id}", response_model=BookingDetailRead)
def get_booking(
    booking_id: uuid.UUID,
    current_user: AuthenticatedUser,
    service: WorkflowDep,
) -> BookingDetailRead:
    _ensure_non_admin_user(current_user)
    return service.get_booking_for_user(current_user, booking_id)


@router.post("/bookings/{booking_id}/cancel", response_model=BookingDetailRead)
def cancel_booking(
    booking_id: uuid.UUID,
    customer: VerifiedCustomer,
    service: WorkflowDep,
    reason: str | None = Body(default=None, embed=True),
) -> BookingDetailRead:
    return service.cancel_customer_booking(customer, booking_id, reason=reason)


@router.post(
    "/bookings/{booking_id}/refund-requests",
    response_model=RefundDetailRead,
    status_code=status.HTTP_201_CREATED,
)
def request_booking_refund(
    booking_id: uuid.UUID,
    payload: RefundRequestCreate,
    customer: VerifiedCustomer,
    payment_service: PaymentDep,
) -> RefundDetailRead:
    return payment_service.request_booking_refund(
        customer,
        booking_id,
        reason=payload.reason,
    )


@router.get("/refunds/my", response_model=list[RefundDetailRead])
def list_my_refunds(
    current_user: AuthenticatedUser,
    payment_service: PaymentDep,
) -> list[RefundDetailRead]:
    _ensure_non_admin_user(current_user)
    return payment_service.list_customer_refunds(current_user)


@router.post(
    "/bookings/{booking_id}/payments/xendit",
    response_model=PaymentSessionRead,
    status_code=status.HTTP_201_CREATED,
)
def initiate_xendit_payment(
    booking_id: uuid.UUID,
    payload: PaymentInitiateRequest,
    customer: VerifiedCustomer,
    payment_service: PaymentDep,
) -> PaymentSessionRead:
    return payment_service.initiate_booking_payment(customer, booking_id, payload)


@router.post("/payments/{payment_id}/verify", response_model=PaymentSessionRead)
def verify_payment(
    payment_id: uuid.UUID,
    current_user: AuthenticatedUser,
    payment_service: PaymentDep,
) -> PaymentSessionRead:
    _ensure_non_admin_user(current_user)
    return payment_service.verify_payment_status(current_user, payment_id)


@router.get("/transactions", response_model=list[TransactionDetailRead])
def list_customer_transactions(
    current_user: AuthenticatedUser,
    payment_service: PaymentDep,
) -> list[TransactionDetailRead]:
    _ensure_non_admin_user(current_user)
    return payment_service.list_customer_transactions(current_user)


@router.post("/webhooks/xendit", response_model=WebhookProcessResult)
def receive_xendit_webhook(
    payment_service: PaymentDep,
    payload: dict[str, Any] = Body(...),
    x_callback_token: Annotated[str | None, Header(alias="x-callback-token")] = None,
    webhook_id: Annotated[str | None, Header(alias="webhook-id")] = None,
) -> WebhookProcessResult:
    return payment_service.process_xendit_webhook(
        callback_token=x_callback_token,
        payload=payload,
        header_event_id=webhook_id,
    )
