from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.base import PricingMethod

ExtractionModeLiteral = Literal["slm", "deterministic", "deterministic_fallback"]

_FORBIDDEN_CONTROL_CHARS = tuple(
    chr(code) for code in (*range(0x00, 0x09), 0x0B, 0x0C, *range(0x0E, 0x20), 0x7F)
)


def _validate_and_normalize_text(
    value: str,
    *,
    field_name: str,
    min_length: int | None = None,
    max_length: int | None = None,
) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string.")
    if any(ch in _FORBIDDEN_CONTROL_CHARS for ch in value):
        raise ValueError(f"{field_name} contains disallowed control characters.")
    normalized = " ".join(value.split())
    if min_length is not None and len(normalized) < min_length:
        raise ValueError(
            f"{field_name} must be at least {min_length} characters long."
        )
    if max_length is not None and len(normalized) > max_length:
        raise ValueError(f"{field_name} must not exceed {max_length} characters.")
    return normalized


def _validate_optional_clean_str(
    value: str | None,
    *,
    field_name: str,
    max_length: int = 120,
) -> str | None:
    if value is None:
        return None
    cleaned = _validate_and_normalize_text(
        value,
        field_name=field_name,
        max_length=max_length,
    )
    return cleaned or None


def _reject_bool_numeric(value: object, *, field_name: str) -> object:
    if isinstance(value, bool):
        raise ValueError(f"{field_name} cannot be a boolean value.")
    return value


def _validate_finite_decimal(value: object, *, field_name: str) -> Decimal | None:
    if value is None:
        return None
    _reject_bool_numeric(value, field_name=field_name)
    try:
        dec = Decimal(str(value)) if not isinstance(value, Decimal) else value
    except Exception as exc:
        raise ValueError(f"{field_name} must be a valid numeric amount.") from exc
    if not dec.is_finite():
        raise ValueError(f"{field_name} must be a finite numeric amount.")
    if dec < Decimal("0.00"):
        raise ValueError(f"{field_name} cannot be negative.")
    return dec.quantize(Decimal("0.01"))


