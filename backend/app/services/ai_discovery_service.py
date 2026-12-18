from __future__ import annotations

import hashlib
import json
import time
import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.base import BookingStatus, PricingMethod, ServiceStatus
from app.models.bookings import Booking
from app.models.identity import User
from app.models.marketplace import (
    DiscoveryQueryLog,
    Service,
    ServiceCategory,
)
from app.models.vendors import VendorProfile
from app.schemas.ai_discovery import (
    AiCriteriaRefineRequest,
    AiDiscoverRequest,
    AiDiscoverResponse,
    AiExtractedBrief,
    AiMatchedServiceRead,
)
from app.services.errors import ValidationError
from app.services.slm_adapter import (
    ExtractionResult,
    SlmDiscoveryAdapter,
)

ACTIVE_CONFLICTING_BOOKING_STATUSES: tuple[BookingStatus, ...] = (
    BookingStatus.PENDING_CONFIRMATION,
    BookingStatus.AWAITING_PAYMENT,
    BookingStatus.CONFIRMED,
    BookingStatus.IN_PROGRESS,
)

CATEGORY_ALIAS_MAP: dict[str, tuple[str, ...]] = {
    "catering": ("catering", "food", "buffet", "culinary", "kusina", "lechon"),
    "venues": ("venues", "venue", "pavilion", "hall", "ballroom", "resort", "garden"),
    "photo-video": (
        "photo-video",
        "photography",
        "videography",
        "photo",
        "video",
        "photographer",
        "videographer",
    ),
    "entertainment": (
        "entertainment",
        "music",
        "band",
        "quartet",
        "dj",
        "host",
        "emcee",
        "acoustic",
    ),
    "event-styling": (
        "event-styling",
        "styling",
        "decor",
        "floral",
        "flowers",
        "backdrop",
        "design",
    ),
    "production": (
        "production",
        "lights",
        "sound",
        "audio",
        "stage",
        "led",
        "av",
    ),
}


