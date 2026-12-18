import uuid

from sqlalchemy import desc, func, select, update
from sqlalchemy.orm import Session, selectinload

from app.models.administration import SystemConfiguration
from app.models.base import RefundStatus
from app.models.bookings import Booking
from app.models.transactions import Payment, PaymentWebhook, Payout, Refund, Transaction
from app.models.vendors import VendorPayout, VendorProfile
from app.repositories.base import BaseRepository


class TransactionRepository(BaseRepository[Transaction]):
    """Repository for transactions, payments, webhooks, payouts, and fee config."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, Transaction)

    def get_system_config_value(self, config_key: str) -> str | None:
        stmt = select(SystemConfiguration.config_value).where(
            SystemConfiguration.config_key == config_key
        )
        return self._session.scalar(stmt)

    def get_payment_detail(self, payment_id: uuid.UUID) -> Payment | None:
        stmt = (
            select(Payment)
            .options(
                selectinload(Payment.transaction).selectinload(Transaction.platform_fee),
                selectinload(Payment.transaction).selectinload(Transaction.payouts),
                selectinload(Payment.booking),
            )
            .where(Payment.id == payment_id)
        )
        return self._session.scalar(stmt)

    def get_payment_by_gateway_reference(self, gateway_ref: str) -> Payment | None:
        stmt = (
            select(Payment)
            .options(
                selectinload(Payment.transaction).selectinload(Transaction.platform_fee),
                selectinload(Payment.transaction).selectinload(Transaction.payouts),
                selectinload(Payment.booking),
            )
            .where(Payment.gateway_transaction_reference == gateway_ref)
        )
        return self._session.scalar(stmt)

    def get_payment_by_reference(self, payment_reference: str) -> Payment | None:
        stmt = (
            select(Payment)
            .options(
                selectinload(Payment.transaction).selectinload(Transaction.platform_fee),
                selectinload(Payment.transaction).selectinload(Transaction.payouts),
                selectinload(Payment.booking),
            )
            .where(Payment.payment_reference == payment_reference)
        )
        return self._session.scalar(stmt)

    def get_webhook_by_event_id(self, gateway_event_id: str) -> PaymentWebhook | None:
        stmt = select(PaymentWebhook).where(
            PaymentWebhook.gateway_event_id == gateway_event_id
        )
        return self._session.scalar(stmt)

    def get_payout_for_transaction(self, transaction_id: uuid.UUID) -> Payout | None:
        stmt = select(Payout).where(Payout.transaction_id == transaction_id)
        return self._session.scalar(stmt)

    def list_customer_transactions(self, customer_id: uuid.UUID) -> list[Transaction]:
        stmt = (
            select(Transaction)
            .options(
                selectinload(Transaction.booking),
                selectinload(Transaction.vendor),
                selectinload(Transaction.payments),
                selectinload(Transaction.platform_fee),
                selectinload(Transaction.payouts),
            )
            .where(Transaction.customer_id == customer_id)
            .order_by(desc(Transaction.created_at))
        )
        return list(self._session.scalars(stmt).all())

    def list_vendor_transactions(self, vendor_id: uuid.UUID) -> list[Transaction]:
        stmt = (
            select(Transaction)
            .options(
                selectinload(Transaction.booking),
                selectinload(Transaction.customer),
                selectinload(Transaction.payments),
                selectinload(Transaction.platform_fee),
                selectinload(Transaction.payouts),
            )
            .where(Transaction.vendor_id == vendor_id)
            .order_by(desc(Transaction.created_at))
        )
        return list(self._session.scalars(stmt).all())

    def list_vendor_payouts(self, vendor_id: uuid.UUID) -> list[Payout]:
        stmt = (
            select(Payout)
            .options(
                selectinload(Payout.transaction).selectinload(Transaction.booking)
            )
            .where(Payout.vendor_id == vendor_id)
            .order_by(desc(Payout.created_at))
        )
        return list(self._session.scalars(stmt).all())

    def get_payout_by_id(self, payout_id: uuid.UUID) -> Payout | None:
        stmt = (
            select(Payout)
            .options(
                selectinload(Payout.vendor).selectinload(VendorProfile.payout_accounts),
                selectinload(Payout.transaction).selectinload(Transaction.booking),
                selectinload(Payout.transaction).selectinload(Transaction.refunds),
            )
            .where(Payout.id == payout_id)
        )
        return self._session.scalar(stmt)

    def claim_payout_for_completion(self, payout_id: uuid.UUID) -> bool:
        from app.models.base import PayoutStatus

        stmt = (
            update(Payout)
            .where(
                Payout.id == payout_id,
                Payout.status.in_([PayoutStatus.PENDING, PayoutStatus.SCHEDULED]),
            )
            .values(status=PayoutStatus.PAID)
        )
        result = self._session.execute(stmt)
        return (result.rowcount or 0) == 1

    def list_vendor_payout_accounts(self, vendor_id: uuid.UUID) -> list[VendorPayout]:
        stmt = select(VendorPayout).where(VendorPayout.vendor_profile_id == vendor_id)
        return list(self._session.scalars(stmt).all())

    def get_booking_with_payments(self, booking_id: uuid.UUID) -> Booking | None:
        stmt = (
            select(Booking)
            .options(
                selectinload(Booking.payments)
                .selectinload(Payment.transaction)
                .selectinload(Transaction.payouts),
                selectinload(Booking.service),
                selectinload(Booking.customer),
                selectinload(Booking.vendor),
            )
            .where(Booking.id == booking_id)
        )
        return self._session.scalar(stmt)

    def add_refund(self, refund: Refund) -> Refund:
        self._session.add(refund)
        self._session.flush()
        return refund

    def get_refund_by_id(self, refund_id: uuid.UUID) -> Refund | None:
        stmt = (
            select(Refund)
            .options(
                selectinload(Refund.payment)
                .selectinload(Payment.booking)
                .selectinload(Booking.service),
                selectinload(Refund.payment)
                .selectinload(Payment.booking)
                .selectinload(Booking.customer),
                selectinload(Refund.payment)
                .selectinload(Payment.booking)
                .selectinload(Booking.vendor),
                selectinload(Refund.transaction).selectinload(Transaction.payouts),
            )
            .where(Refund.id == refund_id)
        )
        return self._session.scalar(stmt)

    def get_active_refund_for_payment(self, payment_id: uuid.UUID) -> Refund | None:
        stmt = select(Refund).where(
            Refund.payment_id == payment_id,
            Refund.status.in_(
                [
                    RefundStatus.REQUESTED,
                    RefundStatus.PROCESSING,
                    RefundStatus.COMPLETED,
                ]
            ),
        )
        return self._session.scalar(stmt)

    def claim_refund_for_processing(self, refund_id: uuid.UUID) -> bool:
        stmt = (
            update(Refund)
            .where(
                Refund.id == refund_id,
                Refund.status == RefundStatus.REQUESTED,
            )
            .values(status=RefundStatus.PROCESSING)
        )
        result = self._session.execute(stmt)
        return (result.rowcount or 0) == 1

    def list_refunds_for_customer(self, customer_id: uuid.UUID) -> list[Refund]:
        stmt = (
            select(Refund)
            .join(Payment, Refund.payment_id == Payment.id)
            .join(Booking, Payment.booking_id == Booking.id)
            .options(
                selectinload(Refund.payment)
                .selectinload(Payment.booking)
                .selectinload(Booking.service),
            )
            .where(Booking.customer_id == customer_id)
            .order_by(desc(Refund.created_at))
        )
        return list(self._session.scalars(stmt).all())

    def list_refunds_for_admin(
        self,
        *,
        refund_status: RefundStatus | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Refund], int, int]:
        base_stmt = select(Refund)
        if refund_status is not None:
            base_stmt = base_stmt.where(Refund.status == refund_status)

        total = int(
            self._session.scalar(
                select(func.count()).select_from(base_stmt.subquery())
            )
            or 0
        )
        pending_count = int(
            self._session.scalar(
                select(func.count(Refund.id)).where(
                    Refund.status == RefundStatus.REQUESTED
                )
            )
            or 0
        )
        stmt = (
            base_stmt.options(
                selectinload(Refund.payment)
                .selectinload(Payment.booking)
                .selectinload(Booking.service),
                selectinload(Refund.payment)
                .selectinload(Payment.booking)
                .selectinload(Booking.customer),
                selectinload(Refund.payment)
                .selectinload(Payment.booking)
                .selectinload(Booking.vendor),
                selectinload(Refund.transaction).selectinload(Transaction.payouts),
            )
            .order_by(desc(Refund.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self._session.scalars(stmt).all()), total, pending_count
