import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.base import VerificationStatus


class AccountVerificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    verification_status: VerificationStatus
    face_verification_result: str | None
    submitted_at: datetime | None
    reviewed_at: datetime | None
    rejection_reason: str | None
