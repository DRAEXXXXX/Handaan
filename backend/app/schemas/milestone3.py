import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.base import (
    BookingStatus,
    BookingType,
    EventStatus,
    EventType,
    InquiryStatus,
    PaymentMethodType,
    PaymentStatus,
    PayoutStatus,
    PricingMethod,
    QuotationStatus,
    RefundStatus,
    ServiceStatus,
    TransactionType,
)


class ServiceCategoryDetailRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    description: str | None


class ServicePackageDetailRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    service_id: uuid.UUID
    package_name: str
    description: str
    included_items: list[str]
    exclusions: list[str]
    price: Decimal
    is_active: bool


class ServicePricingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    pricing_method: PricingMethod
    base_amount: Decimal
    currency: str
    unit_label: str
    min_units: int | None
    max_units: int | None


class ServiceAvailabilityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    service_id: uuid.UUID
    available_date: date
    start_time: time | None
    end_time: time | None
    is_available: bool
    notes: str | None


class ServiceImageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    storage_reference: str
    caption: str | None
    sort_order: int
    is_primary: bool


class VendorSummaryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_name: str
    business_entity_type: str
    service_coverage: str
    average_rating: Decimal
    total_reviews: int
    is_active: bool


class MarketplaceServiceDetailRead(BaseModel):
    id: uuid.UUID
    vendor_id: uuid.UUID
    category_id: uuid.UUID
    category_name: str
    category_slug: str
    vendor_business_name: str
    vendor_rating: Decimal
    vendor_review_count: int
    name: str
    description: str
    specialty: str
    starting_price: Decimal
    pricing_method: PricingMethod
    status: ServiceStatus
    service_coverage: str
    additional_requirements: str | None
    supports_direct_booking: bool
    packages: list[ServicePackageDetailRead]
    pricing_tiers: list[ServicePricingRead]
    availabilities: list[ServiceAvailabilityRead]
    images: list[ServiceImageRead]


class EventInlineCreate(BaseModel):
    event_type: EventType
    custom_event_type: str | None = Field(default=None, max_length=100)
    event_name: str = Field(min_length=2, max_length=200)
    event_date: date
    expected_attendees: int = Field(ge=1, le=50000)
    venue_name: str | None = Field(default=None, max_length=200)
    city: str = Field(default="Metro Manila", min_length=2, max_length=120)
    province: str = Field(default="NCR", min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)


class EventSummaryRead(BaseModel):
    id: uuid.UUID
    event_type: EventType
    event_name: str
    event_date: date
    expected_attendees: int
    status: EventStatus
    location_summary: str


class InquiryServiceRequestInput(BaseModel):
    service_id: uuid.UUID | None = None
    service_category_name: str = Field(min_length=2, max_length=120)
    notes: str | None = Field(default=None, max_length=1000)


class InquiryCreateRequest(BaseModel):
    event_id: uuid.UUID | None = None
    event: EventInlineCreate | None = None
    event_type: EventType | None = None
    event_date: date | None = None
    event_location_summary: str = Field(min_length=2, max_length=300)
    requested_categories: list[str] = Field(min_length=1, max_length=10)
    requested_services: list[InquiryServiceRequestInput] = Field(default_factory=list)
    budget_amount: Decimal | None = Field(default=None, gt=0)
    description: str = Field(min_length=5, max_length=3000)


class InquiryServiceItemRead(BaseModel):
    id: uuid.UUID
    service_id: uuid.UUID | None
    service_name: str | None
    service_category_name: str
    notes: str | None


class QuotationItemInput(BaseModel):
    service_id: uuid.UUID | None = None
    item_name: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    quantity: int = Field(default=1, ge=1, le=10000)
    unit_price: Decimal = Field(gt=0)


class QuotationCreateRequest(BaseModel):
    items: list[QuotationItemInput] = Field(min_length=1, max_length=30)
    additional_charges: Decimal = Field(default=Decimal("0.00"), ge=0)
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    valid_until: date
    terms_and_conditions: str | None = Field(default=None, max_length=3000)


