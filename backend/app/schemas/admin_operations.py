from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.base import (
    AccountStatus,
    ComplaintStatus,
    ContactKind,
    DocumentType,
    PricingMethod,
    RestrictionType,
    ReviewDecision,
    ServiceStatus,
    TicketPriority,
    TicketStatus,
    VendorApplicationStatus,
    VerificationStatus,
)

ReviewActionLiteral = Literal[
    "mark_under_review",
    "approve",
    "reject",
    "request_additional_info",
]

ServiceModerationActionLiteral = Literal[
    "approve",
    "request_revision",
    "reject",
    "suspend",
]


class AccountRestrictionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    issued_by_admin_id: uuid.UUID
    restriction_type: RestrictionType
    reason: str
    starts_at: datetime
    ends_at: datetime | None
    is_active: bool


class AccountRestrictionCreateRequest(BaseModel):
    restriction_type: RestrictionType
    reason: str = Field(min_length=5, max_length=1000)
    ends_at: datetime | None = None


class RestrictionLiftRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class VerificationReviewHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    reviewer_admin_id: uuid.UUID
    decision: ReviewDecision
    reason: str | None
    reviewed_at: datetime


class AdminCustomerSummaryRead(BaseModel):
    user_id: uuid.UUID
    email: str
    username: str
    full_name: str
    account_status: AccountStatus
    verification_status: VerificationStatus
    is_approved_vendor: bool
    active_restrictions_count: int
    bookings_count: int
    created_at: datetime


class AdminCustomerPageRead(BaseModel):
    items: list[AdminCustomerSummaryRead]
    page: int
    page_size: int
    total: int
    has_more: bool


class AdminCustomerDetailRead(BaseModel):
    user_id: uuid.UUID
    email: str
    username: str
    first_name: str
    last_name: str
    account_status: AccountStatus
    email_verified: bool
    phone_verified: bool
    verification_status: VerificationStatus
    is_approved_vendor: bool
    bookings_count: int
    inquiries_count: int
    latest_verification_id: uuid.UUID | None
    verification_history: list[VerificationReviewHistoryRead]
    restrictions: list[AccountRestrictionRead]
    created_at: datetime


class CustomerRecoveryResponse(BaseModel):
    user_id: uuid.UUID
    email: str
    reset_requested: bool
    message: str


class VerificationContactRead(BaseModel):
    contact_kind: ContactKind
    phone_number: str
    network_provider: str | None
    is_verified: bool


class VerificationAddressRead(BaseModel):
    address_type: str
    street_line: str
    barangay: str | None
    city: str
    province: str
    postal_code: str | None
    country: str


class VerificationDocumentRead(BaseModel):
    id: uuid.UUID
    document_type: DocumentType
    document_number_masked: str | None
    storage_reference: str
    file_name: str
    mime_type: str | None
    file_size_bytes: int


class AdminVerificationQueueItemRead(BaseModel):
    verification_id: uuid.UUID
    user_id: uuid.UUID
    customer_name: str
    email: str
    verification_status: VerificationStatus
    submitted_at: datetime | None
    reviewed_at: datetime | None


class AdminVerificationQueuePageRead(BaseModel):
    items: list[AdminVerificationQueueItemRead]
    page: int
    page_size: int
    total: int
    has_more: bool


class AdminVerificationDetailRead(BaseModel):
    verification_id: uuid.UUID
    user_id: uuid.UUID
    firebase_uid: str | None = None
    customer_name: str
    email: str
    username: str
    verification_status: VerificationStatus
    face_verification_reference: str | None
    face_verification_result: str | None
    rejection_reason: str | None
    submitted_at: datetime | None
    reviewed_at: datetime | None
    contacts: list[VerificationContactRead]
    addresses: list[VerificationAddressRead]
    identity_documents: list[VerificationDocumentRead]
    review_history: list[VerificationReviewHistoryRead]


class AdminVerificationDecisionRequest(BaseModel):
    action: ReviewActionLiteral
    reason: str | None = Field(default=None, max_length=1500)


class VendorReviewHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    reviewer_admin_id: uuid.UUID
    decision: ReviewDecision
    reason: str | None
    reviewed_at: datetime


class VendorBusinessDetailsRead(BaseModel):
    legal_business_name: str
    business_entity_type: str
    business_address: str
    operating_address: str
    service_coverage: str
    years_in_operation: int
    number_of_staff: int


class VendorContactRead(BaseModel):
    contact_kind: ContactKind
    full_name: str
    role_title: str
    main_phone: str
    backup_phone: str
    email: str


class VendorPermitRead(BaseModel):
    id: uuid.UUID
    permit_type: str
    permit_number_masked: str | None
    storage_reference: str
    file_name: str
    file_size_bytes: int


class VendorPayoutSummaryRead(BaseModel):
    payout_method: str
    account_holder: str
    masked_account_number: str | None
    verification_status: VerificationStatus


class AdminVendorApplicationQueueItemRead(BaseModel):
    application_id: uuid.UUID
    user_id: uuid.UUID
    applicant_name: str
    business_name: str
    service_categories: list[str]
    application_status: VendorApplicationStatus
    submitted_at: datetime | None
    reviewed_at: datetime | None


class AdminVendorApplicationQueuePageRead(BaseModel):
    items: list[AdminVendorApplicationQueueItemRead]
    page: int
    page_size: int
    total: int
    has_more: bool


