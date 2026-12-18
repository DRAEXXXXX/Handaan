from datetime import date, time
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.session import session_scope
from app.models.base import PricingMethod, ServiceStatus
from app.models.marketplace import (
    Service,
    ServiceAvailability,
    ServiceCategory,
    ServiceImage,
    ServiceLocation,
    ServicePackage,
    ServicePricing,
)
from app.models.vendors import VendorProfile
from app.scripts.seeders.seeder_utils import (
    SeederStats,
    ensure_safe_seed_environment,
    get_or_create_by_id,
    get_or_create_by_unique,
    stable_seed_uuid,
)

CATEGORIES = [
    ("venues", "Venues", "Event pavilions, gardens, ballrooms, and private estates."),
    ("catering", "Catering", "Full-service banquet catering and specialty culinary bars."),
    ("photo-video", "Photo & Video", "Editorial event photography and same-day-edit films."),
    ("entertainment", "Entertainment", "Live acoustic quartets, bands, hosts, and DJs."),
    ("event-styling", "Event Styling", "Floral design, tablescapes, and thematic venue styling."),
    ("production", "Production", "Professional stage audio, ambient lighting, and LED walls."),
]

SERVICES = [
    (
        "grand-narra-pavilion",
        "venues",
        "Grand Narra Pavilion",
        "Glass-walled ridge pavilion with garden courtyard for up to 300 guests.",
        "Weddings & Receptions",
        Decimal("85000.00"),
        PricingMethod.PER_EVENT,
        "Tagaytay City & Cavite",
        "Tagaytay City",
        "Cavite",
        "CALABARZON",
    ),
    (
        "kusina-heritage-buffet",
        "catering",
        "Kusina Heritage Buffet",
        "Curated 5-course Filipino and continental banquet spread with uniformed staff.",
        "Weddings & Corporate Banquets",
        Decimal("950.00"),
        PricingMethod.PER_PERSON,
        "Metro Manila & CALABARZON",
        "Pasig City",
        "Metro Manila",
        "NCR",
    ),
    (
        "harana-strings-quartet",
        "entertainment",
        "Harana Live Quartet",
        "Ceremony strings and acoustic reception ensemble with custom repertoire.",
        "Ceremonies & Cocktail Hours",
        Decimal("28000.00"),
        PricingMethod.FIXED,
        "Metro Manila & Tagaytay",
        "Makati City",
        "Metro Manila",
        "NCR",
    ),
    (
        "sampaguita-floral-styling",
        "event-styling",
        "Sampaguita Floral & Event Styling",
        "Bespoke tropical floral arches, ceiling installations, and VIP table styling.",
        "Debuts & Weddings",
        Decimal("45000.00"),
        PricingMethod.PER_EVENT,
        "Metro Manila & Southern Luzon",
        "Taguig City",
        "Metro Manila",
        "NCR",
    ),
    (
        "tala-stage-lights-audio",
        "production",
        "Tala Lights & Stage Audio",
        "Line array PA sound system, intelligent moving heads, and sound engineer.",
        "Corporate Events & Concerts",
        Decimal("35000.00"),
        PricingMethod.HOURLY,
        "Luzon-wide",
        "Quezon City",
        "Metro Manila",
        "NCR",
    ),
]


