import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.models.base import BookingStatus, BookingType, PaymentStatus, QuotationStatus


class QuotationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    inquiry_id: uuid.UUID
    vendor_id: uuid.UUID
    quotation_reference: str
    total_amount: Decimal
    currency: str
    valid_until: date
    status: QuotationStatus


class BookingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    booking_reference: str
    booking_type: BookingType
    customer_id: uuid.UUID
    vendor_id: uuid.UUID
    service_id: uuid.UUID
    service_package_id: uuid.UUID | None
    event_id: uuid.UUID
    accepted_quotation_id: uuid.UUID | None
    service_date: date
    agreed_amount: Decimal
    currency: str
    payment_status: PaymentStatus
    booking_status: BookingStatus
