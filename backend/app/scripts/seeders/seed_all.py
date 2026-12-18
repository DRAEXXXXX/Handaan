from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.session import session_scope
from app.models.bookings import Booking
from app.models.events import Event
from app.models.identity import Administrator, User
from app.models.marketplace import Service
from app.models.transactions import Payment
from app.models.vendors import VendorProfile
from app.scripts.seeders.seed_admins import seed_admins
from app.scripts.seeders.seed_bookings import seed_bookings
from app.scripts.seeders.seed_customers import seed_customers
from app.scripts.seeders.seed_events import seed_events
from app.scripts.seeders.seed_marketplace import seed_marketplace
from app.scripts.seeders.seed_notifications import seed_notifications
from app.scripts.seeders.seed_transactions import seed_transactions
from app.scripts.seeders.seed_vendors import seed_vendors
from app.scripts.seeders.seeder_utils import SeederStats, ensure_safe_seed_environment


def seed_all(session: Session) -> SeederStats:
    """Run all Handaan seeders in dependency order within a transaction."""
    total = SeederStats("seed_all")

    for fn in (
        seed_admins,
        seed_customers,
        seed_vendors,
        seed_marketplace,
        seed_events,
        seed_bookings,
        seed_transactions,
        seed_notifications,
    ):
        part = fn(session)
        part.print_summary()
        total.merge(part)

    total.details = {
        "users": session.scalar(select(func.count(User.id))) or 0,
        "administrators": session.scalar(select(func.count(Administrator.id))) or 0,
        "vendor_profiles": session.scalar(select(func.count(VendorProfile.id))) or 0,
        "services": session.scalar(select(func.count(Service.id))) or 0,
        "events": session.scalar(select(func.count(Event.id))) or 0,
        "bookings": session.scalar(select(func.count(Booking.id))) or 0,
        "payments": session.scalar(select(func.count(Payment.id))) or 0,
    }
    return total


def main() -> None:
    ensure_safe_seed_environment()
    with session_scope() as session:
        summary = seed_all(session)
        summary.print_summary()


if __name__ == "__main__":
    main()
