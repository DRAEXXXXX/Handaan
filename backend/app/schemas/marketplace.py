import uuid
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.models.base import PricingMethod, ServiceStatus
from app.schemas.ai_discovery import (
    AiCriteriaRefineRequest,
    AiDiscoverRequest,
    AiDiscoverResponse,
    AiExtractedBrief,
    AiMatchedServiceRead,
)

__all__ = [
    "AiCriteriaRefineRequest",
    "AiDiscoverRequest",
    "AiDiscoverResponse",
    "AiExtractedBrief",
    "AiMatchedServiceRead",
    "ServiceCategoryRead",
    "ServicePackageRead",
    "ServiceRead",
]


class ServiceCategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    is_active: bool


class ServicePackageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    service_id: uuid.UUID
    package_name: str
    price: Decimal
    is_active: bool


class ServiceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vendor_id: uuid.UUID
    category_id: uuid.UUID
    name: str
    specialty: str
    starting_price: Decimal
    pricing_method: PricingMethod
    status: ServiceStatus
    service_coverage: str