class AdminVendorApplicationDetailRead(BaseModel):
    application_id: uuid.UUID
    user_id: uuid.UUID
    firebase_uid: str | None = None
    applicant_name: str
    applicant_email: str
    applicant_verification_status: VerificationStatus
    application_status: VendorApplicationStatus
    service_categories: list[str]
    service_specialties: list[str]
    service_descriptions: str | None
    portfolio_references: list[dict]
    tax_identification_masked: str | None
    tax_acknowledged: bool
    terms_accepted: bool
    rejection_reason: str | None
    submitted_at: datetime | None
    reviewed_at: datetime | None
    business_details: VendorBusinessDetailsRead | None
    contacts: list[VendorContactRead]
    permits: list[VendorPermitRead]
    payout_onboarding: VendorPayoutSummaryRead | None
    review_history: list[VendorReviewHistoryRead]


class AdminVendorApplicationDecisionRequest(BaseModel):
    action: ReviewActionLiteral
    reason: str | None = Field(default=None, max_length=1500)


class ServiceModerationHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    reviewer_admin_id: uuid.UUID
    previous_status: ServiceStatus
    new_status: ServiceStatus
    reason: str | None
    reviewed_at: datetime


class AdminServiceQueueItemRead(BaseModel):
    service_id: uuid.UUID
    vendor_id: uuid.UUID
    vendor_business_name: str
    category_name: str
    name: str
    specialty: str
    starting_price: Decimal
    pricing_method: PricingMethod
    status: ServiceStatus
    moderation_notes: str | None
    reviewed_at: datetime | None
    created_at: datetime


class AdminServiceQueuePageRead(BaseModel):
    items: list[AdminServiceQueueItemRead]
    page: int
    page_size: int
    total: int
    has_more: bool


class AdminServiceDetailRead(BaseModel):
    service_id: uuid.UUID
    vendor_id: uuid.UUID
    vendor_business_name: str
    category_name: str
    name: str
    description: str
    specialty: str
    starting_price: Decimal
    pricing_method: PricingMethod
    status: ServiceStatus
    service_coverage: str
    additional_requirements: str | None
    moderation_notes: str | None
    reviewed_by_admin_id: uuid.UUID | None
    reviewed_at: datetime | None
    packages: list[dict]
    images: list[dict]
    moderation_history: list[ServiceModerationHistoryRead]


class AdminServiceModerationRequest(BaseModel):
    decision: ServiceModerationActionLiteral
    reason: str | None = Field(default=None, max_length=1500)


class AdminSupportTicketRead(BaseModel):
    id: uuid.UUID
    ticket_reference: str
    user_id: uuid.UUID
    user_name: str
    user_email: str
    assigned_admin_id: uuid.UUID | None
    subject: str
    description: str
    priority: TicketPriority
    status: TicketStatus
    resolution_notes: str | None
    resolved_at: datetime | None
    created_at: datetime


class AdminSupportTicketPageRead(BaseModel):
    items: list[AdminSupportTicketRead]
    page: int
    page_size: int
    total: int
    has_more: bool


class AdminSupportTicketUpdateRequest(BaseModel):
    assign_to_me: bool = False
    status: TicketStatus | None = None
    resolution_notes: str | None = Field(default=None, max_length=2000)


class AdminComplaintRead(BaseModel):
    id: uuid.UUID
    booking_id: uuid.UUID | None
    booking_reference: str | None
    complainant_id: uuid.UUID
    complainant_name: str
    against_user_id: uuid.UUID | None
    against_user_name: str | None
    assigned_admin_id: uuid.UUID | None
    subject: str
    description: str
    status: ComplaintStatus
    resolution_notes: str | None
    escalated_for_refund: bool
    resolved_at: datetime | None
    created_at: datetime


class AdminComplaintPageRead(BaseModel):
    items: list[AdminComplaintRead]
    page: int
    page_size: int
    total: int
    has_more: bool


class AdminComplaintUpdateRequest(BaseModel):
    assign_to_me: bool = False
    status: ComplaintStatus | None = None
    resolution_notes: str | None = Field(default=None, max_length=2000)
    escalated_for_refund: bool | None = None


class AdminReviewRead(BaseModel):
    id: uuid.UUID
    booking_id: uuid.UUID
    booking_reference: str
    customer_id: uuid.UUID
    customer_name: str
    vendor_id: uuid.UUID
    vendor_business_name: str
    rating_score: int
    title: str | None
    comment: str | None
    is_published: bool
    moderated_by_admin_id: uuid.UUID | None
    moderation_reason: str | None
    moderated_at: datetime | None
    created_at: datetime


class AdminReviewPageRead(BaseModel):
    items: list[AdminReviewRead]
    page: int
    page_size: int
    total: int
    has_more: bool


class AdminReviewModerationRequest(BaseModel):
    is_published: bool
    reason: str = Field(min_length=3, max_length=1000)


class AdminSupportRequestCreateRequest(BaseModel):
    category: str = Field(default="operational", min_length=2, max_length=80)
    subject: str = Field(min_length=4, max_length=200)
    description: str = Field(min_length=10, max_length=3000)
    priority: TicketPriority = TicketPriority.MEDIUM


class AdminSupportRequestItemRead(BaseModel):
    id: uuid.UUID
    request_reference: str
    submitted_by_admin_id: uuid.UUID
    assigned_super_admin_id: uuid.UUID | None = None
    assigned_super_admin_name: str | None = None
    category: str
    subject: str
    description: str
    priority: TicketPriority
    status: TicketStatus
    response_notes: str | None = None
    resolved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class AdminSupportRequestPageRead(BaseModel):
    items: list[AdminSupportRequestItemRead]
    page: int
    page_size: int
    total: int
    has_more: bool
