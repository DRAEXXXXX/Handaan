import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.models.base import VendorApplicationStatus


class VendorProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    business_name: str
    business_entity_type: str
    operating_address: str
    service_coverage: str
    is_active: bool
    average_rating: Decimal
    total_reviews: int


class VendorApplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    application_status: VendorApplicationStatus
    service_categories: list[str]
    service_specialties: list[str]
    submitted_at: datetime | None
    reviewed_at: datetime | None
