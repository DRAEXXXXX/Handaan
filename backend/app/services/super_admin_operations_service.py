from __future__ import annotations

import csv
import io
import uuid
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.administration import AccountRestriction, AdminSupportRequest
from app.models.base import (
    AccountStatus,
    AdminRoleType,
    AdminStatus,
    AuditActionType,
    AuditSeverity,
    BookingStatus,
    ComplaintStatus,
    NotificationType,
    PaymentStatus,
    PayoutStatus,
    RefundStatus,
    ServiceStatus,
    TicketStatus,
    VendorApplicationStatus,
    VerificationStatus,
)
from app.models.bookings import Booking
from app.models.communications import Complaint, Notification, SupportTicket
from app.models.identity import Administrator, CustomerProfile, User
from app.models.inquiries import ServiceInquiry
from app.models.marketplace import Service
from app.models.transactions import Payment, Payout, Refund, Transaction
from app.models.vendors import VendorApplication, VendorPayout, VendorProfile
from app.schemas.admin_operations import (
    AdminSupportRequestCreateRequest,
    AdminSupportRequestItemRead,
    AdminSupportRequestPageRead,
)
from app.schemas.super_admin_operations import (
    SuperAdminFinancialOverviewRead,
    SuperAdminFinancialPeriodRowRead,
    SuperAdminOverviewRead,
    SuperAdminPayoutMonitorItemRead,
    SuperAdminPayoutMonitorPageRead,
    SuperAdminSupportRequestPageRead,
    SuperAdminSupportRequestRead,
    SuperAdminSupportRequestUpdateRequest,
    SuperAdminTransactionMonitorItemRead,
    SuperAdminTransactionMonitorPageRead,
)
from app.services.admin_authorization import AdminActor, AdminAuthorizationService
from app.services.audit_trail_service import AuditTrailService
from app.services.errors import AuthorizationError, NotFoundError, ValidationError


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _reference(prefix: str) -> str:
    return f"{prefix}-{_utc_now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"