class QuotationItemDetailRead(BaseModel):
    id: uuid.UUID
    service_id: uuid.UUID | None
    item_name: str
    description: str | None
    quantity: int
    unit_price: Decimal
    line_total: Decimal


class QuotationDetailRead(BaseModel):
    id: uuid.UUID
    inquiry_id: uuid.UUID
    vendor_id: uuid.UUID
    vendor_business_name: str
    quotation_reference: str
    subtotal_amount: Decimal
    additional_charges: Decimal
    discount_amount: Decimal
    total_amount: Decimal
    currency: str
    valid_until: date
    terms_and_conditions: str | None
    status: QuotationStatus
    booking_id: uuid.UUID | None
    items: list[QuotationItemDetailRead]


class ServiceInquiryRead(BaseModel):
    id: uuid.UUID
    customer_id: uuid.UUID
    customer_name: str
    event_id: uuid.UUID | None
    event_name: str | None
    event_type: EventType
    requested_categories: list[str]
    event_date: date
    event_location_summary: str
    budget_amount: Decimal | None
    description: str
    status: InquiryStatus
    submitted_at: datetime | None
    requested_services: list[InquiryServiceItemRead]
    quotations: list[QuotationDetailRead]


class DirectBookingCreateRequest(BaseModel):
    service_id: uuid.UUID
    service_package_id: uuid.UUID | None = None
    event_id: uuid.UUID | None = None
    event: EventInlineCreate | None = None
    service_date: date
    quantity: int = Field(default=1, ge=1, le=5000)
    requirement_notes: str | None = Field(default=None, max_length=1000)


class BookingStatusUpdateRequest(BaseModel):
    new_status: BookingStatus
    reason: str | None = Field(default=None, max_length=500)


class BookingStatusHistoryRead(BaseModel):
    id: uuid.UUID
    previous_status: BookingStatus | None
    new_status: BookingStatus
    reason: str | None
    changed_at: datetime


class BookingDetailRead(BaseModel):
    id: uuid.UUID
    booking_reference: str
    booking_type: BookingType
    customer_id: uuid.UUID
    customer_name: str
    vendor_id: uuid.UUID
    vendor_business_name: str
    service_id: uuid.UUID
    service_name: str
    service_package_id: uuid.UUID | None
    service_package_name: str | None
    event_id: uuid.UUID
    event_name: str
    accepted_quotation_id: uuid.UUID | None
    quotation_reference: str | None
    booked_at: datetime
    service_date: date
    agreed_amount: Decimal
    currency: str
    payment_status: PaymentStatus
    booking_status: BookingStatus
    cancellation_reason: str | None
    latest_payment_id: uuid.UUID | None
    latest_payment_url: str | None
    status_history: list[BookingStatusHistoryRead]


class PaymentInitiateRequest(BaseModel):
    payment_method: PaymentMethodType = PaymentMethodType.XENDIT_QRPH


class PaymentSessionRead(BaseModel):
    payment_id: uuid.UUID
    transaction_id: uuid.UUID
    booking_id: uuid.UUID
    payment_reference: str
    gateway_name: str
    gateway_transaction_reference: str | None
    checkout_url: str | None
    amount: Decimal
    currency: str
    status: PaymentStatus
    platform_fee_rate_percent: Decimal
    platform_fee_amount: Decimal
    vendor_payable_amount: Decimal
    paid_at: datetime | None


class TransactionDetailRead(BaseModel):
    id: uuid.UUID
    transaction_reference: str
    booking_id: uuid.UUID
    booking_reference: str
    booking_type: BookingType
    service_name: str
    customer_id: uuid.UUID
    vendor_id: uuid.UUID
    vendor_business_name: str
    transaction_type: TransactionType
    gross_amount: Decimal
    platform_fee_rate_percent: Decimal
    platform_fee_amount: Decimal
    gateway_fee_amount: Decimal | None
    vendor_payable_amount: Decimal
    currency: str
    payment_status: PaymentStatus
    latest_payment_id: uuid.UUID | None
    latest_payment_reference: str | None
    latest_checkout_url: str | None
    payout_status: PayoutStatus | None
    created_at: datetime


