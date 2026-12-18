from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from sqlalchemy.orm import Session

from app.models.base import (
    AuditActionType,
    AuditSeverity,
    AuditStatus,
    BookingStatus,
    EventStatus,
    NotificationType,
    PaymentMethodType,
    PaymentStatus,
    PayoutStatus,
    RefundStatus,
    TransactionType,
)
from app.models.bookings import Booking, BookingStatusHistory
from app.models.communications import Notification
from app.models.identity import User
from app.models.transactions import (
    Payment,
    PaymentWebhook,
    Payout,
    PlatformFee,
    Refund,
    Transaction,
)
from app.models.vendors import VendorPayout, VendorProfile
from app.repositories.booking_repository import BookingRepository
from app.repositories.marketplace_repository import MarketplaceRepository
from app.repositories.transaction_repository import TransactionRepository
from app.schemas.milestone3 import (
    PaymentInitiateRequest,
    PaymentSessionRead,
    PayoutDetailRead,
    RefundDetailRead,
    TransactionDetailRead,
    VendorPayoutSummaryRead,
    WebhookProcessResult,
)
from app.schemas.super_admin_operations import (
    SuperAdminPayoutMonitorItemRead,
    SuperAdminRefundItemRead,
    SuperAdminRefundPageRead,
)
from app.services.admin_authorization import AdminActor
from app.services.audit_trail_service import AuditTrailService
from app.services.errors import (
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ProviderError,
    ValidationError,
)
from app.services.notification_service import NotificationService
from app.services.push_notification_adapter import PushNotificationAdapter
from app.services.xendit_gateway import (
    GatewayInvoiceCreateRequest,
    GatewayInvoiceStatus,
    GatewayRefundCreateRequest,
    PaymentGatewayAdapter,
)

DEFAULT_FALLBACK_COMMISSION_PERCENT = Decimal("10.00")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _reference(prefix: str) -> str:
    return f"{prefix}-{_utc_now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"


