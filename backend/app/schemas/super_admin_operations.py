from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import Field

from app.models.base import (
    PaymentStatus,
    PayoutStatus,
    RefundStatus,
    TicketPriority,
    TicketStatus,
    TransactionType,
)
from app.schemas.super_admin import CamelModel


class SuperAdminOverviewRead(CamelModel):
    total_customers: int
    verified_customers: int
    unverified_customers: int
    pending_verification_customers: int
    suspended_or_restricted_customers: int
    active_vendors: int
    pending_vendor_applications: int
    total_services: int
    active_services: int
    pending_review_services: int
    requires_revision_services: int
    rejected_or_suspended_services: int
    total_inquiries: int
    total_bookings: int
    confirmed_or_completed_bookings: int
    total_transactions: int
    settled_transactions: int
    gross_transaction_volume: Decimal
    total_platform_commission: Decimal
    pending_payout_count: int
    pending_payout_amount: Decimal
    paid_payout_amount: Decimal
    open_support_tickets: int
    open_complaints: int
    open_admin_support_requests: int
    generated_at: datetime


class SuperAdminTransactionMonitorItemRead(CamelModel):
    id: uuid.UUID
    transaction_reference: str
    booking_id: uuid.UUID
    booking_reference: str
    booking_type: str
    service_title: str | None = None
    vendor_id: uuid.UUID
    vendor_business_name: str
    customer_display_name: str
    transaction_type: TransactionType
    gross_amount: Decimal
    platform_fee_amount: Decimal
    commission_rate_percent: Decimal
    gateway_fee_amount: Decimal
    vendor_payable_amount: Decimal
    currency: str
    payment_status: PaymentStatus
    payment_method: str | None = None
    gateway_name: str | None = None
    created_at: datetime


class SuperAdminTransactionMonitorPageRead(CamelModel):
    items: list[SuperAdminTransactionMonitorItemRead]
    total: int
    page: int
    page_size: int
    total_settled_gross: Decimal
    total_platform_commission: Decimal


class SuperAdminPayoutMonitorItemRead(CamelModel):
    id: uuid.UUID
    payout_reference: str
    transaction_id: uuid.UUID
    transaction_reference: str
    booking_reference: str
    vendor_id: uuid.UUID
    vendor_business_name: str
    payout_method_label: str
    gross_amount: Decimal = Decimal("0.00")
    platform_fee_amount: Decimal = Decimal("0.00")
    amount: Decimal
    currency: str
    status: PayoutStatus
    gateway_payout_reference: str | None = None
    admin_notes: str | None = None
    disbursed_by_admin_id: uuid.UUID | None = None
    disbursed_at: datetime | None = None
    created_at: datetime


class SuperAdminPayoutMonitorPageRead(CamelModel):
    items: list[SuperAdminPayoutMonitorItemRead]
    total: int
    page: int
    page_size: int
    total_pending_amount: Decimal
    total_scheduled_amount: Decimal = Decimal("0.00")
    total_paid_amount: Decimal
    total_cancelled_amount: Decimal = Decimal("0.00")


class SuperAdminManualPayoutCompleteRequest(CamelModel):
    payout_reference: str = Field(min_length=3, max_length=128)
    disbursed_at: datetime
    admin_notes: str = Field(min_length=5, max_length=1000)
    confirmed: bool = False


class SuperAdminFinancialPeriodRowRead(CamelModel):
    period_key: str
    transaction_count: int
    gross_payment_volume: Decimal
    platform_commissions_earned: Decimal
    net_vendor_earnings: Decimal
    gateway_fees_recorded: Decimal
    refunded_amount: Decimal
    completed_payout_amount: Decimal


class SuperAdminFinancialOverviewRead(CamelModel):
    currency: str = "PHP"
    start_date: date | None = None
    end_date: date | None = None
    vendor_id: uuid.UUID | None = None
    payment_status: PaymentStatus | None = None
    total_gross_payment_volume: Decimal
    total_platform_commissions_earned: Decimal
    total_net_vendor_earnings: Decimal
    total_gateway_fees_recorded: Decimal
    total_successful_payments: Decimal
    successful_payment_count: int
    total_pending_payments: Decimal
    pending_payment_count: int
    total_refunded_amounts: Decimal
    total_pending_refunds: Decimal
    pending_refund_count: int
    total_completed_refunds: Decimal
    completed_refund_count: int
    total_pending_payouts: Decimal
    pending_payout_count: int
    total_completed_payouts: Decimal
    completed_payout_count: int
    total_cancelled_payouts: Decimal
    cancelled_payout_count: int
    daily_summaries: list[SuperAdminFinancialPeriodRowRead]
    monthly_summaries: list[SuperAdminFinancialPeriodRowRead]
    generated_at: datetime


class SuperAdminSupportRequestRead(CamelModel):
    id: uuid.UUID
    request_reference: str
    submitted_by_admin_id: uuid.UUID
    submitted_by_name: str
    submitted_by_email: str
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


class SuperAdminSupportRequestPageRead(CamelModel):
    items: list[SuperAdminSupportRequestRead]
    total: int
    page: int
    page_size: int


class SuperAdminSupportRequestUpdateRequest(CamelModel):
    status: TicketStatus | None = None
    assign_to_self: bool = False
    response_notes: str | None = Field(default=None, max_length=2000)


class SuperAdminRefundDecisionRequest(CamelModel):
    approve: bool
    decision_reason: str = Field(min_length=5, max_length=1000)


class SuperAdminRefundItemRead(CamelModel):
    id: uuid.UUID
    refund_reference: str
    booking_id: uuid.UUID
    booking_reference: str
    service_title: str | None = None
    customer_id: uuid.UUID
    customer_display_name: str
    vendor_id: uuid.UUID
    vendor_business_name: str
    payment_id: uuid.UUID
    payment_reference: str
    payment_method: str | None = None
    gateway_name: str
    gateway_transaction_reference: str | None = None
    transaction_id: uuid.UUID
    amount: Decimal
    currency: str
    reason: str
    status: RefundStatus
    gateway_refund_reference: str | None = None
    decision_reason: str | None = None
    failure_reason: str | None = None
    payout_status: PayoutStatus | None = None
    reviewed_by_admin_id: uuid.UUID | None = None
    processed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class SuperAdminRefundPageRead(CamelModel):
    items: list[SuperAdminRefundItemRead]
    total: int
    page: int
    page_size: int
    pending_count: int