def seed_marketplace(session: Session) -> SeederStats:
    stats = SeederStats("seed_marketplace")

    vendor = session.scalar(select(VendorProfile).limit(1))
    if vendor is None:
        raise RuntimeError("No VendorProfile found. Run seed_vendors first.")

    cat_map: dict[str, ServiceCategory] = {}
    for slug, name, desc in CATEGORIES:
        cat_map[slug] = get_or_create_by_unique(
            session,
            ServiceCategory,
            ServiceCategory.slug == slug,
            stable_seed_uuid(f"cat:{slug}"),
            lambda s=slug, n=name, d=desc: ServiceCategory(
                name=n,
                slug=s,
                description=d,
                is_active=True,
                is_seed_data=True,
            ),
            stats,
        )

    for (
        slug,
        cat_slug,
        name,
        desc,
        specialty,
        starting_price,
        pricing_method,
        coverage,
        city,
        province,
        region,
    ) in SERVICES:
        service = get_or_create_by_id(
            session,
            Service,
            stable_seed_uuid(f"service:{slug}"),
            lambda cs=cat_slug, n=name, d=desc, sp=specialty, pr=starting_price, pm=pricing_method, cov=coverage: Service(
                vendor_id=vendor.id,
                category_id=cat_map[cs].id,
                name=n,
                description=d,
                specialty=sp,
                starting_price=pr,
                pricing_method=pm,
                status=ServiceStatus.ACTIVE,
                service_coverage=cov,
                additional_requirements="50% reservation fee upon quotation acceptance.",
                is_seed_data=True,
            ),
            stats,
        )

        get_or_create_by_id(
            session,
            ServicePackage,
            stable_seed_uuid(f"pkg:{slug}:standard"),
            lambda srv=service, n=name, pr=starting_price: ServicePackage(
                service_id=srv.id,
                package_name=f"{n} — Signature Package",
                description="Complete standard setup for milestone celebrations.",
                included_items=["Setup & egress crew", "Dedicated coordinator", "Standard equipment"],
                exclusions=["Out-of-town transport beyond 50km"],
                price=pr,
                optional_addons=[{"name": "Extended Hour", "price": 5000}],
                is_active=True,
                is_seed_data=True,
            ),
            stats,
        )

        get_or_create_by_id(
            session,
            ServicePricing,
            stable_seed_uuid(f"pricing:{slug}:base"),
            lambda srv=service, pm=pricing_method, pr=starting_price: ServicePricing(
                service_id=srv.id,
                pricing_method=pm,
                base_amount=pr,
                currency="PHP",
                unit_label="head" if pm == PricingMethod.PER_PERSON else "event",
                min_units=50 if pm == PricingMethod.PER_PERSON else 1,
                max_units=500 if pm == PricingMethod.PER_PERSON else 1,
                is_seed_data=True,
            ),
            stats,
        )

        get_or_create_by_id(
            session,
            ServiceAvailability,
            stable_seed_uuid(f"avail:{slug}:dec2026"),
            lambda srv=service: ServiceAvailability(
                service_id=srv.id,
                available_date=date(2026, 12, 20),
                start_time=time(8, 0),
                end_time=time(22, 0),
                is_available=True,
                notes="Open for full-day reservation",
                is_seed_data=True,
            ),
            stats,
        )

        get_or_create_by_id(
            session,
            ServiceLocation,
            stable_seed_uuid(f"loc:{slug}:primary"),
            lambda srv=service, rg=region, pv=province, ct=city: ServiceLocation(
                service_id=srv.id,
                region=rg,
                province=pv,
                city=ct,
                service_radius_km=60,
                is_nationwide=False,
                is_seed_data=True,
            ),
            stats,
        )

        get_or_create_by_id(
            session,
            ServiceImage,
            stable_seed_uuid(f"img:{slug}:primary"),
            lambda srv=service, sl=slug, n=name: ServiceImage(
                service_id=srv.id,
                storage_reference=f"https://res.cloudinary.com/dfqsud2z/image/upload/v1/handaan/seed/services/{sl}.jpg",
                caption=f"{n} showcase preview",
                sort_order=0,
                is_primary=True,
                is_seed_data=True,
            ),
            stats,
        )

    stats.details["service_categories"] = session.scalar(
        select(func.count(ServiceCategory.id))
    ) or 0
    stats.details["services"] = session.scalar(select(func.count(Service.id))) or 0
    return stats


def main() -> None:
    ensure_safe_seed_environment()
    with session_scope() as session:
        stats = seed_marketplace(session)
        stats.print_summary()


if __name__ == "__main__":
    main()
