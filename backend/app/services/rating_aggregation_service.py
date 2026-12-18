from __future__ import annotations

import uuid
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.communications import Rating, Review
from app.models.vendors import VendorProfile
from app.services.errors import NotFoundError


class RatingAggregationService:
    """Recalculates authoritative vendor Rating and VendorProfile aggregates."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def recalculate_vendor_rating(self, vendor_id: uuid.UUID) -> Rating:
        """Recompute Rating and VendorProfile totals from published reviews only."""
        vendor = self._session.scalar(
            select(VendorProfile).where(VendorProfile.id == vendor_id)
        )
        if vendor is None:
            raise NotFoundError("Vendor profile not found for rating aggregation.")

        published_scores = list(
            self._session.scalars(
                select(Review.rating_score).where(
                    Review.vendor_id == vendor_id,
                    Review.is_published.is_(True),
                )
            ).all()
        )

        total_reviews = len(published_scores)
        star_counts = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        for score in published_scores:
            if score in star_counts:
                star_counts[score] += 1

        if total_reviews == 0:
            average_score = Decimal("0.00")
        else:
            average_score = (
                Decimal(sum(published_scores)) / Decimal(total_reviews)
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        rating = self._session.scalar(
            select(Rating).where(Rating.vendor_id == vendor_id)
        )
        if rating is None:
            rating = Rating(vendor_id=vendor_id)
            self._session.add(rating)

        rating.average_score = average_score
        rating.total_reviews = total_reviews
        rating.five_star_count = star_counts[5]
        rating.four_star_count = star_counts[4]
        rating.three_star_count = star_counts[3]
        rating.two_star_count = star_counts[2]
        rating.one_star_count = star_counts[1]

        vendor.average_rating = average_score
        vendor.total_reviews = total_reviews

        self._session.flush()
        return rating
