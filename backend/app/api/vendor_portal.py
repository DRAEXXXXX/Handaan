from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.dependencies import (
    get_payment_service,
    get_workflow_service,
    require_approved_vendor,
)
from app.models.identity import User
from app.models.vendors import VendorProfile
from app.schemas.milestone3 import (
    BookingDetailRead,
    BookingStatusUpdateRequest,
    MarketplaceServiceDetailRead,
    PayoutDetailRead,
    QuotationCreateRequest,
    QuotationDetailRead,
    ServiceAvailabilityRead,
    ServiceAvailabilityUpsertRequest,
    ServiceCreateRequest,
    ServiceInquiryRead,
    ServicePackageCreateRequest,
    ServicePackageDetailRead,
    ServiceUpdateRequest,
    TransactionDetailRead,
    VendorDashboardSummaryRead,
    VendorPayoutSummaryRead,
)
from app.services.marketplace_workflow_service import MarketplaceWorkflowService
from app.services.payment_service import PaymentService

router = APIRouter(prefix="/api/vendor", tags=["Approved Vendor Portal"])

VendorActor = Annotated[tuple[User, VendorProfile], Depends(require_approved_vendor)]
WorkflowDep = Annotated[MarketplaceWorkflowService, Depends(get_workflow_service)]
PaymentDep = Annotated[PaymentService, Depends(get_payment_service)]


@router.get("/dashboard", response_model=VendorDashboardSummaryRead)
def get_vendor_dashboard(
    actor: VendorActor,
    service: WorkflowDep,
) -> VendorDashboardSummaryRead:
    _, vendor = actor
    return service.get_vendor_dashboard_summary(vendor)


@router.get("/services", response_model=list[MarketplaceServiceDetailRead])
def list_vendor_services(
    actor: VendorActor,
    service: WorkflowDep,
) -> list[MarketplaceServiceDetailRead]:
    _, vendor = actor
    return service.list_vendor_services(vendor)


@router.post(
    "/services",
    response_model=MarketplaceServiceDetailRead,
    status_code=status.HTTP_201_CREATED,
)
def create_vendor_service(
    payload: ServiceCreateRequest,
    actor: VendorActor,
    service: WorkflowDep,
) -> MarketplaceServiceDetailRead:
    _, vendor = actor
    return service.create_vendor_service(vendor, payload)


@router.patch("/services/{service_id}", response_model=MarketplaceServiceDetailRead)
def update_vendor_service(
    service_id: uuid.UUID,
    payload: ServiceUpdateRequest,
    actor: VendorActor,
    service: WorkflowDep,
) -> MarketplaceServiceDetailRead:
    _, vendor = actor
    return service.update_vendor_service(vendor, service_id, payload)


@router.post(
    "/services/{service_id}/packages",
    response_model=ServicePackageDetailRead,
    status_code=status.HTTP_201_CREATED,
)
def create_vendor_package(
    service_id: uuid.UUID,
    payload: ServicePackageCreateRequest,
    actor: VendorActor,
    service: WorkflowDep,
) -> ServicePackageDetailRead:
    _, vendor = actor
    return service.create_vendor_package(vendor, service_id, payload)


@router.put(
    "/services/{service_id}/availability",
    response_model=ServiceAvailabilityRead,
)
def upsert_service_availability(
    service_id: uuid.UUID,
    payload: ServiceAvailabilityUpsertRequest,
    actor: VendorActor,
    service: WorkflowDep,
) -> ServiceAvailabilityRead:
    _, vendor = actor
    return service.upsert_service_availability(vendor, service_id, payload)


@router.get("/inquiries", response_model=list[ServiceInquiryRead])
def list_vendor_inquiries(
    actor: VendorActor,
    service: WorkflowDep,
) -> list[ServiceInquiryRead]:
    _, vendor = actor
    return service.list_vendor_inquiries(vendor)


@router.post(
    "/inquiries/{inquiry_id}/quotations",
    response_model=QuotationDetailRead,
    status_code=status.HTTP_201_CREATED,
)
def submit_quotation(
    inquiry_id: uuid.UUID,
    payload: QuotationCreateRequest,
    actor: VendorActor,
    service: WorkflowDep,
) -> QuotationDetailRead:
    _, vendor = actor
    return service.submit_quotation(vendor, inquiry_id, payload)


@router.get("/bookings", response_model=list[BookingDetailRead])
def list_vendor_bookings(
    actor: VendorActor,
    service: WorkflowDep,
) -> list[BookingDetailRead]:
    _, vendor = actor
    return service.list_vendor_bookings(vendor)


@router.patch("/bookings/{booking_id}/status", response_model=BookingDetailRead)
def update_vendor_booking_status(
    booking_id: uuid.UUID,
    payload: BookingStatusUpdateRequest,
    actor: VendorActor,
    service: WorkflowDep,
) -> BookingDetailRead:
    user, vendor = actor
    return service.update_vendor_booking_status(vendor, user, booking_id, payload)


@router.get("/transactions", response_model=list[TransactionDetailRead])
def list_vendor_transactions(
    actor: VendorActor,
    payment_service: PaymentDep,
) -> list[TransactionDetailRead]:
    _, vendor = actor
    return payment_service.list_vendor_transactions(vendor)


@router.get("/payouts", response_model=list[PayoutDetailRead])
def list_vendor_payouts(
    actor: VendorActor,
    payment_service: PaymentDep,
) -> list[PayoutDetailRead]:
    _, vendor = actor
    return payment_service.list_vendor_payouts(vendor)


@router.get("/payouts/summary", response_model=VendorPayoutSummaryRead)
def get_vendor_payout_summary(
    actor: VendorActor,
    payment_service: PaymentDep,
) -> VendorPayoutSummaryRead:
    _, vendor = actor
    return payment_service.get_vendor_payout_summary(vendor)
