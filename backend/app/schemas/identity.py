import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.models.base import AccountStatus, AdminRoleType, AdminStatus, VerificationStatus

ValidEmail = Annotated[
    str,
    Field(min_length=5, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"),
]


class UserCreate(BaseModel):
    firebase_uid: str | None = Field(default=None, max_length=128)
    email: ValidEmail
    username: str = Field(min_length=3, max_length=50)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    firebase_uid: str | None
    email: ValidEmail
    username: str
    first_name: str
    last_name: str
    account_status: AccountStatus
    email_verified: bool
    phone_verified: bool
    created_at: datetime
    updated_at: datetime


class CustomerProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    display_name: str
    preferred_language: str
    verification_status: VerificationStatus
    marketing_opt_in: bool


class AdministratorRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    admin_role: AdminRoleType
    status: AdminStatus
    created_at: datetime
