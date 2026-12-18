from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.session import session_scope
from app.models.base import (
    PaymentMethodType,
    PaymentStatus,
    PayoutStatus,
    RefundStatus,
    TransactionType,
)
from app.models.bookings import Booking
from app.models.transactions import (
    Payment,
    PaymentWebhook,
    Payout,
    PlatformFee,
    Refund,
    Transaction,
)
from app.scripts.seeders.seeder_utils import (
    SeederStats,
    ensure_safe_seed_environment,
    get_or_create_by_id,
    get_or_create_by_unique,
    stable_seed_uuid,
)


def seed_transactions(session: Session) -> SeederStats:
    stats = SeederStats("seed_transactions")
    now = datetime.now(timezone.utc)

    b1 = session.scalar(select(Booking).where(Booking.booking_reference == "BK-2027-0001"))
    b2 = session.scalar(select(Booking).where(Booking.booking_reference == "BK-2027-0002"))
    if b1 is None or b2 is None:
        raise RuntimeError("Bookings missing. Run seed_bookings first.")

    tx1 = get_or_create_by_unique(
        session,
        Transaction,
        Transaction.transaction_reference == "TXN-2027-0001",
        stable_seed_uuid("tx:TXN-2027-0001"),
        lambda: Transaction(
            transaction_reference="TXN-2027-0001",
            booking_id=b1.id,
            customer_id=b1.customer_id,
            vendor_id=b1.vendor_id,
            transaction_type=TransactionType.BOOKING_PAYMENT,
            gross_amount=Decimal("205000.00"),
            platform_fee_amount=Decimal("20500.00"),
            vendor_payable_amount=Decimal("184500.00"),
            currency="PHP",
            payment_status=PaymentStatus.PAID,
            financial_snapshot={"fee_rate": "10.00", "booking_ref": b1.booking_reference},
            is_seed_data=True,
        ),
        stats,
    )
    tx2 = get_or_create_by_unique(
        session,
        Transaction,
        Transaction.transaction_reference == "TXN-2027-0002",
        stable_seed_uuid("tx:TXN-2027-0002"),
        lambda: Transaction(
            transaction_reference="TXN-2027-0002",
            booking_id=b2.id,
            customer_id=b2.customer_id,
            vendor_id=b2.vendor_id,
            transaction_type=TransactionType.BOOKING_PAYMENT,
            gross_amount=Decimal("120000.00"),
            platform_fee_amount=Decimal("12000.00"),
            vendor_payable_amount=Decimal("108000.00"),
            currency="PHP",
            payment_status=PaymentStatus.PENDING,
            financial_snapshot={"fee_rate": "10.00", "booking_ref": b2.booking_reference},
            is_seed_data=True,
        ),
        stats,
    )

    pay1 = get_or_create_by_unique(
        session,
        Payment,
        Payment.payment_reference == "PAY-2027-0001",
        stable_seed_uuid("pay:PAY-2027-0001"),
        lambda: Payment(
            transaction_id=tx1.id,
            booking_id=b1.id,
            payment_reference="PAY-2027-0001",
            payment_method=PaymentMethodType.XENDIT_QRPH,
            gateway_name="xendit",
            gateway_transaction_reference="xnd_inv_seed_0001",
            amount=Decimal("205000.00"),
            currency="PHP",
            status=PaymentStatus.PAID,
            paid_at=now,
            is_seed_data=True,
        ),
        stats,
    )
    get_or_create_by_unique(
        session,
        Payment,
        Payment.payment_reference == "PAY-2027-0002",
        stable_seed_uuid("pay:PAY-2027-0002"),
        lambda: Payment(
            transaction_id=tx2.id,
            booking_id=b2.id,
            payment_reference="PAY-2027-0002",
            payment_method=PaymentMethodType.XENDIT_BANK_TRANSFER,
            gateway_name="xendit",
            gateway_transaction_reference="xnd_inv_seed_0002",
            amount=Decimal("120000.00"),
            currency="PHP",
            status=PaymentStatus.PENDING,
            is_seed_data=True,
        ),
        stats,
    )

    for key, tx, fee_amt in [
        ("tx1", tx1, Decimal("20500.00")),
        ("tx2", tx2, Decimal("12000.00")),
    ]:
        get_or_create_by_unique(
            session,
            PlatformFee,
            PlatformFee.transaction_id == tx.id,
            stable_seed_uuid(f"fee:{key}"),
            lambda t=tx, fa=fee_amt: PlatformFee(
                transaction_id=t.id,
                fee_rate_percent=Decimal("10.00"),
                fee_amount=fa,
                currency="PHP",
                notes="Standard 10% platform commission",
                is_seed_data=True,
            ),
            stats,
        )

    get_or_create_by_unique(
        session,
        Payout,
        Payout.payout_reference == "POUT-2027-0001",
        stable_seed_uuid("payout:POUT-2027-0001"),
        lambda: Payout(
            vendor_id=b1.vendor_id,
            transaction_id=tx1.id,
            payout_reference="POUT-2027-0001",
            amount=Decimal("184500.00"),
            currency="PHP",
            gateway_payout_reference="xnd_disb_seed_0001",
            status=PayoutStatus.PAID,
            disbursed_at=now,
            is_seed_data=True,
        ),
        stats,
    )

    get_or_create_by_unique(
        session,
        Refund,
        Refund.refund_reference == "REF-2027-0001",
        stable_seed_uuid("refund:REF-2027-0001"),
        lambda: Refund(
            payment_id=pay1.id,
            transaction_id=tx1.id,
            refund_reference="REF-2027-0001",
            amount=Decimal("5000.00"),
            reason="Partial goodwill adjustment for late soundcheck",
            status=RefundStatus.COMPLETED,
            processed_at=now,
            is_seed_data=True,
        ),
        stats,
    )

    get_or_create_by_unique(
        session,
        PaymentWebhook,
        PaymentWebhook.gateway_event_id == "xnd_evt_seed_0001",
        stable_seed_uuid("webhook:xnd_evt_seed_0001"),
        lambda: PaymentWebhook(
            gateway_name="xendit",
            gateway_event_id="xnd_evt_seed_0001",
            event_type="invoice.paid",
            payload_snapshot={"id": "xnd_inv_seed_0001", "status": "PAID"},
            processed=True,
            processed_at=now,
            related_payment_id=pay1.id,
            is_seed_data=True,
        ),
        stats,
    )

    stats.details["transactions"] = session.scalar(select(func.count(Transaction.id))) or 0
    stats.details["payments"] = session.scalar(select(func.count(Payment.id))) or 0
    return stats


def main() -> None:
    ensure_safe_seed_environment()
    with session_scope() as session:
        stats = seed_transactions(session)
        stats.print_summary()


if __name__ == "__main__":
    main()