class SuperAdminOperationsService:
    """Operational visibility, sanitized financial monitoring, and admin support inbox for Super Admins."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AdminAuthorizationService(session)
        self._audit = AuditTrailService(session)

    def _ensure_super_admin(self, actor: AdminActor) -> AdminActor:
        self._auth.authorize_actor(actor)
        return actor

    def _ensure_system_admin(self, actor: AdminActor) -> AdminActor:
        self._auth.authorize_system_admin(actor)
        return actor

    @staticmethod
    def _quantize_money(value: Decimal | int | float | str | None) -> Decimal:
        if value is None:
            return Decimal("0.00")
        return Decimal(str(value)).quantize(Decimal("0.01"))

    # ------------------------------------------------------------------
    # Operational Overview (real database aggregates, zero PII)
    # ------------------------------------------------------------------

    def get_operational_overview(self, actor: AdminActor) -> SuperAdminOverviewRead:
        verified = self._ensure_super_admin(actor)

        total_customers = int(
            self._session.scalar(select(func.count(CustomerProfile.id))) or 0
        )
        verified_customers = int(
            self._session.scalar(
                select(func.count(CustomerProfile.id)).where(
                    CustomerProfile.verification_status == VerificationStatus.APPROVED
                )
            )
            or 0
        )
        pending_verification_customers = int(
            self._session.scalar(
                select(func.count(CustomerProfile.id)).where(
                    CustomerProfile.verification_status.in_(
                        [
                            VerificationStatus.SUBMITTED,
                            VerificationStatus.UNDER_REVIEW,
                            VerificationStatus.REQUIRES_ADDITIONAL_INFORMATION,
                        ]
                    )
                )
            )
            or 0
        )
        unverified_customers = max(
            0, total_customers - verified_customers - pending_verification_customers
        )
        suspended_or_restricted_customers = int(
            self._session.scalar(
                select(func.count(func.distinct(User.id)))
                .outerjoin(AccountRestriction, AccountRestriction.user_id == User.id)
                .join(CustomerProfile, CustomerProfile.user_id == User.id)
                .where(
                    or_(
                        User.account_status == AccountStatus.SUSPENDED,
                        AccountRestriction.is_active.is_(True),
                    )
                )
            )
            or 0
        )

        active_vendors = int(
            self._session.scalar(
                select(func.count(VendorProfile.id)).where(
                    VendorProfile.is_active.is_(True),
                    VendorProfile.deleted_at.is_(None),
                )
            )
            or 0
        )
        pending_vendor_applications = int(
            self._session.scalar(
                select(func.count(VendorApplication.id)).where(
                    VendorApplication.application_status.in_(
                        [
                            VendorApplicationStatus.SUBMITTED,
                            VendorApplicationStatus.UNDER_REVIEW,
                            VendorApplicationStatus.REQUIRES_ADDITIONAL_INFORMATION,
                        ]
                    )
                )
            )
            or 0
        )

        total_services = int(
            self._session.scalar(
                select(func.count(Service.id)).where(Service.deleted_at.is_(None))
            )
            or 0
        )
        active_services = int(
            self._session.scalar(
                select(func.count(Service.id)).where(
                    Service.deleted_at.is_(None),
                    Service.status == ServiceStatus.ACTIVE,
                )
            )
            or 0
        )
        pending_review_services = int(
            self._session.scalar(
                select(func.count(Service.id)).where(
                    Service.deleted_at.is_(None),
                    Service.status == ServiceStatus.PENDING_REVIEW,
                )
            )
            or 0
        )
        requires_revision_services = int(
            self._session.scalar(
                select(func.count(Service.id)).where(
                    Service.deleted_at.is_(None),
                    Service.status == ServiceStatus.REQUIRES_REVISION,
                )
            )
            or 0
        )
        rejected_or_suspended_services = int(
            self._session.scalar(
                select(func.count(Service.id)).where(
                    Service.deleted_at.is_(None),
                    Service.status.in_(
                        [ServiceStatus.REJECTED, ServiceStatus.SUSPENDED]
                    ),
                )
            )
            or 0
        )

        total_inquiries = int(
            self._session.scalar(select(func.count(ServiceInquiry.id))) or 0
        )
        total_bookings = int(self._session.scalar(select(func.count(Booking.id))) or 0)
        confirmed_or_completed_bookings = int(
            self._session.scalar(
                select(func.count(Booking.id)).where(
                    Booking.booking_status.in_(
                        [
                            BookingStatus.CONFIRMED,
                            BookingStatus.IN_PROGRESS,
                            BookingStatus.COMPLETED,
                        ]
                    )
                )
            )
            or 0
        )

        total_transactions = int(
            self._session.scalar(select(func.count(Transaction.id))) or 0
        )
        settled_transactions = int(
            self._session.scalar(
                select(func.count(Transaction.id)).where(
                    Transaction.payment_status == PaymentStatus.PAID
                )
            )
            or 0
        )
        gross_transaction_volume = self._quantize_money(
            self._session.scalar(
                select(func.coalesce(func.sum(Transaction.gross_amount), 0)).where(
                    Transaction.payment_status == PaymentStatus.PAID
                )
            )
        )
        total_platform_commission = self._quantize_money(
            self._session.scalar(
                select(
                    func.coalesce(func.sum(Transaction.platform_fee_amount), 0)
                ).where(Transaction.payment_status == PaymentStatus.PAID)
            )
        )

        pending_payout_count = int(
            self._session.scalar(
                select(func.count(Payout.id)).where(
                    Payout.status.in_(
                        [
                            PayoutStatus.PENDING,
                            PayoutStatus.SCHEDULED,
                            PayoutStatus.PROCESSING,
                        ]
                    )
                )
            )
            or 0
        )
        pending_payout_amount = self._quantize_money(
            self._session.scalar(
                select(func.coalesce(func.sum(Payout.amount), 0)).where(
                    Payout.status.in_(
                        [
                            PayoutStatus.PENDING,
                            PayoutStatus.SCHEDULED,
                            PayoutStatus.PROCESSING,
                        ]
                    )
                )
            )
        )
        paid_payout_amount = self._quantize_money(
            self._session.scalar(
                select(func.coalesce(func.sum(Payout.amount), 0)).where(
                    Payout.status == PayoutStatus.PAID
                )
            )
        )

        open_support_tickets = int(
            self._session.scalar(
                select(func.count(SupportTicket.id)).where(
                    SupportTicket.status.in_(
                        [
                            TicketStatus.OPEN,
                            TicketStatus.IN_PROGRESS,
                            TicketStatus.AWAITING_USER,
                        ]
                    )
                )
            )
            or 0
        )
        open_complaints = int(
            self._session.scalar(
                select(func.count(Complaint.id)).where(
                    Complaint.status.in_(
                        [
                            ComplaintStatus.SUBMITTED,
                            ComplaintStatus.UNDER_INVESTIGATION,
                        ]
                    )
                )
            )
            or 0
        )
        open_admin_support_requests = int(
            self._session.scalar(
                select(func.count(AdminSupportRequest.id)).where(
                    AdminSupportRequest.status.in_(
                        [
                            TicketStatus.OPEN,
                            TicketStatus.IN_PROGRESS,
                            TicketStatus.AWAITING_USER,
                        ]
                    )
                )
            )
            or 0
        )

        self._audit.record_success(
            actor=verified,
            action_type=AuditActionType.DATA_ACCESS,
            severity=AuditSeverity.INFO,
            description="Viewed Super Admin operational overview metrics.",
            target_entity="platform_overview",
        )
        self._session.commit()

        return SuperAdminOverviewRead(
            total_customers=total_customers,
            verified_customers=verified_customers,
            unverified_customers=unverified_customers,
            pending_verification_customers=pending_verification_customers,
            suspended_or_restricted_customers=suspended_or_restricted_customers,
            active_vendors=active_vendors,
            pending_vendor_applications=pending_vendor_applications,
            total_services=total_services,
            active_services=active_services,
            pending_review_services=pending_review_services,
            requires_revision_services=requires_revision_services,
            rejected_or_suspended_services=rejected_or_suspended_services,
            total_inquiries=total_inquiries,
            total_bookings=total_bookings,
            confirmed_or_completed_bookings=confirmed_or_completed_bookings,
            total_transactions=total_transactions,
            settled_transactions=settled_transactions,
            gross_transaction_volume=gross_transaction_volume,
            total_platform_commission=total_platform_commission,
            pending_payout_count=pending_payout_count,
            pending_payout_amount=pending_payout_amount,
            paid_payout_amount=paid_payout_amount,
            open_support_tickets=open_support_tickets,
            open_complaints=open_complaints,
            open_admin_support_requests=open_admin_support_requests,
            generated_at=_utc_now(),
        )

    # ------------------------------------------------------------------
    # Sanitized Financial & Payout Monitoring (Zero confidential PII / bank tokens)
    # ------------------------------------------------------------------

    @staticmethod
    def _sanitize_customer_label(user: User | None) -> str:
        if user is None:
            return "Customer"
        first = (user.first_name or "").strip()
        last = (user.last_name or "").strip()
        if first and last:
            return f"{first} {last[0]}."
        if first:
            return first
        return user.username

    def list_transactions(
        self,
        actor: AdminActor,
        *,
        page: int = 1,
        page_size: int = 20,
        payment_status: PaymentStatus | None = None,
        search: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        vendor_id: uuid.UUID | None = None,
    ) -> SuperAdminTransactionMonitorPageRead:
        verified = self._ensure_super_admin(actor)
        if start_date and end_date and start_date > end_date:
            raise ValidationError("startDate cannot be after endDate.")

        stmt = (
            select(Transaction)
            .join(Booking, Booking.id == Transaction.booking_id)
            .join(VendorProfile, VendorProfile.id == Transaction.vendor_id)
            .outerjoin(Service, Service.id == Booking.service_id)
            .options(
                selectinload(Transaction.booking).selectinload(Booking.service),
                selectinload(Transaction.vendor),
                selectinload(Transaction.customer),
                selectinload(Transaction.payments),
                selectinload(Transaction.platform_fee),
            )
            .order_by(Transaction.created_at.desc())
        )
        if payment_status is not None:
            stmt = stmt.where(Transaction.payment_status == payment_status)
        if vendor_id is not None:
            stmt = stmt.where(Transaction.vendor_id == vendor_id)
        if start_date is not None:
            stmt = stmt.where(
                Transaction.created_at >= datetime.combine(start_date, time.min, tzinfo=timezone.utc)
            )
        if end_date is not None:
            stmt = stmt.where(
                Transaction.created_at < datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=timezone.utc)
            )
        if search and search.strip():
            term = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Transaction.transaction_reference.ilike(term),
                    Booking.booking_reference.ilike(term),
                    VendorProfile.business_name.ilike(term),
                    Service.name.ilike(term),
                )
            )

        rows = list(self._session.scalars(stmt).all())
        total = len(rows)
        offset = (page - 1) * page_size
        page_rows = rows[offset : offset + page_size]

        items: list[SuperAdminTransactionMonitorItemRead] = []
        for tx in page_rows:
            snapshot = tx.financial_snapshot or {}
            latest_payment: Payment | None = (
                sorted(tx.payments, key=lambda p: p.created_at, reverse=True)[0]
                if tx.payments
                else None
            )
            rate = (
                tx.platform_fee.fee_rate_percent
                if tx.platform_fee is not None
                else self._quantize_money(
                    snapshot.get("platform_fee_rate_percent") or "10.00"
                )
            )
            gateway_fee = self._quantize_money(snapshot.get("gateway_fee_amount") or "0.00")
            items.append(
                SuperAdminTransactionMonitorItemRead(
                    id=tx.id,
                    transaction_reference=tx.transaction_reference,
                    booking_id=tx.booking_id,
                    booking_reference=tx.booking.booking_reference,
                    booking_type=str(tx.booking.booking_type.value),
                    service_title=(
                        tx.booking.service.name if tx.booking.service is not None else None
                    ),
                    vendor_id=tx.vendor_id,
                    vendor_business_name=tx.vendor.business_name,
                    customer_display_name=self._sanitize_customer_label(tx.customer),
                    transaction_type=tx.transaction_type,
                    gross_amount=self._quantize_money(tx.gross_amount),
                    platform_fee_amount=self._quantize_money(tx.platform_fee_amount),
                    commission_rate_percent=self._quantize_money(rate),
                    gateway_fee_amount=gateway_fee,
                    vendor_payable_amount=self._quantize_money(tx.vendor_payable_amount),
                    currency=tx.currency,
                    payment_status=tx.payment_status,
                    payment_method=(
                        latest_payment.payment_method.value
                        if latest_payment is not None
                        else None
                    ),
                    gateway_name=(
                        latest_payment.gateway_name if latest_payment is not None else None
                    ),
                    created_at=tx.created_at,
                )
            )

        total_settled_gross = self._quantize_money(
            self._session.scalar(
                select(func.coalesce(func.sum(Transaction.gross_amount), 0)).where(
                    Transaction.payment_status == PaymentStatus.PAID
                )
            )
        )
        total_platform_commission = self._quantize_money(
            self._session.scalar(
                select(
                    func.coalesce(func.sum(Transaction.platform_fee_amount), 0)
                ).where(Transaction.payment_status == PaymentStatus.PAID)
            )
        )

        self._audit.record_success(
            actor=verified,
            action_type=AuditActionType.DATA_ACCESS,
            severity=AuditSeverity.INFO,
            description="Viewed sanitized transaction monitoring ledger.",
            target_entity="transaction",
            metadata={"page": page, "count": len(items)},
        )
        self._session.commit()

        return SuperAdminTransactionMonitorPageRead(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_settled_gross=total_settled_gross,
            total_platform_commission=total_platform_commission,
        )

    def list_payouts(
        self,
        actor: AdminActor,
        *,
        page: int = 1,
        page_size: int = 20,
        payout_status: PayoutStatus | None = None,
        vendor_id: uuid.UUID | None = None,
    ) -> SuperAdminPayoutMonitorPageRead:
        verified = self._ensure_super_admin(actor)

        stmt = (
            select(Payout)
            .options(
                selectinload(Payout.vendor).selectinload(VendorProfile.payout_accounts),
                selectinload(Payout.transaction).selectinload(Transaction.booking),
            )
            .order_by(Payout.created_at.desc())
        )
        if payout_status is not None:
            stmt = stmt.where(Payout.status == payout_status)
        if vendor_id is not None:
            stmt = stmt.where(Payout.vendor_id == vendor_id)

        rows = list(self._session.scalars(stmt).all())
        total = len(rows)
        offset = (page - 1) * page_size
        page_rows = rows[offset : offset + page_size]

        items: list[SuperAdminPayoutMonitorItemRead] = []
        for payout in page_rows:
            accounts = list(payout.vendor.payout_accounts or [])
            # Decision 5: expose high-level channel label only; never bank account, holder, TIN, or secure_payout_reference.
            channel_label = (
                accounts[0].payout_method if accounts else "Pending Payout Onboarding"
            )
            items.append(
                SuperAdminPayoutMonitorItemRead(
                    id=payout.id,
                    payout_reference=payout.payout_reference,
                    transaction_id=payout.transaction_id,
                    transaction_reference=payout.transaction.transaction_reference,
                    booking_reference=payout.transaction.booking.booking_reference,
                    vendor_id=payout.vendor_id,
                    vendor_business_name=payout.vendor.business_name,
                    payout_method_label=channel_label,
                    gross_amount=self._quantize_money(payout.transaction.gross_amount),
                    platform_fee_amount=self._quantize_money(
                        payout.transaction.platform_fee_amount
                    ),
                    amount=self._quantize_money(payout.amount),
                    currency=payout.currency,
                    status=payout.status,
                    gateway_payout_reference=payout.gateway_payout_reference,
                    admin_notes=payout.admin_notes,
                    disbursed_by_admin_id=payout.disbursed_by_admin_id,
                    disbursed_at=payout.disbursed_at,
                    created_at=payout.created_at,
                )
            )

        total_pending_amount = self._quantize_money(
            self._session.scalar(
                select(func.coalesce(func.sum(Payout.amount), 0)).where(
                    Payout.status.in_(
                        [
                            PayoutStatus.PENDING,
                            PayoutStatus.SCHEDULED,
                            PayoutStatus.PROCESSING,
                        ]
                    )
                )
            )
        )
        total_scheduled_amount = self._quantize_money(
            self._session.scalar(
                select(func.coalesce(func.sum(Payout.amount), 0)).where(
                    Payout.status == PayoutStatus.SCHEDULED
                )
            )
        )
        total_paid_amount = self._quantize_money(
            self._session.scalar(
                select(func.coalesce(func.sum(Payout.amount), 0)).where(
                    Payout.status == PayoutStatus.PAID
                )
            )
        )
        total_cancelled_amount = self._quantize_money(
            self._session.scalar(
                select(func.coalesce(func.sum(Payout.amount), 0)).where(
                    Payout.status == PayoutStatus.CANCELLED
                )
            )
        )

        self._audit.record_success(
            actor=verified,
            action_type=AuditActionType.DATA_ACCESS,
            severity=AuditSeverity.INFO,
            description="Viewed sanitized vendor payout monitoring queue.",
            target_entity="payout",
            metadata={"page": page, "count": len(items)},
        )
        self._session.commit()

        return SuperAdminPayoutMonitorPageRead(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pending_amount=total_pending_amount,
            total_scheduled_amount=total_scheduled_amount,
            total_paid_amount=total_paid_amount,
            total_cancelled_amount=total_cancelled_amount,
        )

    def get_financial_overview(
        self,
        actor: AdminActor,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        vendor_id: uuid.UUID | None = None,
        payment_status: PaymentStatus | None = None,
    ) -> SuperAdminFinancialOverviewRead:
        verified = self._ensure_super_admin(actor)
        overview = self._compute_financial_overview(
            start_date=start_date,
            end_date=end_date,
            vendor_id=vendor_id,
            payment_status=payment_status,
        )
        self._audit.record_success(
            actor=verified,
            action_type=AuditActionType.DATA_ACCESS,
            severity=AuditSeverity.INFO,
            description="Viewed Super Admin financial overview and reports.",
            target_entity="financial_overview",
            metadata={
                "startDate": start_date.isoformat() if start_date else None,
                "endDate": end_date.isoformat() if end_date else None,
                "vendorId": str(vendor_id) if vendor_id else None,
                "paymentStatus": payment_status.value if payment_status else None,
            },
        )
        self._session.commit()
        return overview

    def export_financial_report_csv(
        self,
        actor: AdminActor,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        vendor_id: uuid.UUID | None = None,
        payment_status: PaymentStatus | None = None,
    ) -> str:
        verified = self._ensure_super_admin(actor)
        overview = self._compute_financial_overview(
            start_date=start_date,
            end_date=end_date,
            vendor_id=vendor_id,
            payment_status=payment_status,
        )
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "Period",
                "Granularity",
                "Successful Transactions",
                "Gross Volume (PHP)",
                "Platform Commissions (PHP)",
                "Net Vendor Earnings (PHP)",
                "Gateway Fees Separate (PHP)",
                "Completed Refunds (PHP)",
                "Completed Payouts (PHP)",
            ]
        )
        for row in overview.daily_summaries:
            writer.writerow(
                [
                    row.period_key,
                    "daily",
                    row.transaction_count,
                    f"{row.gross_payment_volume:.2f}",
                    f"{row.platform_commissions_earned:.2f}",
                    f"{row.net_vendor_earnings:.2f}",
                    f"{row.gateway_fees_recorded:.2f}",
                    f"{row.refunded_amount:.2f}",
                    f"{row.completed_payout_amount:.2f}",
                ]
            )
        for row in overview.monthly_summaries:
            writer.writerow(
                [
                    row.period_key,
                    "monthly",
                    row.transaction_count,
                    f"{row.gross_payment_volume:.2f}",
                    f"{row.platform_commissions_earned:.2f}",
                    f"{row.net_vendor_earnings:.2f}",
                    f"{row.gateway_fees_recorded:.2f}",
                    f"{row.refunded_amount:.2f}",
                    f"{row.completed_payout_amount:.2f}",
                ]
            )
        self._audit.record_success(
            actor=verified,
            action_type=AuditActionType.DATA_ACCESS,
            severity=AuditSeverity.INFO,
            description="Exported sanitized Super Admin financial CSV report.",
            target_entity="financial_report_csv",
            metadata={
                "dailyRows": len(overview.daily_summaries),
                "monthlyRows": len(overview.monthly_summaries),
            },
        )
        self._session.commit()
        return buf.getvalue()

    def _compute_financial_overview(
        self,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        vendor_id: uuid.UUID | None = None,
        payment_status: PaymentStatus | None = None,
    ) -> SuperAdminFinancialOverviewRead:
        if start_date and end_date and start_date > end_date:
            raise ValidationError("startDate cannot be after endDate.")

        start_dt = (
            datetime.combine(start_date, time.min, tzinfo=timezone.utc)
            if start_date is not None
            else None
        )
        end_dt = (
            datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=timezone.utc)
            if end_date is not None
            else None
        )

        tx_stmt = (
            select(Transaction)
            .options(selectinload(Transaction.platform_fee))
            .order_by(Transaction.created_at.desc())
        )
        if vendor_id is not None:
            tx_stmt = tx_stmt.where(Transaction.vendor_id == vendor_id)
        if payment_status is not None:
            tx_stmt = tx_stmt.where(Transaction.payment_status == payment_status)
        if start_dt is not None:
            tx_stmt = tx_stmt.where(Transaction.created_at >= start_dt)
        if end_dt is not None:
            tx_stmt = tx_stmt.where(Transaction.created_at < end_dt)

        transactions = list(self._session.scalars(tx_stmt).all())

        refund_stmt = (
            select(Refund)
            .join(Transaction, Refund.transaction_id == Transaction.id)
            .order_by(Refund.created_at.desc())
        )
        if vendor_id is not None:
            refund_stmt = refund_stmt.where(Transaction.vendor_id == vendor_id)
        if payment_status is not None:
            refund_stmt = refund_stmt.where(Transaction.payment_status == payment_status)
        if start_dt is not None:
            refund_stmt = refund_stmt.where(Refund.created_at >= start_dt)
        if end_dt is not None:
            refund_stmt = refund_stmt.where(Refund.created_at < end_dt)
        refunds = list(self._session.scalars(refund_stmt).all())

        payout_stmt = (
            select(Payout)
            .join(Transaction, Payout.transaction_id == Transaction.id)
            .order_by(Payout.created_at.desc())
        )
        if vendor_id is not None:
            payout_stmt = payout_stmt.where(Payout.vendor_id == vendor_id)
        if payment_status is not None:
            payout_stmt = payout_stmt.where(Transaction.payment_status == payment_status)
        if start_dt is not None:
            payout_stmt = payout_stmt.where(Payout.created_at >= start_dt)
        if end_dt is not None:
            payout_stmt = payout_stmt.where(Payout.created_at < end_dt)
        payouts = list(self._session.scalars(payout_stmt).all())

        total_gross = Decimal("0.00")
        total_commission = Decimal("0.00")
        total_net = Decimal("0.00")
        total_gw_fees = Decimal("0.00")
        total_success = Decimal("0.00")
        success_count = 0
        total_pending_pay = Decimal("0.00")
        pending_pay_count = 0

        daily_buckets: dict[str, dict[str, Any]] = {}
        monthly_buckets: dict[str, dict[str, Any]] = {}

        def _bucket(container: dict[str, dict[str, Any]], key: str) -> dict[str, Any]:
            if key not in container:
                container[key] = {
                    "count": 0,
                    "gross": Decimal("0.00"),
                    "commission": Decimal("0.00"),
                    "net": Decimal("0.00"),
                    "gw_fee": Decimal("0.00"),
                    "refunded": Decimal("0.00"),
                    "payout_paid": Decimal("0.00"),
                }
            return container[key]

        for tx in transactions:
            if tx.payment_status == PaymentStatus.PAID:
                commission = (
                    tx.platform_fee.fee_amount
                    if tx.platform_fee is not None
                    else tx.platform_fee_amount
                )
                snapshot = tx.financial_snapshot if isinstance(tx.financial_snapshot, dict) else {}
                gw_fee = self._quantize_money(snapshot.get("gateway_fee_amount") or "0.00")
                total_gross += tx.gross_amount
                total_commission += commission
                total_net += tx.vendor_payable_amount
                total_gw_fees += gw_fee
                total_success += tx.gross_amount
                success_count += 1

                day_key = tx.created_at.strftime("%Y-%m-%d")
                month_key = tx.created_at.strftime("%Y-%m")
                for b in (_bucket(daily_buckets, day_key), _bucket(monthly_buckets, month_key)):
                    b["count"] += 1
                    b["gross"] += tx.gross_amount
                    b["commission"] += commission
                    b["net"] += tx.vendor_payable_amount
                    b["gw_fee"] += gw_fee
            elif tx.payment_status in {PaymentStatus.PENDING, PaymentStatus.PROCESSING}:
                total_pending_pay += tx.gross_amount
                pending_pay_count += 1

        total_pending_refunds = Decimal("0.00")
        pending_refund_count = 0
        total_completed_refunds = Decimal("0.00")
        completed_refund_count = 0

        for ref in refunds:
            if ref.status in {RefundStatus.REQUESTED, RefundStatus.PROCESSING}:
                total_pending_refunds += ref.amount
                pending_refund_count += 1
            elif ref.status == RefundStatus.COMPLETED:
                total_completed_refunds += ref.amount
                completed_refund_count += 1
                ref_dt = ref.processed_at or ref.created_at
                day_key = ref_dt.strftime("%Y-%m-%d")
                month_key = ref_dt.strftime("%Y-%m")
                for b in (_bucket(daily_buckets, day_key), _bucket(monthly_buckets, month_key)):
                    b["refunded"] += ref.amount

        total_pending_payouts = Decimal("0.00")
        pending_payout_count = 0
        total_completed_payouts = Decimal("0.00")
        completed_payout_count = 0
        total_cancelled_payouts = Decimal("0.00")
        cancelled_payout_count = 0

        for po in payouts:
            if po.status in {
                PayoutStatus.PENDING,
                PayoutStatus.SCHEDULED,
                PayoutStatus.PROCESSING,
            }:
                total_pending_payouts += po.amount
                pending_payout_count += 1
            elif po.status == PayoutStatus.PAID:
                total_completed_payouts += po.amount
                completed_payout_count += 1
                po_dt = po.disbursed_at or po.created_at
                day_key = po_dt.strftime("%Y-%m-%d")
                month_key = po_dt.strftime("%Y-%m")
                for b in (_bucket(daily_buckets, day_key), _bucket(monthly_buckets, month_key)):
                    b["payout_paid"] += po.amount
            elif po.status == PayoutStatus.CANCELLED:
                total_cancelled_payouts += po.amount
                cancelled_payout_count += 1

        def _serialize_buckets(container: dict[str, dict[str, Any]]) -> list[SuperAdminFinancialPeriodRowRead]:
            return [
                SuperAdminFinancialPeriodRowRead(
                    period_key=k,
                    transaction_count=v["count"],
                    gross_payment_volume=self._quantize_money(v["gross"]),
                    platform_commissions_earned=self._quantize_money(v["commission"]),
                    net_vendor_earnings=self._quantize_money(v["net"]),
                    gateway_fees_recorded=self._quantize_money(v["gw_fee"]),
                    refunded_amount=self._quantize_money(v["refunded"]),
                    completed_payout_amount=self._quantize_money(v["payout_paid"]),
                )
                for k, v in sorted(container.items(), reverse=True)
            ]

        return SuperAdminFinancialOverviewRead(
            currency="PHP",
            start_date=start_date,
            end_date=end_date,
            vendor_id=vendor_id,
            payment_status=payment_status,
            total_gross_payment_volume=self._quantize_money(total_gross),
            total_platform_commissions_earned=self._quantize_money(total_commission),
            total_net_vendor_earnings=self._quantize_money(total_net),
            total_gateway_fees_recorded=self._quantize_money(total_gw_fees),
            total_successful_payments=self._quantize_money(total_success),
            successful_payment_count=success_count,
            total_pending_payments=self._quantize_money(total_pending_pay),
            pending_payment_count=pending_pay_count,
            total_refunded_amounts=self._quantize_money(total_completed_refunds),
            total_pending_refunds=self._quantize_money(total_pending_refunds),
            pending_refund_count=pending_refund_count,
            total_completed_refunds=self._quantize_money(total_completed_refunds),
            completed_refund_count=completed_refund_count,
            total_pending_payouts=self._quantize_money(total_pending_payouts),
            pending_payout_count=pending_payout_count,
            total_completed_payouts=self._quantize_money(total_completed_payouts),
            completed_payout_count=completed_payout_count,
            total_cancelled_payouts=self._quantize_money(total_cancelled_payouts),
            cancelled_payout_count=cancelled_payout_count,
            daily_summaries=_serialize_buckets(daily_buckets),
            monthly_summaries=_serialize_buckets(monthly_buckets),
            generated_at=datetime.now(timezone.utc),
        )

    # ------------------------------------------------------------------
    # Administrative Support Requests (System Admin -> Super Admin)
    # ------------------------------------------------------------------

    @staticmethod
    def _serialize_sys_support_request(
        row: AdminSupportRequest,
    ) -> AdminSupportRequestItemRead:
        assigned_name = (
            row.assigned_super_admin.user.full_name
            if row.assigned_super_admin is not None
            and row.assigned_super_admin.user is not None
            else None
        )
        return AdminSupportRequestItemRead(
            id=row.id,
            request_reference=row.request_reference,
            submitted_by_admin_id=row.submitted_by_admin_id,
            assigned_super_admin_id=row.assigned_super_admin_id,
            assigned_super_admin_name=assigned_name,
            category=row.category,
            subject=row.subject,
            description=row.description,
            priority=row.priority,
            status=row.status,
            response_notes=row.response_notes,
            resolved_at=row.resolved_at,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    @staticmethod
    def _serialize_super_support_request(
        row: AdminSupportRequest,
    ) -> SuperAdminSupportRequestRead:
        submitter = row.submitted_by_admin.user
        assigned_name = (
            row.assigned_super_admin.user.full_name
            if row.assigned_super_admin is not None
            and row.assigned_super_admin.user is not None
            else None
        )
        return SuperAdminSupportRequestRead(
            id=row.id,
            request_reference=row.request_reference,
            submitted_by_admin_id=row.submitted_by_admin_id,
            submitted_by_name=submitter.full_name,
            submitted_by_email=submitter.email,
            assigned_super_admin_id=row.assigned_super_admin_id,
            assigned_super_admin_name=assigned_name,
            category=row.category,
            subject=row.subject,
            description=row.description,
            priority=row.priority,
            status=row.status,
            response_notes=row.response_notes,
            resolved_at=row.resolved_at,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def submit_admin_support_request(
        self,
        actor: AdminActor,
        payload: AdminSupportRequestCreateRequest,
    ) -> AdminSupportRequestItemRead:
        verified = self._ensure_system_admin(actor)

        req = AdminSupportRequest(
            request_reference=_reference("ASR"),
            submitted_by_admin_id=verified.admin_id,
            category=payload.category.strip(),
            subject=payload.subject.strip(),
            description=payload.description.strip(),
            priority=payload.priority,
            status=TicketStatus.OPEN,
        )
        self._session.add(req)
        self._session.flush()

        # Notify active Super Admins
        super_admins = list(
            self._session.scalars(
                select(Administrator).where(
                    Administrator.admin_role == AdminRoleType.SUPER_ADMIN,
                    Administrator.status == AdminStatus.ACTIVE,
                    Administrator.deleted_at.is_(None),
                )
            ).all()
        )
        for sa in super_admins:
            self._session.add(
                Notification(
                    user_id=sa.user_id,
                    notification_type=NotificationType.ADMIN_NOTICE,
                    title=f"New Admin Support Request ({req.request_reference})",
                    body=f"{verified.user_name} submitted: {req.subject}",
                    reference_entity="admin_support_request",
                    reference_id=str(req.id),
                )
            )

        self._audit.record_success(
            actor=verified,
            action_type=AuditActionType.ADMINISTRATIVE_ACTION,
            severity=AuditSeverity.INFO,
            description=f"Submitted administrative support request {req.request_reference}.",
            target_entity="admin_support_request",
            target_id=str(req.id),
            metadata={"category": req.category, "priority": req.priority.value},
        )
        self._session.commit()

        loaded = self._session.scalar(
            select(AdminSupportRequest)
            .options(
                selectinload(AdminSupportRequest.assigned_super_admin).selectinload(
                    Administrator.user
                )
            )
            .where(AdminSupportRequest.id == req.id)
        )
        assert loaded is not None
        return self._serialize_sys_support_request(loaded)

    def list_my_admin_support_requests(
        self,
        actor: AdminActor,
        *,
        page: int = 1,
        page_size: int = 20,
        status: TicketStatus | None = None,
    ) -> AdminSupportRequestPageRead:
        verified = self._ensure_system_admin(actor)

        stmt = (
            select(AdminSupportRequest)
            .options(
                selectinload(AdminSupportRequest.assigned_super_admin).selectinload(
                    Administrator.user
                )
            )
            .where(AdminSupportRequest.submitted_by_admin_id == verified.admin_id)
            .order_by(AdminSupportRequest.created_at.desc())
        )
        if status is not None:
            stmt = stmt.where(AdminSupportRequest.status == status)

        rows = list(self._session.scalars(stmt).all())
        total = len(rows)
        offset = (page - 1) * page_size
        page_rows = rows[offset : offset + page_size]

        return AdminSupportRequestPageRead(
            items=[self._serialize_sys_support_request(row) for row in page_rows],
            page=page,
            page_size=page_size,
            total=total,
            has_more=(offset + len(page_rows)) < total,
        )

    def list_super_admin_support_requests(
        self,
        actor: AdminActor,
        *,
        page: int = 1,
        page_size: int = 20,
        status: TicketStatus | None = None,
    ) -> SuperAdminSupportRequestPageRead:
        self._ensure_super_admin(actor)

        stmt = (
            select(AdminSupportRequest)
            .options(
                selectinload(AdminSupportRequest.submitted_by_admin).selectinload(
                    Administrator.user
                ),
                selectinload(AdminSupportRequest.assigned_super_admin).selectinload(
                    Administrator.user
                ),
            )
            .order_by(AdminSupportRequest.created_at.desc())
        )
        if status is not None:
            stmt = stmt.where(AdminSupportRequest.status == status)

        rows = list(self._session.scalars(stmt).all())
        total = len(rows)
        offset = (page - 1) * page_size
        page_rows = rows[offset : offset + page_size]

        return SuperAdminSupportRequestPageRead(
            items=[self._serialize_super_support_request(row) for row in page_rows],
            total=total,
            page=page,
            page_size=page_size,
        )

    def update_support_request(
        self,
        actor: AdminActor,
        request_id: uuid.UUID,
        payload: SuperAdminSupportRequestUpdateRequest,
    ) -> SuperAdminSupportRequestRead:
        verified = self._ensure_super_admin(actor)

        req = self._session.scalar(
            select(AdminSupportRequest)
            .options(
                selectinload(AdminSupportRequest.submitted_by_admin).selectinload(
                    Administrator.user
                ),
                selectinload(AdminSupportRequest.assigned_super_admin).selectinload(
                    Administrator.user
                ),
            )
            .where(AdminSupportRequest.id == request_id)
        )
        if req is None:
            raise NotFoundError("Administrative support request not found.")

        previous_status = req.status
        if payload.assign_to_self:
            req.assigned_super_admin_id = verified.admin_id

        if payload.response_notes is not None:
            req.response_notes = payload.response_notes.strip() or None

        if payload.status is not None:
            if (
                payload.status in {TicketStatus.RESOLVED, TicketStatus.CLOSED}
                and not (req.response_notes and req.response_notes.strip())
            ):
                raise ValidationError(
                    "Response notes are required when resolving or closing an administrative support request."
                )
            req.status = payload.status
            if payload.status in {TicketStatus.RESOLVED, TicketStatus.CLOSED}:
                req.resolved_at = _utc_now()
            elif req.resolved_at is not None:
                req.resolved_at = None

        self._session.add(
            Notification(
                user_id=req.submitted_by_admin.user_id,
                notification_type=NotificationType.ADMIN_NOTICE,
                title=f"Support Request {req.request_reference} Updated",
                body=f"Status is now {req.status.value}.",
                reference_entity="admin_support_request",
                reference_id=str(req.id),
            )
        )

        self._audit.record_success(
            actor=verified,
            action_type=AuditActionType.ADMINISTRATIVE_ACTION,
            severity=AuditSeverity.MEDIUM,
            description=f"Updated administrative support request {req.request_reference}.",
            target_entity="admin_support_request",
            target_id=str(req.id),
            metadata={
                "previousStatus": previous_status.value,
                "newStatus": req.status.value,
            },
        )
        self._session.commit()

        refreshed = self._session.scalar(
            select(AdminSupportRequest)
            .options(
                selectinload(AdminSupportRequest.submitted_by_admin).selectinload(
                    Administrator.user
                ),
                selectinload(AdminSupportRequest.assigned_super_admin).selectinload(
                    Administrator.user
                ),
            )
            .where(AdminSupportRequest.id == req.id)
        )
        assert refreshed is not None
        return self._serialize_super_support_request(refreshed)