class PaymentService:
    """Service coordinating Xendit sandbox checkout, verification, fees, and payouts."""

    def __init__(
        self,
        session: Session,
        gateway: PaymentGatewayAdapter | None = None,
        push_adapter: PushNotificationAdapter | None = None,
    ) -> None:
        self._session = session
        self._gateway = gateway
        self._tx_repo = TransactionRepository(session)
        self._bookings = BookingRepository(session)
        self._marketplace = MarketplaceRepository(session)
        self._audit = AuditTrailService(session)
        self._notifications = NotificationService(session, push_adapter=push_adapter)

    def get_platform_fee_rate_percent(self) -> Decimal:
        """Read dynamic commission rate from SystemConfiguration without altering historical records."""
        raw = self._tx_repo.get_system_config_value("platform_fee_percent")
        if raw is None or not raw.strip():
            return DEFAULT_FALLBACK_COMMISSION_PERCENT
        try:
            rate = Decimal(raw.strip()).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        except InvalidOperation as exc:
            raise ValidationError(
                "Configured platform_fee_percent value is invalid."
            ) from exc
        if rate < Decimal("0.00") or rate >= Decimal("100.00"):
            raise ValidationError(
                "Configured platform_fee_percent must be between 0 and 100."
            )
        return rate

    def list_raw_vendor_payouts(self, vendor_id: uuid.UUID) -> list[Payout]:
        return self._tx_repo.list_vendor_payouts(vendor_id)

    def list_masked_vendor_payout_accounts(
        self,
        vendor_id: uuid.UUID,
    ) -> list[VendorPayout]:
        return self._tx_repo.list_vendor_payout_accounts(vendor_id)

    def initiate_booking_payment(
        self,
        customer: User,
        booking_id: uuid.UUID,
        payload: PaymentInitiateRequest,
    ) -> PaymentSessionRead:
        if self._gateway is None:
            raise RuntimeError("PaymentService requires a PaymentGatewayAdapter.")

        booking = self._bookings.get_booking_detail(booking_id)
        if booking is None:
            raise NotFoundError("Booking not found.")
        if booking.customer_id != customer.id:
            raise AuthorizationError("You can only pay for your own bookings.")
        if booking.booking_status == BookingStatus.CANCELLED:
            raise ConflictError("Cancelled bookings cannot initiate payment.")
        if booking.payment_status == PaymentStatus.REFUNDED:
            raise ConflictError("Refunded bookings cannot initiate payment.")
        if booking.payment_status == PaymentStatus.PAID:
            raise ConflictError("This booking has already been paid.")
        if booking.booking_status not in {
            BookingStatus.AWAITING_PAYMENT,
            BookingStatus.PENDING_CONFIRMATION,
        }:
            raise ConflictError(
                f"Booking in '{booking.booking_status}' status cannot be paid."
            )

        # Ensure service date wasn't claimed by another confirmed/active booking.
        slot = self._marketplace.get_availability_slot(
            service_id=booking.service_id,
            target_date=booking.service_date,
        )
        if slot is not None and not slot.is_available:
            raise ConflictError("Service date is no longer available.")
        conflict = self._bookings.find_conflicting_service_booking(
            service_id=booking.service_id,
            service_date=booking.service_date,
            exclude_booking_id=booking.id,
        )
        if conflict is not None:
            raise ConflictError(
                "Another booking has already reserved this service on the selected date."
            )

        # Reuse open pending invoice when already created for the same payment method;
        # if the customer switched payment methods, cancel superseded pending invoices.
        sorted_pending = [
            p
            for p in sorted(booking.payments, key=lambda item: item.created_at, reverse=True)
            if p.status == PaymentStatus.PENDING and p.gateway_transaction_reference
        ]
        existing_pending = next(
            (p for p in sorted_pending if p.payment_method == payload.payment_method),
            None,
        )
        if existing_pending is not None:
            tx = existing_pending.transaction
            fee = tx.platform_fee
            checkout_url = (
                str(tx.financial_snapshot.get("invoice_url"))
                if isinstance(tx.financial_snapshot, dict)
                and tx.financial_snapshot.get("invoice_url")
                else None
            )
            return PaymentSessionRead(
                payment_id=existing_pending.id,
                transaction_id=tx.id,
                booking_id=booking.id,
                payment_reference=existing_pending.payment_reference,
                gateway_name=existing_pending.gateway_name,
                gateway_transaction_reference=existing_pending.gateway_transaction_reference,
                checkout_url=checkout_url,
                amount=existing_pending.amount,
                currency=existing_pending.currency,
                status=existing_pending.status,
                platform_fee_rate_percent=(
                    fee.fee_rate_percent if fee is not None else Decimal("0.00")
                ),
                platform_fee_amount=tx.platform_fee_amount,
                vendor_payable_amount=tx.vendor_payable_amount,
                paid_at=existing_pending.paid_at,
            )

        for superseded in sorted_pending:
            superseded.status = PaymentStatus.CANCELLED
            if superseded.transaction is not None:
                superseded.transaction.payment_status = PaymentStatus.CANCELLED

        fee_rate = self.get_platform_fee_rate_percent()
        gross = booking.agreed_amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        fee_amount = (gross * fee_rate / Decimal("100.00")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        vendor_payable = (gross - fee_amount).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        tx_reference = _reference("TXN")
        pay_reference = _reference("PAY")

        invoice = self._gateway.create_invoice(
            GatewayInvoiceCreateRequest(
                external_id=pay_reference,
                amount=gross,
                currency=booking.currency,
                description=f"Handaan Booking {booking.booking_reference} ({booking.service.name})",
                payer_email=customer.email,
                customer_name=customer.full_name,
                payment_methods=self._xendit_methods_for_type(payload.payment_method),
                metadata={
                    "booking_id": str(booking.id),
                    "booking_reference": booking.booking_reference,
                    "booking_type": booking.booking_type.value,
                    "payment_reference": pay_reference,
                },
            )
        )

        tx = Transaction(
            transaction_reference=tx_reference,
            booking_id=booking.id,
            customer_id=booking.customer_id,
            vendor_id=booking.vendor_id,
            transaction_type=TransactionType.BOOKING_PAYMENT,
            gross_amount=gross,
            platform_fee_amount=fee_amount,
            vendor_payable_amount=vendor_payable,
            currency=booking.currency,
            payment_status=PaymentStatus.PENDING,
            financial_snapshot={
                "policy_status": "provisional_system_configuration",
                "fee_rate_percent": str(fee_rate),
                "platform_fee_amount": str(fee_amount),
                "gateway_fee_amount": None,
                "gateway_name": "xendit",
                "gateway_invoice_id": invoice.invoice_id,
                "invoice_url": invoice.invoice_url,
                "remittance_policy_status": "unscheduled_pending_policy_approval",
            },
        )
        self._session.add(tx)
        self._session.flush()

        platform_fee = PlatformFee(
            transaction_id=tx.id,
            fee_rate_percent=fee_rate,
            fee_amount=fee_amount,
            currency=booking.currency,
            notes=f"Applied {fee_rate}% rate from SystemConfiguration (gateway fees tracked separately).",
        )
        self._session.add(platform_fee)

        payment = Payment(
            transaction_id=tx.id,
            booking_id=booking.id,
            payment_reference=pay_reference,
            payment_method=payload.payment_method,
            gateway_name="xendit",
            gateway_transaction_reference=invoice.invoice_id,
            amount=gross,
            currency=booking.currency,
            status=PaymentStatus.PENDING,
        )
        self._session.add(payment)
        self._session.flush()
        self._audit.record_user_action(
            user_id=customer.firebase_uid,
            user_name=customer.email,
            actor_role="customer",
            action_type=AuditActionType.PAYMENT_MANAGEMENT,
            severity=AuditSeverity.INFO,
            status=AuditStatus.SUCCESS,
            description=f"Initiated Xendit checkout for booking {booking.booking_reference}.",
            target_entity="payment",
            target_id=str(payment.id),
            metadata={
                "paymentReference": pay_reference,
                "bookingId": str(booking.id),
                "amount": str(gross),
                "commissionRate": str(fee_rate),
            },
        )
        self._session.commit()
        self._session.refresh(payment)

        return PaymentSessionRead(
            payment_id=payment.id,
            transaction_id=tx.id,
            booking_id=booking.id,
            payment_reference=payment.payment_reference,
            gateway_name=payment.gateway_name,
            gateway_transaction_reference=payment.gateway_transaction_reference,
            checkout_url=invoice.invoice_url,
            amount=payment.amount,
            currency=payment.currency,
            status=payment.status,
            platform_fee_rate_percent=fee_rate,
            platform_fee_amount=fee_amount,
            vendor_payable_amount=vendor_payable,
            paid_at=payment.paid_at,
        )

    def verify_payment_status(
        self,
        actor: User,
        payment_id: uuid.UUID,
    ) -> PaymentSessionRead:
        """Server-to-server payment status verification; never trusts client redirects alone."""
        if self._gateway is None:
            raise RuntimeError("PaymentService requires a PaymentGatewayAdapter.")

        payment = self._tx_repo.get_payment_detail(payment_id)
        if payment is None:
            raise NotFoundError("Payment record not found.")
        booking = payment.booking
        vendor_id = actor.vendor_profile.id if actor.vendor_profile is not None else None
        if booking.customer_id != actor.id and (
            vendor_id is None or booking.vendor_id != vendor_id
        ):
            raise AuthorizationError("You do not have access to verify this payment.")

        if payment.gateway_transaction_reference and payment.status != PaymentStatus.PAID:
            invoice_status = self._gateway.get_invoice(
                payment.gateway_transaction_reference
            )
            queued_notifs = self._apply_verified_invoice_status(
                payment=payment,
                invoice_status=invoice_status,
                verification_source="server_api_poll",
            )
            self._audit.record_user_action(
                user_id=actor.firebase_uid,
                user_name=actor.email,
                actor_role="vendor" if actor.vendor_profile is not None else "customer",
                action_type=AuditActionType.PAYMENT_MANAGEMENT,
                severity=AuditSeverity.INFO,
                status=AuditStatus.SUCCESS,
                description=f"Verified payment {payment.payment_reference} status ({payment.status.value}).",
                target_entity="payment",
                target_id=str(payment.id),
                metadata={"gatewayStatus": invoice_status.status},
            )
            self._session.commit()
            self._notifications.dispatch_push_for_notifications(queued_notifs)
            payment = self._tx_repo.get_payment_detail(payment_id)
            assert payment is not None

        tx = payment.transaction
        fee = tx.platform_fee
        checkout_url = (
            str(tx.financial_snapshot.get("invoice_url"))
            if isinstance(tx.financial_snapshot, dict)
            and tx.financial_snapshot.get("invoice_url")
            else None
        )
        return PaymentSessionRead(
            payment_id=payment.id,
            transaction_id=tx.id,
            booking_id=payment.booking_id,
            payment_reference=payment.payment_reference,
            gateway_name=payment.gateway_name,
            gateway_transaction_reference=payment.gateway_transaction_reference,
            checkout_url=checkout_url,
            amount=payment.amount,
            currency=payment.currency,
            status=payment.status,
            platform_fee_rate_percent=(
                fee.fee_rate_percent if fee is not None else Decimal("0.00")
            ),
            platform_fee_amount=tx.platform_fee_amount,
            vendor_payable_amount=tx.vendor_payable_amount,
            paid_at=payment.paid_at,
        )

    def process_xendit_webhook(
        self,
        *,
        callback_token: str | None,
        payload: dict[str, Any],
        header_event_id: str | None = None,
    ) -> WebhookProcessResult:
        """Validate callback token, deduplicate event, verify invoice server-to-server, settle atomically."""
        if self._gateway is None:
            raise RuntimeError("PaymentService requires a PaymentGatewayAdapter.")
        if not self._gateway.verify_webhook_token(callback_token):
            self._audit.record_user_action(
                user_id=None,
                user_name="xendit_webhook",
                actor_role="payment_gateway",
                action_type=AuditActionType.PAYMENT_MANAGEMENT,
                severity=AuditSeverity.HIGH,
                status=AuditStatus.FAILED,
                description="Rejected Xendit webhook due to invalid callback token.",
                target_entity="payment_webhook",
                failure_reason="Invalid Xendit webhook callback token.",
            )
            self._session.commit()
            raise AuthorizationError("Invalid Xendit webhook callback token.")

        invoice_id = str(
            payload.get("id")
            or (
                payload.get("data", {}).get("id")
                if isinstance(payload.get("data"), dict)
                else ""
            )
            or ""
        ).strip()
        external_id = str(
            payload.get("external_id")
            or (
                payload.get("data", {}).get("external_id")
                if isinstance(payload.get("data"), dict)
                else ""
            )
            or ""
        ).strip()
        event_type = str(
            payload.get("event")
            or payload.get("event_type")
            or f"invoice.{str(payload.get('status') or 'updated').lower()}"
        )
        gateway_event_id = str(
            header_event_id
            or payload.get("webhook_id")
            or payload.get("event_id")
            or (
                f"{event_type}:{invoice_id}:{payload.get('status') or 'unknown'}"
                if invoice_id
                else ""
            )
        ).strip()

        if not gateway_event_id:
            raise ValidationError("Webhook payload is missing an event/invoice identifier.")

        existing_webhook = self._tx_repo.get_webhook_by_event_id(gateway_event_id)
        if existing_webhook is not None and existing_webhook.processed:
            related_payment = (
                self._tx_repo.get_payment_detail(existing_webhook.related_payment_id)
                if existing_webhook.related_payment_id is not None
                else None
            )
            return WebhookProcessResult(
                status="already_processed",
                gateway_event_id=gateway_event_id,
                payment_id=related_payment.id if related_payment else None,
                payment_status=related_payment.status if related_payment else None,
                booking_status=(
                    related_payment.booking.booking_status
                    if related_payment and related_payment.booking
                    else None
                ),
            )

        webhook = existing_webhook or PaymentWebhook(
            gateway_name="xendit",
            gateway_event_id=gateway_event_id,
            event_type=event_type,
            payload_snapshot=payload,
            processed=False,
        )
        if existing_webhook is None:
            self._session.add(webhook)
            self._session.flush()

        payment = (
            self._tx_repo.get_payment_by_gateway_reference(invoice_id)
            if invoice_id
            else None
        )
        if payment is None and external_id:
            payment = self._tx_repo.get_payment_by_reference(external_id)
        if payment is None:
            webhook.processed = True
            webhook.processed_at = _utc_now()
            self._session.commit()
            return WebhookProcessResult(
                status="ignored_unknown_payment",
                gateway_event_id=gateway_event_id,
            )

        verify_invoice_id = invoice_id or payment.gateway_transaction_reference or ""
        if not verify_invoice_id:
            raise ValidationError("Payment lacks a gateway invoice reference to verify.")

        invoice_status = self._gateway.get_invoice(verify_invoice_id)
        queued_notifs = self._apply_verified_invoice_status(
            payment=payment,
            invoice_status=invoice_status,
            verification_source="xendit_webhook_verified_server_to_server",
        )
        webhook.related_payment_id = payment.id
        webhook.processed = True
        webhook.processed_at = _utc_now()
        self._audit.record_user_action(
            user_id=None,
            user_name="xendit_webhook",
            actor_role="payment_gateway",
            action_type=AuditActionType.PAYMENT_MANAGEMENT,
            severity=AuditSeverity.INFO,
            status=AuditStatus.SUCCESS,
            description=f"Processed verified Xendit webhook for payment {payment.payment_reference}.",
            target_entity="payment",
            target_id=str(payment.id),
            metadata={
                "gatewayEventId": gateway_event_id,
                "gatewayStatus": invoice_status.status,
                "paymentStatus": payment.status.value,
            },
        )
        self._session.commit()
        self._notifications.dispatch_push_for_notifications(queued_notifs)

        refreshed = self._tx_repo.get_payment_detail(payment.id)
        assert refreshed is not None
        return WebhookProcessResult(
            status="processed",
            gateway_event_id=gateway_event_id,
            payment_id=refreshed.id,
            payment_status=refreshed.status,
            booking_status=refreshed.booking.booking_status,
            details={"gateway_status": invoice_status.status},
        )

    def list_customer_transactions(
        self,
        customer: User,
    ) -> list[TransactionDetailRead]:
        txs = self._tx_repo.list_customer_transactions(customer.id)
        return [self._serialize_transaction(tx) for tx in txs]

    def list_vendor_transactions(
        self,
        vendor: VendorProfile,
    ) -> list[TransactionDetailRead]:
        txs = self._tx_repo.list_vendor_transactions(vendor.id)
        return [self._serialize_transaction(tx) for tx in txs]

    def list_vendor_payouts(self, vendor: VendorProfile) -> list[PayoutDetailRead]:
        payouts = self._tx_repo.list_vendor_payouts(vendor.id)
        return [
            PayoutDetailRead(
                id=p.id,
                vendor_id=p.vendor_id,
                transaction_id=p.transaction_id,
                transaction_reference=(
                    p.transaction.transaction_reference if p.transaction else ""
                ),
                booking_reference=(
                    p.transaction.booking.booking_reference
                    if p.transaction and p.transaction.booking
                    else None
                ),
                payout_reference=p.payout_reference,
                gateway_payout_reference=p.gateway_payout_reference,
                amount=p.amount,
                currency=p.currency,
                status=p.status,
                admin_notes=p.admin_notes,
                disbursed_at=p.disbursed_at,
                created_at=p.created_at,
            )
            for p in payouts
        ]

    def get_vendor_payout_summary(
        self, vendor: VendorProfile
    ) -> VendorPayoutSummaryRead:
        transactions = self._tx_repo.list_vendor_transactions(vendor.id)
        payouts = self._tx_repo.list_vendor_payouts(vendor.id)

        paid_txs = [
            tx for tx in transactions if tx.payment_status == PaymentStatus.PAID
        ]
        total_gross = sum((tx.gross_amount for tx in paid_txs), Decimal("0.00"))
        total_commission = sum(
            (tx.platform_fee_amount for tx in paid_txs), Decimal("0.00")
        )
        total_net = sum(
            (tx.vendor_payable_amount for tx in paid_txs), Decimal("0.00")
        )

        pending_amt = sum(
            (p.amount for p in payouts if p.status == PayoutStatus.PENDING),
            Decimal("0.00"),
        )
        scheduled_amt = sum(
            (p.amount for p in payouts if p.status == PayoutStatus.SCHEDULED),
            Decimal("0.00"),
        )
        completed_amt = sum(
            (p.amount for p in payouts if p.status == PayoutStatus.PAID),
            Decimal("0.00"),
        )
        cancelled_amt = sum(
            (p.amount for p in payouts if p.status == PayoutStatus.CANCELLED),
            Decimal("0.00"),
        )
        return VendorPayoutSummaryRead(
            vendor_id=vendor.id,
            currency="PHP",
            total_gross_earnings=total_gross.quantize(Decimal("0.01")),
            total_platform_commission=total_commission.quantize(Decimal("0.01")),
            total_net_earnings=total_net.quantize(Decimal("0.01")),
            pending_payout_amount=pending_amt.quantize(Decimal("0.01")),
            scheduled_payout_amount=scheduled_amt.quantize(Decimal("0.01")),
            completed_payout_amount=completed_amt.quantize(Decimal("0.01")),
            cancelled_payout_amount=cancelled_amt.quantize(Decimal("0.01")),
            payout_count=len(payouts),
        )

    def complete_manual_payout(
        self,
        actor: AdminActor,
        payout_id: uuid.UUID,
        *,
        payout_reference: str,
        disbursed_at: datetime,
        admin_notes: str,
        confirmed: bool,
    ) -> SuperAdminPayoutMonitorItemRead:
        if not confirmed:
            raise ValidationError(
                "Explicit confirmation is required before recording a manual payout."
            )
        cleaned_ref = payout_reference.strip()
        if len(cleaned_ref) < 3:
            raise ValidationError(
                "Please provide a valid payout or transaction reference (at least 3 characters)."
            )
        cleaned_notes = admin_notes.strip()
        if len(cleaned_notes) < 5:
            raise ValidationError(
                "Please provide an administrative note of at least 5 characters."
            )

        payout = self._tx_repo.get_payout_by_id(payout_id)
        if payout is None:
            raise NotFoundError("Payout record not found.")
        if payout.status == PayoutStatus.PAID:
            raise ConflictError("Payout has already been completed.")
        if payout.status == PayoutStatus.CANCELLED:
            raise ConflictError("Cancelled payouts cannot be disbursed.")
        if payout.status not in {PayoutStatus.PENDING, PayoutStatus.SCHEDULED}:
            raise ConflictError(
                f"Payout in '{payout.status.value}' status cannot be manually completed."
            )

        tx = payout.transaction
        if (
            tx.payment_status == PaymentStatus.REFUNDED
            or (tx.booking is not None and tx.booking.payment_status == PaymentStatus.REFUNDED)
            or any(r.status == RefundStatus.COMPLETED for r in (tx.refunds or []))
        ):
            raise ConflictError("Refunded bookings cannot be paid out.")

        claimed = self._tx_repo.claim_payout_for_completion(payout_id)
        if not claimed:
            raise ConflictError(
                "Payout was already completed or modified concurrently."
            )

        payout = self._tx_repo.get_payout_by_id(payout_id)
        assert payout is not None
        payout.gateway_payout_reference = cleaned_ref
        payout.disbursed_at = disbursed_at
        payout.admin_notes = cleaned_notes
        payout.disbursed_by_admin_id = actor.admin_id

        self._audit.record_success(
            actor=actor,
            action_type=AuditActionType.PAYOUT_MANAGEMENT,
            severity=AuditSeverity.INFO,
            description=(
                f"Recorded manual payout completion for {payout.payout_reference} "
                f"(ref: {cleaned_ref})."
            ),
            target_entity="payout",
            target_id=str(payout.id),
            metadata={
                "payoutReference": payout.payout_reference,
                "externalReference": cleaned_ref,
                "disbursedAt": disbursed_at.isoformat(),
                "adminNotes": cleaned_notes,
                "amount": str(payout.amount),
            },
        )
        queued_notifs: list[Notification] = []
        if payout.vendor is not None:
            notif = self._notifications.create_in_transaction(
                user_id=payout.vendor.user_id,
                notification_type=NotificationType.PAYMENT_UPDATE,
                title="Vendor Payout Completed",
                body=(
                    f"Payout {payout.payout_reference} (PHP {payout.amount:,.2f}) "
                    f"was recorded as disbursed (ref: {cleaned_ref})."
                ),
                reference_entity="payout",
                reference_id=str(payout.id),
            )
            if notif is not None:
                queued_notifs.append(notif)

        self._session.commit()
        self._notifications.dispatch_push_for_notifications(queued_notifs)

        reloaded = self._tx_repo.get_payout_by_id(payout.id)
        assert reloaded is not None
        accounts = list(reloaded.vendor.payout_accounts or [])
        channel_label = (
            accounts[0].payout_method if accounts else "Pending Payout Onboarding"
        )
        return SuperAdminPayoutMonitorItemRead(
            id=reloaded.id,
            payout_reference=reloaded.payout_reference,
            transaction_id=reloaded.transaction_id,
            transaction_reference=reloaded.transaction.transaction_reference,
            booking_reference=(
                reloaded.transaction.booking.booking_reference
                if reloaded.transaction.booking
                else ""
            ),
            vendor_id=reloaded.vendor_id,
            vendor_business_name=reloaded.vendor.business_name,
            payout_method_label=channel_label,
            gross_amount=reloaded.transaction.gross_amount,
            platform_fee_amount=reloaded.transaction.platform_fee_amount,
            amount=reloaded.amount,
            currency=reloaded.currency,
            status=reloaded.status,
            gateway_payout_reference=reloaded.gateway_payout_reference,
            admin_notes=reloaded.admin_notes,
            disbursed_by_admin_id=reloaded.disbursed_by_admin_id,
            disbursed_at=reloaded.disbursed_at,
            created_at=reloaded.created_at,
        )

    # ------------------------------------------------------------------
    # Internal Atomic Settlement & Helpers
    # ------------------------------------------------------------------

    def _apply_verified_invoice_status(
        self,
        *,
        payment: Payment,
        invoice_status: GatewayInvoiceStatus,
        verification_source: str,
    ) -> list[Notification]:
        normalized = invoice_status.status.upper()
        tx = payment.transaction
        booking = payment.booking
        queued_notifications: list[Notification] = []

        if normalized in {"PAID", "SETTLED"}:
            if (
                invoice_status.paid_amount is not None
                and invoice_status.paid_amount < payment.amount
            ):
                raise ConflictError(
                    "Verified Xendit paid amount is less than the expected payment amount."
                )

            already_paid = payment.status == PaymentStatus.PAID
            payment.status = PaymentStatus.PAID
            payment.paid_at = payment.paid_at or invoice_status.paid_at or _utc_now()
            mapped_method = self._map_gateway_payment_method(
                invoice_status.payment_method,
                fallback=payment.payment_method,
            )
            payment.payment_method = mapped_method

            tx.payment_status = PaymentStatus.PAID
            snapshot = dict(tx.financial_snapshot or {})
            snapshot["verified_via"] = verification_source
            snapshot["gateway_status"] = normalized
            snapshot["gateway_payment_channel"] = invoice_status.payment_channel
            snapshot["gateway_fee_amount"] = (
                str(invoice_status.fees_paid_amount)
                if invoice_status.fees_paid_amount is not None
                else snapshot.get("gateway_fee_amount")
            )
            tx.financial_snapshot = snapshot

            booking.payment_status = PaymentStatus.PAID
            if booking.booking_status in {
                BookingStatus.AWAITING_PAYMENT,
                BookingStatus.PENDING_CONFIRMATION,
            }:
                prev_status = booking.booking_status
                booking.booking_status = BookingStatus.CONFIRMED
                self._session.add(
                    BookingStatusHistory(
                        booking_id=booking.id,
                        previous_status=prev_status,
                        new_status=BookingStatus.CONFIRMED,
                        changed_by_user_id=booking.customer_id,
                        reason=f"Verified payment {payment.payment_reference} settled via {verification_source}.",
                    )
                )
            if booking.event is not None and booking.event.status in {
                EventStatus.PLANNING,
                EventStatus.OPEN_FOR_INQUIRIES,
            }:
                booking.event.status = EventStatus.CONFIRMED

            if not already_paid:
                existing_payout = self._tx_repo.get_payout_for_transaction(tx.id)
                if existing_payout is None:
                    payout = Payout(
                        vendor_id=tx.vendor_id,
                        transaction_id=tx.id,
                        payout_reference=_reference("POUT"),
                        amount=tx.vendor_payable_amount,
                        currency=tx.currency,
                        status=PayoutStatus.PENDING,
                        disbursed_at=None,
                    )
                    self._session.add(payout)
                    self._session.flush()
                    self._audit.record_user_action(
                        user_id=None,
                        user_name=verification_source,
                        actor_role="system",
                        action_type=AuditActionType.PAYOUT_MANAGEMENT,
                        severity=AuditSeverity.INFO,
                        status=AuditStatus.SUCCESS,
                        description=f"Created pending vendor payout {payout.payout_reference}.",
                        target_entity="payout",
                        target_id=str(payout.id),
                        metadata={
                            "payoutReference": payout.payout_reference,
                            "vendorId": str(tx.vendor_id),
                            "amount": str(payout.amount),
                        },
                    )
                    payout_notif = self._notifications.create_in_transaction(
                        user_id=booking.vendor.user_id,
                        notification_type=NotificationType.PAYMENT_UPDATE,
                        title="Vendor Payout Created",
                        body=f"Pending payout {payout.payout_reference} (PHP {payout.amount:,.2f}) created for booking {booking.booking_reference}.",
                        reference_entity="payout",
                        reference_id=str(payout.id),
                    )
                    if payout_notif is not None:
                        queued_notifications.append(payout_notif)
                cust_notif = self._notifications.create_in_transaction(
                    user_id=booking.customer_id,
                    notification_type=NotificationType.PAYMENT_UPDATE,
                    title="Payment Verified & Booking Confirmed",
                    body=f"Payment {payment.payment_reference} (PHP {payment.amount:,.2f}) verified for booking {booking.booking_reference}.",
                    reference_entity="payment",
                    reference_id=str(payment.id),
                )
                if cust_notif is not None:
                    queued_notifications.append(cust_notif)
                vendor_notif = self._notifications.create_in_transaction(
                    user_id=booking.vendor.user_id,
                    notification_type=NotificationType.BOOKING_UPDATE,
                    title="Booking Confirmed (Paid)",
                    body=f"Booking {booking.booking_reference} payment has been verified and confirmed.",
                    reference_entity="booking",
                    reference_id=str(booking.id),
                )
                if vendor_notif is not None:
                    queued_notifications.append(vendor_notif)
        elif normalized == "EXPIRED":
            if payment.status != PaymentStatus.PAID:
                payment.status = PaymentStatus.CANCELLED
                tx.payment_status = PaymentStatus.CANCELLED
                if booking.payment_status != PaymentStatus.PAID:
                    booking.payment_status = PaymentStatus.CANCELLED
                exp_notif = self._notifications.create_in_transaction(
                    user_id=booking.customer_id,
                    notification_type=NotificationType.PAYMENT_UPDATE,
                    title="Payment Invoice Expired",
                    body=f"Payment {payment.payment_reference} for booking {booking.booking_reference} expired.",
                    reference_entity="payment",
                    reference_id=str(payment.id),
                )
                if exp_notif is not None:
                    queued_notifications.append(exp_notif)
        elif normalized == "FAILED":
            if payment.status != PaymentStatus.PAID:
                payment.status = PaymentStatus.FAILED
                tx.payment_status = PaymentStatus.FAILED
                if booking.payment_status != PaymentStatus.PAID:
                    booking.payment_status = PaymentStatus.FAILED
                fail_notif = self._notifications.create_in_transaction(
                    user_id=booking.customer_id,
                    notification_type=NotificationType.PAYMENT_UPDATE,
                    title="Payment Failed",
                    body=f"Payment {payment.payment_reference} for booking {booking.booking_reference} failed.",
                    reference_entity="payment",
                    reference_id=str(payment.id),
                )
                if fail_notif is not None:
                    queued_notifications.append(fail_notif)
        return queued_notifications

    @staticmethod
    def _xendit_methods_for_type(method: PaymentMethodType) -> list[str]:
        return {
            PaymentMethodType.XENDIT_QRPH: ["QRPH"],
            PaymentMethodType.XENDIT_EWALLET: ["GCASH", "PAYMAYA", "GRABPAY"],
            PaymentMethodType.XENDIT_CARD: ["CREDIT_CARD"],
            PaymentMethodType.XENDIT_BANK_TRANSFER: ["DD_BPI", "DD_UBP", "BDO"],
            PaymentMethodType.BANK_TRANSFER: ["DD_BPI", "DD_UBP"],
        }.get(method, ["QRPH", "GCASH", "CREDIT_CARD"])

    @staticmethod
    def _map_gateway_payment_method(
        raw_method: str | None,
        *,
        fallback: PaymentMethodType,
    ) -> PaymentMethodType:
        if not raw_method:
            return fallback
        upper = raw_method.upper()
        if "QR" in upper:
            return PaymentMethodType.XENDIT_QRPH
        if "EWALLET" in upper or upper in {"GCASH", "PAYMAYA", "GRABPAY"}:
            return PaymentMethodType.XENDIT_EWALLET
        if "CARD" in upper:
            return PaymentMethodType.XENDIT_CARD
        if "BANK" in upper or "DIRECT_DEBIT" in upper or "VIRTUAL_ACCOUNT" in upper:
            return PaymentMethodType.XENDIT_BANK_TRANSFER
        return fallback

    @staticmethod
    def _serialize_transaction(tx: Transaction) -> TransactionDetailRead:
        snapshot = tx.financial_snapshot if isinstance(tx.financial_snapshot, dict) else {}
        fee_rate = (
            tx.platform_fee.fee_rate_percent
            if tx.platform_fee is not None
            else Decimal(str(snapshot.get("fee_rate") or snapshot.get("fee_rate_percent") or "0.00"))
        )
        raw_gw_fee = snapshot.get("gateway_fee_amount")
        gw_fee = Decimal(str(raw_gw_fee)) if raw_gw_fee not in (None, "") else None
        latest_payment = (
            max(tx.payments, key=lambda p: p.created_at) if tx.payments else None
        )
        latest_payout = (
            max(tx.payouts, key=lambda p: p.created_at) if tx.payouts else None
        )
        checkout_url = (
            str(snapshot["invoice_url"]) if snapshot.get("invoice_url") else None
        )
        return TransactionDetailRead(
            id=tx.id,
            transaction_reference=tx.transaction_reference,
            booking_id=tx.booking_id,
            booking_reference=tx.booking.booking_reference if tx.booking else "",
            booking_type=tx.booking.booking_type,
            service_name=(
                tx.booking.service.name
                if tx.booking and tx.booking.service
                else ""
            ),
            customer_id=tx.customer_id,
            vendor_id=tx.vendor_id,
            vendor_business_name=(tx.vendor.business_name if tx.vendor else ""),
            transaction_type=tx.transaction_type,
            gross_amount=tx.gross_amount,
            platform_fee_rate_percent=fee_rate,
            platform_fee_amount=tx.platform_fee_amount,
            gateway_fee_amount=gw_fee,
            vendor_payable_amount=tx.vendor_payable_amount,
            currency=tx.currency,
            payment_status=tx.payment_status,
            latest_payment_id=latest_payment.id if latest_payment else None,
            latest_payment_reference=(
                latest_payment.payment_reference if latest_payment else None
            ),
            latest_checkout_url=checkout_url,
            payout_status=latest_payout.status if latest_payout else None,
            created_at=tx.created_at,
        )

    def request_booking_refund(
        self,
        customer: User,
        booking_id: uuid.UUID,
        *,
        reason: str,
    ) -> RefundDetailRead:
        cleaned_reason = reason.strip()
        if len(cleaned_reason) < 5:
            raise ValidationError(
                "Please provide a cancellation/refund reason of at least 5 characters."
            )

        booking = self._tx_repo.get_booking_with_payments(booking_id)
        if booking is None:
            raise NotFoundError("Booking not found.")
        if booking.customer_id != customer.id:
            raise AuthorizationError(
                "You can only request a cancellation refund for your own booking."
            )
        if booking.booking_status == BookingStatus.CANCELLED:
            raise ConflictError("Booking is already cancelled.")
        if booking.booking_status == BookingStatus.COMPLETED:
            raise ConflictError(
                "Completed bookings cannot be cancelled through self-service refund requests."
            )
        if booking.payment_status != PaymentStatus.PAID:
            raise ConflictError(
                "Only paid bookings require a refund request; unpaid bookings can be cancelled directly."
            )

        paid_payments = [
            payment
            for payment in booking.payments
            if payment.status == PaymentStatus.PAID
        ]
        if not paid_payments:
            raise ConflictError("No settled payment record was found for this booking.")
        payment = max(paid_payments, key=lambda p: p.paid_at or p.created_at)

        existing = self._tx_repo.get_active_refund_for_payment(payment.id)
        if existing is not None:
            raise ConflictError(
                f"A refund request ({existing.refund_reference}) is already {existing.status.value} for this booking."
            )

        refund = Refund(
            payment_id=payment.id,
            transaction_id=payment.transaction_id,
            refund_reference=f"REF-{uuid.uuid4().hex[:10].upper()}",
            amount=payment.amount,
            reason=cleaned_reason,
            status=RefundStatus.REQUESTED,
        )
        self._tx_repo.add_refund(refund)

        self._audit.record_user_action(
            user_id=customer.firebase_uid,
            user_name=customer.email,
            actor_role="customer",
            action_type=AuditActionType.REFUND_MANAGEMENT,
            severity=AuditSeverity.INFO,
            status=AuditStatus.SUCCESS,
            description=(
                f"Submitted refund request {refund.refund_reference} "
                f"for booking {booking.booking_reference}."
            ),
            target_entity="refund",
            target_id=str(refund.id),
            metadata={
                "bookingId": str(booking.id),
                "paymentId": str(payment.id),
                "amount": str(payment.amount),
            },
        )
        queued_notifs: list[Notification] = []
        if booking.vendor is not None:
            vendor_notif = self._notifications.create_in_transaction(
                user_id=booking.vendor.user_id,
                notification_type=NotificationType.PAYMENT_UPDATE,
                title="Refund Request Submitted",
                body=(
                    f"Customer requested a cancellation refund ({refund.refund_reference}) "
                    f"for booking {booking.booking_reference}."
                ),
                reference_entity="refund",
                reference_id=str(refund.id),
            )
            if vendor_notif is not None:
                queued_notifs.append(vendor_notif)

        self._session.commit()
        self._notifications.dispatch_push_for_notifications(queued_notifs)
        reloaded = self._tx_repo.get_refund_by_id(refund.id)
        assert reloaded is not None
        return self._serialize_customer_refund(reloaded)

    def list_customer_refunds(self, customer: User) -> list[RefundDetailRead]:
        refunds = self._tx_repo.list_refunds_for_customer(customer.id)
        return [self._serialize_customer_refund(item) for item in refunds]

    def list_super_admin_refunds(
        self,
        actor: AdminActor,
        *,
        refund_status: RefundStatus | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> SuperAdminRefundPageRead:
        _ = actor
        items, total, pending_count = self._tx_repo.list_refunds_for_admin(
            refund_status=refund_status,
            page=page,
            page_size=page_size,
        )
        return SuperAdminRefundPageRead(
            items=[self._serialize_super_admin_refund(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
            pending_count=pending_count,
        )

    def decide_refund_request(
        self,
        actor: AdminActor,
        refund_id: uuid.UUID,
        *,
        approve: bool,
        decision_reason: str,
    ) -> SuperAdminRefundItemRead:
        cleaned_reason = decision_reason.strip()
        if len(cleaned_reason) < 5:
            raise ValidationError(
                "Please provide an administrative decision reason of at least 5 characters."
            )

        refund = self._tx_repo.get_refund_by_id(refund_id)
        if refund is None:
            raise NotFoundError("Refund request not found.")
        if refund.status != RefundStatus.REQUESTED:
            raise ConflictError(
                f"Refund request is already in '{refund.status.value}' state."
            )

        payment = refund.payment
        tx = refund.transaction
        booking = payment.booking
        now = datetime.now(timezone.utc)

        if not approve:
            refund.status = RefundStatus.REJECTED
            refund.decision_reason = cleaned_reason
            refund.reviewed_by_admin_id = actor.admin_id
            refund.processed_at = now
            self._audit.record_success(
                actor=actor,
                action_type=AuditActionType.REFUND_MANAGEMENT,
                severity=AuditSeverity.INFO,
                description=(
                    f"Rejected refund request {refund.refund_reference} "
                    f"for booking {booking.booking_reference}."
                ),
                target_entity="refund",
                target_id=str(refund.id),
                metadata={
                    "bookingId": str(booking.id),
                    "decision": "rejected",
                    "decisionReason": cleaned_reason,
                },
            )
            queued_notifs: list[Notification] = []
            cust_notif = self._notifications.create_in_transaction(
                user_id=booking.customer_id,
                notification_type=NotificationType.PAYMENT_UPDATE,
                title="Refund Request Rejected",
                body=(
                    f"Your refund request {refund.refund_reference} for booking "
                    f"{booking.booking_reference} was rejected: {cleaned_reason}"
                ),
                reference_entity="refund",
                reference_id=str(refund.id),
            )
            if cust_notif is not None:
                queued_notifs.append(cust_notif)
            self._session.commit()
            self._notifications.dispatch_push_for_notifications(queued_notifs)
            reloaded = self._tx_repo.get_refund_by_id(refund.id)
            assert reloaded is not None
            return self._serialize_super_admin_refund(reloaded)

        if self._gateway is None:
            raise RuntimeError("PaymentService requires a PaymentGatewayAdapter.")
        if refund.amount <= Decimal("0.00") or refund.amount > payment.amount:
            raise ConflictError(
                "Refund amount is invalid or exceeds the settled payment amount."
            )
        if payment.status == PaymentStatus.REFUNDED:
            raise ConflictError("Payment has already been refunded.")
        if not payment.gateway_transaction_reference:
            raise ConflictError(
                "Cannot process gateway refund: payment has no Xendit gateway reference."
            )

        claimed = self._tx_repo.claim_refund_for_processing(refund_id)
        if not claimed:
            raise ConflictError(
                "Refund request is already being processed or has been finalized."
            )
        refund.decision_reason = cleaned_reason
        refund.reviewed_by_admin_id = actor.admin_id
        self._session.commit()

        reloaded = self._tx_repo.get_refund_by_id(refund_id)
        assert reloaded is not None
        payment = reloaded.payment
        tx = reloaded.transaction
        booking = payment.booking
        snapshot = tx.financial_snapshot if isinstance(tx.financial_snapshot, dict) else {}
        payment_request_id = (
            str(snapshot["payment_request_id"])
            if snapshot.get("payment_request_id")
            else None
        )

        try:
            gw_result = self._gateway.create_refund(
                GatewayRefundCreateRequest(
                    reference_id=reloaded.refund_reference,
                    amount=reloaded.amount,
                    currency=payment.currency,
                    reason="REQUESTED_BY_CUSTOMER",
                    invoice_id=payment.gateway_transaction_reference,
                    payment_request_id=payment_request_id,
                    metadata={
                        "booking_id": str(booking.id),
                        "booking_reference": booking.booking_reference,
                        "refund_id": str(reloaded.id),
                    },
                )
            )
        except ProviderError as exc:
            reloaded.status = RefundStatus.FAILED
            reloaded.failure_reason = str(exc)
            reloaded.processed_at = datetime.now(timezone.utc)
            self._audit.record_failure(
                actor=actor,
                action_type=AuditActionType.REFUND_MANAGEMENT,
                severity=AuditSeverity.MEDIUM,
                failure_reason=str(exc),
                description=(
                    f"Xendit refund failed for {reloaded.refund_reference} "
                    f"(booking {booking.booking_reference})."
                ),
                target_entity="refund",
                target_id=str(reloaded.id),
                metadata={"bookingId": str(booking.id)},
            )
            queued_fail_notifs: list[Notification] = []
            fail_notif = self._notifications.create_in_transaction(
                user_id=booking.customer_id,
                notification_type=NotificationType.PAYMENT_UPDATE,
                title="Refund Processing Failed",
                body=(
                    f"Refund {reloaded.refund_reference} for booking {booking.booking_reference} "
                    f"could not be completed by the payment gateway."
                ),
                reference_entity="refund",
                reference_id=str(reloaded.id),
            )
            if fail_notif is not None:
                queued_fail_notifs.append(fail_notif)
            self._session.commit()
            self._notifications.dispatch_push_for_notifications(queued_fail_notifs)
            failed_reload = self._tx_repo.get_refund_by_id(reloaded.id)
            assert failed_reload is not None
            return self._serialize_super_admin_refund(failed_reload)

        gw_status = gw_result.status.upper()
        if gw_status == "FAILED":
            reloaded.status = RefundStatus.FAILED
            reloaded.gateway_refund_reference = gw_result.refund_id or None
            reloaded.failure_reason = (
                gw_result.failure_code
                or "Xendit returned FAILED status for the refund request."
            )
            reloaded.processed_at = datetime.now(timezone.utc)
            self._audit.record_failure(
                actor=actor,
                action_type=AuditActionType.REFUND_MANAGEMENT,
                severity=AuditSeverity.MEDIUM,
                failure_reason=reloaded.failure_reason,
                description=(
                    f"Xendit returned FAILED for refund {reloaded.refund_reference}."
                ),
                target_entity="refund",
                target_id=str(reloaded.id),
            )
            self._session.commit()
            failed_reload = self._tx_repo.get_refund_by_id(reloaded.id)
            assert failed_reload is not None
            return self._serialize_super_admin_refund(failed_reload)

        processed_at = datetime.now(timezone.utc)
        reloaded.status = RefundStatus.COMPLETED
        reloaded.gateway_refund_reference = gw_result.refund_id or reloaded.refund_reference
        reloaded.processed_at = processed_at
        payment.status = PaymentStatus.REFUNDED
        tx.payment_status = PaymentStatus.REFUNDED

        previous_booking_status = booking.booking_status
        booking.payment_status = PaymentStatus.REFUNDED
        booking.booking_status = BookingStatus.CANCELLED
        booking.cancellation_reason = reloaded.reason
        self._session.add(
            BookingStatusHistory(
                booking_id=booking.id,
                previous_status=previous_booking_status,
                new_status=BookingStatus.CANCELLED,
                changed_by_user_id=None,
                reason=f"Refund approved ({reloaded.refund_reference}): {cleaned_reason}",
            )
        )

        payout_already_disbursed = False
        for payout in tx.payouts:
            if payout.status in {PayoutStatus.PENDING, PayoutStatus.SCHEDULED}:
                payout.status = PayoutStatus.CANCELLED
            elif payout.status == PayoutStatus.PAID:
                payout_already_disbursed = True
        if payout_already_disbursed:
            reloaded.failure_reason = (
                "Vendor payout already disbursed; manual settlement adjustment required."
            )

        self._audit.record_success(
            actor=actor,
            action_type=AuditActionType.REFUND_MANAGEMENT,
            severity=AuditSeverity.INFO,
            description=(
                f"Approved and completed refund {reloaded.refund_reference} "
                f"for booking {booking.booking_reference}."
            ),
            target_entity="refund",
            target_id=str(reloaded.id),
            metadata={
                "bookingId": str(booking.id),
                "gatewayRefundReference": reloaded.gateway_refund_reference,
                "gatewayStatus": gw_status,
                "payoutAlreadyDisbursed": payout_already_disbursed,
            },
        )
        queued_success_notifs: list[Notification] = []
        cust_ok = self._notifications.create_in_transaction(
            user_id=booking.customer_id,
            notification_type=NotificationType.PAYMENT_UPDATE,
            title="Refund Approved & Booking Cancelled",
            body=(
                f"Refund {reloaded.refund_reference} (PHP {reloaded.amount:,.2f}) for booking "
                f"{booking.booking_reference} has been processed."
            ),
            reference_entity="refund",
            reference_id=str(reloaded.id),
        )
        if cust_ok is not None:
            queued_success_notifs.append(cust_ok)
        if booking.vendor is not None:
            vendor_ok = self._notifications.create_in_transaction(
                user_id=booking.vendor.user_id,
                notification_type=NotificationType.BOOKING_UPDATE,
                title="Paid Booking Cancelled & Refunded",
                body=(
                    f"Booking {booking.booking_reference} has been cancelled and refunded "
                    f"({reloaded.refund_reference})."
                ),
                reference_entity="booking",
                reference_id=str(booking.id),
            )
            if vendor_ok is not None:
                queued_success_notifs.append(vendor_ok)

        self._session.commit()
        self._notifications.dispatch_push_for_notifications(queued_success_notifs)
        completed_reload = self._tx_repo.get_refund_by_id(reloaded.id)
        assert completed_reload is not None
        return self._serialize_super_admin_refund(completed_reload)

    @staticmethod
    def _serialize_customer_refund(refund: Refund) -> RefundDetailRead:
        payment = refund.payment
        booking = payment.booking
        return RefundDetailRead(
            id=refund.id,
            refund_reference=refund.refund_reference,
            booking_id=booking.id,
            booking_reference=booking.booking_reference,
            service_name=booking.service.name if booking.service else "",
            payment_id=payment.id,
            transaction_id=refund.transaction_id,
            amount=refund.amount,
            currency=payment.currency,
            reason=refund.reason,
            status=refund.status,
            gateway_refund_reference=refund.gateway_refund_reference,
            decision_reason=refund.decision_reason,
            failure_reason=refund.failure_reason,
            processed_at=refund.processed_at,
            created_at=refund.created_at,
            updated_at=refund.updated_at,
        )

    @staticmethod
    def _serialize_super_admin_refund(refund: Refund) -> SuperAdminRefundItemRead:
        payment = refund.payment
        booking = payment.booking
        tx = refund.transaction
        latest_payout = (
            max(tx.payouts, key=lambda p: p.created_at) if tx.payouts else None
        )
        return SuperAdminRefundItemRead(
            id=refund.id,
            refund_reference=refund.refund_reference,
            booking_id=booking.id,
            booking_reference=booking.booking_reference,
            service_title=booking.service.name if booking.service else None,
            customer_id=booking.customer_id,
            customer_display_name=(
                booking.customer.full_name or booking.customer.email
                if booking.customer
                else ""
            ),
            vendor_id=booking.vendor_id,
            vendor_business_name=(
                booking.vendor.business_name if booking.vendor else ""
            ),
            payment_id=payment.id,
            payment_reference=payment.payment_reference,
            payment_method=payment.payment_method.value,
            gateway_name=payment.gateway_name,
            gateway_transaction_reference=payment.gateway_transaction_reference,
            transaction_id=tx.id,
            amount=refund.amount,
            currency=payment.currency,
            reason=refund.reason,
            status=refund.status,
            gateway_refund_reference=refund.gateway_refund_reference,
            decision_reason=refund.decision_reason,
            failure_reason=refund.failure_reason,
            payout_status=latest_payout.status if latest_payout else None,
            reviewed_by_admin_id=refund.reviewed_by_admin_id,
            processed_at=refund.processed_at,
            created_at=refund.created_at,
            updated_at=refund.updated_at,
        )