class AiDiscoverRequest(BaseModel):
    """Untrusted natural-language service discovery request submitted by a user."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=5, max_length=1000)
    reference_date: date | None = None

    @field_validator("query", mode="before")
    @classmethod
    def _clean_query(cls, value: object) -> str:
        return _validate_and_normalize_text(
            value,  # type: ignore[arg-type]
            field_name="query",
            min_length=5,
            max_length=1000,
        )

    @field_validator("reference_date", mode="before")
    @classmethod
    def _reject_bool_date(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("reference_date must be a valid calendar date.")
        return value


class AiExtractedBrief(BaseModel):
    """Structured event requirements extracted cleanly without fabricated defaults."""

    model_config = ConfigDict(extra="forbid")

    event_type: str | None = Field(default=None, max_length=64)
    required_categories: list[str] = Field(default_factory=list, max_length=12)
    location: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=120)
    budget_min_php: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    budget_max_php: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    guest_count: int | None = Field(default=None, ge=1, le=50000)
    event_date: date | None = None
    ambiguous_fields: list[str] = Field(default_factory=list, max_length=12)
    missing_fields: list[str] = Field(default_factory=list, max_length=12)
    clarification_prompts: list[str] = Field(default_factory=list, max_length=12)
    confidence_notes: list[str] = Field(default_factory=list, max_length=12)

    @field_validator("event_type", "location", "city", mode="before")
    @classmethod
    def _clean_optional_str(cls, value: object, info) -> str | None:
        return _validate_optional_clean_str(
            value,  # type: ignore[arg-type]
            field_name=str(info.field_name),
        )

    @field_validator("budget_min_php", "budget_max_php", mode="before")
    @classmethod
    def _clean_budget(cls, value: object, info) -> Decimal | None:
        return _validate_finite_decimal(value, field_name=str(info.field_name))

    @field_validator("guest_count", mode="before")
    @classmethod
    def _clean_guest_count(cls, value: object) -> object:
        return _reject_bool_numeric(value, field_name="guest_count")

    @field_validator("event_date", mode="before")
    @classmethod
    def _clean_event_date(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("event_date must be a valid calendar date.")
        return value

    @field_validator(
        "required_categories",
        "ambiguous_fields",
        "missing_fields",
        "clarification_prompts",
        "confidence_notes",
        mode="before",
    )
    @classmethod
    def _clean_str_list(cls, value: object, info) -> list[str]:
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError(f"{info.field_name} must be a list of strings.")
        cleaned: list[str] = []
        seen: set[str] = set()
        for item in value:
            text = _validate_and_normalize_text(
                item,
                field_name=str(info.field_name),
                min_length=1,
                max_length=240,
            )
            key = text.lower()
            if key not in seen:
                seen.add(key)
                cleaned.append(text)
        return cleaned

    @model_validator(mode="after")
    def _validate_budget_order(self) -> "AiExtractedBrief":
        if (
            self.budget_min_php is not None
            and self.budget_max_php is not None
            and self.budget_min_php > self.budget_max_php
        ):
            raise ValueError("budget_min_php cannot exceed budget_max_php.")
        return self


class AiCriteriaRefineRequest(BaseModel):
    """User-reviewed/modified discovery criteria submitted for grounded SQL refinement."""

    model_config = ConfigDict(extra="forbid")

    event_type: str | None = Field(default=None, max_length=64)
    required_categories: list[str] = Field(default_factory=list, max_length=12)
    location: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=120)
    budget_min_php: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    budget_max_php: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    guest_count: int | None = Field(default=None, ge=1, le=50000)
    event_date: date | None = None
    previous_brief: AiExtractedBrief | None = None

    @field_validator("event_type", "location", "city", mode="before")
    @classmethod
    def _clean_optional_str(cls, value: object, info) -> str | None:
        return _validate_optional_clean_str(
            value,  # type: ignore[arg-type]
            field_name=str(info.field_name),
        )

    @field_validator("budget_min_php", "budget_max_php", mode="before")
    @classmethod
    def _clean_budget(cls, value: object, info) -> Decimal | None:
        return _validate_finite_decimal(value, field_name=str(info.field_name))

    @field_validator("guest_count", mode="before")
    @classmethod
    def _clean_guest_count(cls, value: object) -> object:
        return _reject_bool_numeric(value, field_name="guest_count")

    @field_validator("event_date", mode="before")
    @classmethod
    def _clean_event_date(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("event_date must be a valid calendar date.")
        return value

    @field_validator("required_categories", mode="before")
    @classmethod
    def _clean_categories(cls, value: object) -> list[str]:
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError("required_categories must be a list of strings.")
        cleaned: list[str] = []
        seen: set[str] = set()
        for item in value:
            text = _validate_and_normalize_text(
                item,
                field_name="required_categories",
                min_length=1,
                max_length=64,
            )
            key = text.lower()
            if key not in seen:
                seen.add(key)
                cleaned.append(text)
        return cleaned

    @model_validator(mode="after")
    def _validate_budget_order(self) -> "AiCriteriaRefineRequest":
        if (
            self.budget_min_php is not None
            and self.budget_max_php is not None
            and self.budget_min_php > self.budget_max_php
        ):
            raise ValueError("budget_min_php cannot exceed budget_max_php.")
        return self


class AiMatchedServiceRead(BaseModel):
    """Grounded marketplace service match sourced strictly from authoritative SQL tables."""

    model_config = ConfigDict(extra="forbid")

    service_id: uuid.UUID
    vendor_id: uuid.UUID
    vendor_name: str
    category_id: uuid.UUID
    category_name: str
    category_slug: str
    name: str
    specialty: str
    starting_price: Decimal
    pricing_method: PricingMethod
    service_coverage: str
    is_available_on_date: bool | None = None
    match_score: float = Field(ge=0.0, le=1.0)
    match_reasons: list[str] = Field(default_factory=list)


class AiDiscoverResponse(BaseModel):
    """Discovery response pairing transparent extraction metadata with grounded matches."""

    model_config = ConfigDict(extra="forbid")

    query: str
    extraction_mode: ExtractionModeLiteral
    provider_name: str
    brief: AiExtractedBrief
    matches: list[AiMatchedServiceRead] = Field(default_factory=list)
    fallback_reason: str | None = None
    advisory_note: str = (
        "AI suggestions assist service discovery only; availability and pricing "
        "must be verified before inquiry or booking."
    )