class PayoutDetailRead(BaseModel):
    id: uuid.UUID
    vendor_id: uuid.UUID
    transaction_id: uuid.UUID
    transaction_reference: str
    booking_reference: str | None = None
    payout_reference: str
    gateway_payout_reference: str | None = None
    amount: Decimal
    currency: str
    status: PayoutStatus
    admin_notes: str | None = None
    disbursed_at: datetime | None
    created_at: datetime


class VendorPayoutSummaryRead(BaseModel):
    vendor_id: uuid.UUID
    currency: str = "PHP"
    total_gross_earnings: Decimal
    total_platform_commission: Decimal
    total_net_earnings: Decimal
    pending_payout_amount: Decimal
    scheduled_payout_amount: Decimal
    completed_payout_amount: Decimal
    cancelled_payout_amount: Decimal
    payout_count: int


class MaskedPayoutAccountRead(BaseModel):
    payout_method: str
    masked_account_number: str | None
    verification_status: str


class VendorDashboardSummaryRead(BaseModel):
    vendor_id: uuid.UUID
    business_name: str
    service_coverage: str
    average_rating: Decimal
    total_reviews: int
    active_services_count: int
    total_services_count: int
    open_inquiries_count: int
    active_bookings_count: int
    completed_bookings_count: int
    settled_gross_amount: Decimal
    pending_payout_amount: Decimal
    platform_fee_rate_percent: Decimal
    payout_accounts: list[MaskedPayoutAccountRead]


class ServiceCreateRequest(BaseModel):
    category_id: uuid.UUID
    name: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=10, max_length=4000)
    specialty: str = Field(min_length=2, max_length=120)
    starting_price: Decimal = Field(gt=0)
    pricing_method: PricingMethod = PricingMethod.FIXED
    service_coverage: str = Field(min_length=2, max_length=300)
    additional_requirements: str | None = Field(default=None, max_length=2000)
    status: ServiceStatus = ServiceStatus.PENDING_REVIEW


class ServiceUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, min_length=10, max_length=4000)
    specialty: str | None = Field(default=None, min_length=2, max_length=120)
    starting_price: Decimal | None = Field(default=None, gt=0)
    pricing_method: PricingMethod | None = None
    service_coverage: str | None = Field(default=None, min_length=2, max_length=300)
    additional_requirements: str | None = Field(default=None, max_length=2000)
    status: ServiceStatus | None = None


class ServicePackageCreateRequest(BaseModel):
    package_name: str = Field(min_length=2, max_length=160)
    description: str = Field(min_length=5, max_length=2000)
    included_items: list[str] = Field(default_factory=list, max_length=30)
    exclusions: list[str] = Field(default_factory=list, max_length=30)
    price: Decimal = Field(gt=0)
    is_active: bool = True


class ServiceAvailabilityUpsertRequest(BaseModel):
    available_date: date
    is_available: bool = True
    start_time: time | None = None
    end_time: time | None = None
    notes: str | None = Field(default=None, max_length=255)


class WebhookProcessResult(BaseModel):
    status: str
    gateway_event_id: str
    payment_id: uuid.UUID | None = None
    payment_status: PaymentStatus | None = None
    booking_status: BookingStatus | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class RefundRequestCreate(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)


class RefundDetailRead(BaseModel):
    id: uuid.UUID
    refund_reference: str
    booking_id: uuid.UUID
    booking_reference: str
    service_name: str
    payment_id: uuid.UUID
    transaction_id: uuid.UUID
    amount: Decimal
    currency: str
    reason: str
    status: RefundStatus
    gateway_refund_reference: str | None = None
    decision_reason: str | None = None
    failure_reason: str | None = None
    processed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