class AiDiscoveryService:
    """Service orchestrating safe SLM/NLP extraction and grounded SQL service matching."""

    def __init__(
        self,
        session: Session,
        *,
        adapter: SlmDiscoveryAdapter,
    ) -> None:
        self._session = session
        self._adapter = adapter

    def discover(
        self,
        request: AiDiscoverRequest,
        *,
        actor: User | None = None,
    ) -> AiDiscoverResponse:
        """Extract structured event criteria and match against authoritative SQL services."""
        started = time.perf_counter()
        extraction: ExtractionResult = self._adapter.extract_event_brief(
            request.query,
            reference_date=request.reference_date,
        )
        matches = self._match_services(extraction.brief)
        latency_ms = max(0, int((time.perf_counter() - started) * 1000))

        self._record_telemetry(
            raw_fingerprint_input=request.query,
            query_length=len(request.query),
            extraction_mode=extraction.extraction_mode,
            provider_name=extraction.provider_name,
            brief=extraction.brief,
            matched_count=len(matches),
            latency_ms=latency_ms,
            fallback_used=(extraction.extraction_mode == "deterministic_fallback"),
            is_refinement=False,
            actor=actor,
        )

        return AiDiscoverResponse(
            query=request.query,
            extraction_mode=extraction.extraction_mode,
            provider_name=extraction.provider_name,
            brief=extraction.brief,
            matches=matches,
            fallback_reason=extraction.fallback_reason,
        )

    def refine(
        self,
        request: AiCriteriaRefineRequest,
        *,
        actor: User | None = None,
    ) -> AiDiscoverResponse:
        """Refine grounded SQL service matches from user-edited criteria and prior context."""
        started = time.perf_counter()
        merged_brief = self._merge_refinement_brief(request)
        matches = self._match_services(merged_brief)
        latency_ms = max(0, int((time.perf_counter() - started) * 1000))

        canonical_summary = self._build_refinement_summary(merged_brief)
        canonical_fingerprint = json.dumps(
            merged_brief.model_dump(mode="json"),
            sort_keys=True,
        )
        self._record_telemetry(
            raw_fingerprint_input=canonical_fingerprint,
            query_length=len(canonical_summary),
            extraction_mode="deterministic",
            provider_name="refinement",
            brief=merged_brief,
            matched_count=len(matches),
            latency_ms=latency_ms,
            fallback_used=False,
            is_refinement=True,
            actor=actor,
        )

        return AiDiscoverResponse(
            query=canonical_summary,
            extraction_mode="deterministic",
            provider_name="refinement",
            brief=merged_brief,
            matches=matches,
            fallback_reason=None,
        )

    def _merge_refinement_brief(
        self,
        request: AiCriteriaRefineRequest,
    ) -> AiExtractedBrief:
        prev = request.previous_brief
        event_type = request.event_type if request.event_type is not None else (
            prev.event_type if prev is not None else None
        )
        required_categories = (
            list(request.required_categories)
            if request.required_categories
            else (list(prev.required_categories) if prev is not None else [])
        )
        location = request.location if request.location is not None else (
            prev.location if prev is not None else None
        )
        city = request.city if request.city is not None else (
            prev.city if prev is not None else None
        )
        if city is None and location is not None:
            city = location
        elif location is None and city is not None:
            location = city

        budget_min = (
            request.budget_min_php
            if request.budget_min_php is not None
            else (
                None
                if (
                    request.budget_max_php is not None
                    and prev is not None
                    and prev.budget_min_php is not None
                    and (
                        prev.budget_min_php == prev.budget_max_php
                        or request.budget_max_php < prev.budget_min_php
                    )
                )
                else (prev.budget_min_php if prev is not None else None)
            )
        )
        budget_max = (
            request.budget_max_php
            if request.budget_max_php is not None
            else (prev.budget_max_php if prev is not None else None)
        )
        if (
            budget_min is not None
            and budget_max is not None
            and budget_min > budget_max
        ):
            raise ValidationError(
                "Refined budget_min_php cannot exceed budget_max_php."
            )

        guest_count = (
            request.guest_count
            if request.guest_count is not None
            else (prev.guest_count if prev is not None else None)
        )
        event_date = (
            request.event_date
            if request.event_date is not None
            else (prev.event_date if prev is not None else None)
        )

        missing_fields: list[str] = []
        clarification_prompts: list[str] = []
        if not required_categories:
            missing_fields.append("required_categories")
            clarification_prompts.append(
                "Select one or more service categories (for example catering, venues, or photo-video)."
            )
        if city is None and location is None:
            missing_fields.append("location")
            clarification_prompts.append("Specify the target city or venue area.")
        if budget_max is None:
            missing_fields.append("budget_max_php")
            clarification_prompts.append(
                "Set an estimated maximum budget in PHP to filter matching services."
            )
        if event_date is None:
            missing_fields.append("event_date")
            clarification_prompts.append(
                "Provide your target event date to verify live service availability."
            )

        confidence_notes = [
            "Criteria refined from explicit user parameters and validated against SQL records."
        ]
        if prev is not None:
            confidence_notes.append(
                "Preserved un-overridden fields from previous discovery brief."
            )

        return AiExtractedBrief(
            event_type=event_type,
            required_categories=required_categories,
            location=location,
            city=city,
            budget_min_php=budget_min,
            budget_max_php=budget_max,
            guest_count=guest_count,
            event_date=event_date,
            ambiguous_fields=[],
            missing_fields=missing_fields,
            clarification_prompts=clarification_prompts,
            confidence_notes=confidence_notes,
        )

    def _match_services(self, brief: AiExtractedBrief) -> list[AiMatchedServiceRead]:
        stmt = (
            select(Service)
            .join(Service.category)
            .join(Service.vendor)
            .where(
                Service.deleted_at.is_(None),
                Service.status == ServiceStatus.ACTIVE,
                ServiceCategory.is_active.is_(True),
                VendorProfile.deleted_at.is_(None),
                VendorProfile.is_active.is_(True),
            )
            .options(
                selectinload(Service.category),
                selectinload(Service.vendor),
                selectinload(Service.pricing_tiers),
                selectinload(Service.locations),
                selectinload(Service.availabilities),
            )
            .order_by(Service.created_at.asc())
        )
        candidates = list(self._session.scalars(stmt).all())
        if not candidates:
            return []

        conflicting_service_ids: set[uuid.UUID] = set()
        if brief.event_date is not None:
            conflict_stmt = select(Booking.service_id).where(
                Booking.service_date == brief.event_date,
                Booking.booking_status.in_(ACTIVE_CONFLICTING_BOOKING_STATUSES),
            )
            conflicting_service_ids = set(self._session.scalars(conflict_stmt).all())

        scored_matches: list[AiMatchedServiceRead] = []
        for service in candidates:
            scored = self._evaluate_candidate(
                service=service,
                brief=brief,
                conflicting_service_ids=conflicting_service_ids,
            )
            if scored is not None:
                scored_matches.append(scored)

        scored_matches.sort(
            key=lambda item: (
                -item.match_score,
                float(item.starting_price),
                item.name.lower(),
            )
        )
        return scored_matches

    def _evaluate_candidate(
        self,
        *,
        service: Service,
        brief: AiExtractedBrief,
        conflicting_service_ids: set[uuid.UUID],
    ) -> AiMatchedServiceRead | None:
        reasons: list[str] = []
        score = 0.25

        # 1. Category grounding
        if brief.required_categories:
            matched_cat = self._matches_category(
                category=service.category,
                required_categories=brief.required_categories,
            )
            if not matched_cat:
                return None
            score += 0.30
            reasons.append(
                f"Category matches {service.category.name} ({service.category.slug})"
            )
        else:
            reasons.append(
                f"Active {service.category.name} service ({service.category.slug})"
            )

        # 2. Location grounding
        target_location = brief.city or brief.location
        if target_location:
            location_reason = self._match_location(
                service=service,
                target_location=target_location,
            )
            if location_reason is None:
                return None
            score += 0.20
            reasons.append(location_reason)

        # 3. Date availability grounding
        is_available_on_date: bool | None = None
        if brief.event_date is not None:
            availability_ok, availability_reason = self._check_date_availability(
                service=service,
                event_date=brief.event_date,
                conflicting_service_ids=conflicting_service_ids,
            )
            if not availability_ok:
                return None
            is_available_on_date = True
            score += 0.15
            reasons.append(availability_reason)

        # 4. Budget & pricing grounding
        budget_ok, budget_score_delta, budget_reason = self._evaluate_budget(
            service=service,
            brief=brief,
        )
        if not budget_ok:
            return None
        score += budget_score_delta
        if budget_reason:
            reasons.append(budget_reason)

        # 5. Event type / specialty / rating signals
        if brief.event_type:
            haystack = " ".join(
                part
                for part in (service.name, service.specialty, service.description)
                if part
            ).lower()
            if brief.event_type.lower() in haystack:
                score += 0.05
                reasons.append(f"Service description mentions {brief.event_type}")

        if service.vendor.average_rating > Decimal("0.00"):
            reasons.append(
                f"Vendor rating {service.vendor.average_rating:.2f}/5.00"
            )

        bounded_score = round(min(1.0, max(0.0, score)), 4)
        return AiMatchedServiceRead(
            service_id=service.id,
            vendor_id=service.vendor.id,
            vendor_name=service.vendor.business_name,
            category_id=service.category.id,
            category_name=service.category.name,
            category_slug=service.category.slug,
            name=service.name,
            specialty=service.specialty,
            starting_price=service.starting_price,
            pricing_method=service.pricing_method,
            service_coverage=service.service_coverage,
            is_available_on_date=is_available_on_date,
            match_score=bounded_score,
            match_reasons=reasons,
        )

    def _matches_category(
        self,
        *,
        category: ServiceCategory,
        required_categories: list[str],
    ) -> bool:
        slug_lower = category.slug.lower()
        name_lower = category.name.lower()
        aliases = CATEGORY_ALIAS_MAP.get(slug_lower, (slug_lower,))
        for req in required_categories:
            req_lower = req.strip().lower()
            if not req_lower:
                continue
            if req_lower == slug_lower or req_lower in name_lower or name_lower in req_lower:
                return True
            if req_lower in aliases or any(alias in req_lower for alias in aliases):
                return True
        return False

    def _match_location(
        self,
        *,
        service: Service,
        target_location: str,
    ) -> str | None:
        needle = target_location.strip().lower()
        generic_geo_words = {
            "city",
            "province",
            "region",
            "municipality",
            "island",
            "metro",
            "area",
            "district",
            "barangay",
            "philippines",
        }
        needle_tokens = [
            tok
            for tok in needle.replace(",", " ").split()
            if len(tok) >= 3 and tok not in generic_geo_words
        ]

        if service.locations:
            for loc in service.locations:
                if loc.is_nationwide:
                    return "Nationwide service coverage (ServiceLocation)"
                haystack = " ".join(
                    part for part in (loc.city, loc.province, loc.region) if part
                ).lower()
                if needle in haystack or any(tok in haystack for tok in needle_tokens):
                    return f"Serves {loc.city}, {loc.province}"
            return None

        coverage_source = (
            service.service_coverage.strip()
            or service.vendor.service_coverage.strip()
        )
        coverage = coverage_source.lower()
        if "nationwide" in coverage:
            return f"Coverage includes nationwide service ({coverage_source})"
        if needle in coverage or any(tok in coverage for tok in needle_tokens):
            return f"Service coverage includes {coverage_source}"
        return None

    def _check_date_availability(
        self,
        *,
        service: Service,
        event_date: date,
        conflicting_service_ids: set[uuid.UUID],
    ) -> tuple[bool, str]:
        if service.id in conflicting_service_ids:
            return False, ""
        for slot in service.availabilities:
            if slot.available_date == event_date:
                if not slot.is_available:
                    return False, ""
                return True, f"Confirmed open slot on {event_date.isoformat()}"
        return True, f"No blackout or active booking conflict on {event_date.isoformat()}"

    def _evaluate_budget(
        self,
        *,
        service: Service,
        brief: AiExtractedBrief,
    ) -> tuple[bool, float, str | None]:
        base_amount = service.starting_price
        matched_tier = None
        if service.pricing_tiers:
            sorted_tiers = sorted(service.pricing_tiers, key=lambda tier: tier.base_amount)
            matched_tier = sorted_tiers[0]
            if brief.guest_count is not None:
                for tier in sorted_tiers:
                    min_ok = tier.min_units is None or brief.guest_count >= tier.min_units
                    max_ok = tier.max_units is None or brief.guest_count <= tier.max_units
                    if min_ok and max_ok:
                        matched_tier = tier
                        break
            base_amount = matched_tier.base_amount

        effective_method = (
            matched_tier.pricing_method
            if matched_tier is not None
            else service.pricing_method
        )

        estimated_total: Decimal
        cost_label: str
        if effective_method == PricingMethod.PER_PERSON and brief.guest_count is not None:
            estimated_total = (base_amount * Decimal(brief.guest_count)).quantize(
                Decimal("0.01")
            )
            cost_label = (
                f"Estimated PHP {estimated_total:,.2f} for {brief.guest_count} guests "
                f"(PHP {base_amount:,.2f}/person)"
            )
        elif effective_method == PricingMethod.PER_PERSON:
            estimated_total = base_amount
            cost_label = (
                f"Per-person rate starting at PHP {base_amount:,.2f}/person"
            )
        elif effective_method == PricingMethod.CUSTOM_QUOTATION:
            estimated_total = base_amount
            cost_label = f"Custom quotation starting at PHP {base_amount:,.2f}"
        else:
            estimated_total = base_amount
            cost_label = f"Starting price PHP {base_amount:,.2f}"

        if brief.budget_max_php is not None and estimated_total > brief.budget_max_php:
            return False, 0.0, None
        is_explicit_range_floor = (
            brief.budget_min_php is not None
            and (
                brief.budget_max_php is None
                or brief.budget_min_php < brief.budget_max_php
            )
        )
        if (
            is_explicit_range_floor
            and effective_method != PricingMethod.PER_PERSON
            and estimated_total < brief.budget_min_php  # type: ignore[operator]
        ):
            return False, 0.0, None

        if brief.budget_max_php is not None:
            return (
                True,
                0.15,
                f"{cost_label} within PHP {brief.budget_max_php:,.2f} budget",
            )
        return True, 0.05, cost_label

    def _build_refinement_summary(self, brief: AiExtractedBrief) -> str:
        parts: list[str] = ["Refined search"]
        if brief.event_type:
            parts.append(f"event={brief.event_type}")
        if brief.required_categories:
            parts.append(f"categories={','.join(brief.required_categories)}")
        if brief.city or brief.location:
            parts.append(f"location={brief.city or brief.location}")
        if brief.guest_count is not None:
            parts.append(f"guests={brief.guest_count}")
        if brief.budget_max_php is not None:
            parts.append(f"max_budget=PHP {brief.budget_max_php:.2f}")
        if brief.event_date is not None:
            parts.append(f"date={brief.event_date.isoformat()}")
        return " | ".join(parts)

    def _record_telemetry(
        self,
        *,
        raw_fingerprint_input: str,
        query_length: int,
        extraction_mode: str,
        provider_name: str,
        brief: AiExtractedBrief,
        matched_count: int,
        latency_ms: int,
        fallback_used: bool,
        is_refinement: bool,
        actor: User | None,
    ) -> None:
        query_hash = hashlib.sha256(
            raw_fingerprint_input.strip().lower().encode("utf-8")
        ).hexdigest()
        if actor is None:
            actor_role = "guest"
        elif actor.administrator is not None:
            actor_role = "administrator"
        elif actor.vendor_profile is not None:
            actor_role = "vendor"
        else:
            actor_role = "customer"
        log = DiscoveryQueryLog(
            query_hash=query_hash,
            query_length=query_length,
            extraction_mode=extraction_mode,
            provider_name=provider_name,
            extracted_event_type=brief.event_type,
            extracted_categories=list(brief.required_categories),
            matched_service_count=matched_count,
            latency_ms=latency_ms,
            fallback_used=fallback_used,
            is_refinement=is_refinement,
            actor_role=actor_role,
            user_id=actor.id if actor is not None else None,
        )
        self._session.add(log)
        self._session.commit()
