from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies import (
    get_current_user,
    get_review_service,
    get_support_service,
    require_approved_vendor,
    require_verified_customer,
)
from app.models.identity import User
from app.models.vendors import VendorProfile
from app.schemas.reviews_support import (
    ComplaintCreateRequest,
    ComplaintPageRead,
    ComplaintRead,
    PublicVendorReviewsPageRead,
    ReviewCreateRequest,
    ReviewPageRead,
    ReviewRead,
    SupportTicketCreateRequest,
    SupportTicketPageRead,
    SupportTicketRead,
    VendorReviewResponseRequest,
)
from app.services.errors import (
    AdminModuleError,
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from app.services.reviews_support_service import ReviewService, SupportService

router = APIRouter(prefix="/api", tags=["Reviews & Support"])

CurrentUserDep = Annotated[User, Depends(get_current_user)]
VerifiedCustomerDep = Annotated[User, Depends(require_verified_customer)]
ApprovedVendorDep = Annotated[tuple[User, VendorProfile], Depends(require_approved_vendor)]
ReviewServiceDep = Annotated[ReviewService, Depends(get_review_service)]
SupportServiceDep = Annotated[SupportService, Depends(get_support_service)]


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


@router.post(
    "/bookings/{booking_id}/review",
    response_model=ReviewRead,
    status_code=status.HTTP_201_CREATED,
)
def submit_booking_review(
    booking_id: uuid.UUID,
    payload: ReviewCreateRequest,
    customer: VerifiedCustomerDep,
    service: ReviewServiceDep,
) -> ReviewRead:
    try:
        return service.submit_review(customer, booking_id, payload)
    except AdminModuleError as exc:
        raise _raise_http(exc) from exc


@router.get("/reviews/my", response_model=ReviewPageRead)
def list_my_reviews(
    current_user: CurrentUserDep,
    service: ReviewServiceDep,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> ReviewPageRead:
    return service.list_my_reviews(current_user, page=page, page_size=page_size)


@router.get("/reviews/{review_id}", response_model=ReviewRead)
def get_review_detail(
    review_id: uuid.UUID,
    current_user: CurrentUserDep,
    service: ReviewServiceDep,
) -> ReviewRead:
    try:
        return service.get_review(current_user, review_id)
    except AdminModuleError as exc:
        raise _raise_http(exc) from exc


@router.get(
    "/marketplace/vendors/{vendor_id}/reviews",
    response_model=PublicVendorReviewsPageRead,
)
def list_public_vendor_reviews(
    vendor_id: uuid.UUID,
    service: ReviewServiceDep,
    service_id: uuid.UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PublicVendorReviewsPageRead:
    try:
        return service.list_public_vendor_reviews(
            vendor_id,
            service_id=service_id,
            page=page,
            page_size=page_size,
        )
    except AdminModuleError as exc:
        raise _raise_http(exc) from exc


@router.get("/vendor/reviews", response_model=PublicVendorReviewsPageRead)
def list_vendor_portal_reviews(
    actor: ApprovedVendorDep,
    service: ReviewServiceDep,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PublicVendorReviewsPageRead:
    _, vendor = actor
    return service.list_vendor_reviews(vendor, page=page, page_size=page_size)


@router.post("/reviews/{review_id}/response", response_model=ReviewRead)
def submit_vendor_review_response(
    review_id: uuid.UUID,
    payload: VendorReviewResponseRequest,
    actor: ApprovedVendorDep,
    service: ReviewServiceDep,
) -> ReviewRead:
    vendor_user, vendor = actor
    try:
        return service.submit_vendor_response(
            vendor_user,
            vendor,
            review_id,
            payload,
        )
    except AdminModuleError as exc:
        raise _raise_http(exc) from exc


@router.post(
    "/support-tickets",
    response_model=SupportTicketRead,
    status_code=status.HTTP_201_CREATED,
)
def submit_support_ticket(
    payload: SupportTicketCreateRequest,
    current_user: CurrentUserDep,
    service: SupportServiceDep,
) -> SupportTicketRead:
    return service.submit_ticket(current_user, payload)


@router.get("/support-tickets", response_model=SupportTicketPageRead)
def list_my_support_tickets(
    current_user: CurrentUserDep,
    service: SupportServiceDep,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> SupportTicketPageRead:
    return service.list_my_tickets(current_user, page=page, page_size=page_size)


@router.get("/support-tickets/{ticket_id}", response_model=SupportTicketRead)
def get_my_support_ticket(
    ticket_id: uuid.UUID,
    current_user: CurrentUserDep,
    service: SupportServiceDep,
) -> SupportTicketRead:
    try:
        return service.get_my_ticket(current_user, ticket_id)
    except AdminModuleError as exc:
        raise _raise_http(exc) from exc


@router.post(
    "/complaints",
    response_model=ComplaintRead,
    status_code=status.HTTP_201_CREATED,
)
def submit_complaint(
    payload: ComplaintCreateRequest,
    current_user: CurrentUserDep,
    service: SupportServiceDep,
) -> ComplaintRead:
    try:
        return service.submit_complaint(current_user, payload)
    except AdminModuleError as exc:
        raise _raise_http(exc) from exc


@router.get("/complaints", response_model=ComplaintPageRead)
def list_my_complaints(
    current_user: CurrentUserDep,
    service: SupportServiceDep,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> ComplaintPageRead:
    return service.list_my_complaints(current_user, page=page, page_size=page_size)


@router.get("/complaints/{complaint_id}", response_model=ComplaintRead)
def get_my_complaint(
    complaint_id: uuid.UUID,
    current_user: CurrentUserDep,
    service: SupportServiceDep,
) -> ComplaintRead:
    try:
        return service.get_my_complaint(current_user, complaint_id)
    except AdminModuleError as exc:
        raise _raise_http(exc) from exc
