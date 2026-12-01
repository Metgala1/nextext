import uuid
from typing import Literal

from pydantic import BaseModel, Field


VerificationPurpose = Literal["registration", "login"]


class PhoneVerificationRequest(BaseModel):
    phone_number: str = Field(
        min_length=7,
        max_length=20,
    )
    purpose: VerificationPurpose


class PhoneVerificationConfirm(BaseModel):
    verification_id: uuid.UUID
    code: str = Field(
        pattern=r"^\d{6}$",
    )


class PhoneVerificationResponse(BaseModel):
    verification_id: uuid.UUID
    message: str
    expires_in_seconds: int = Field(gt=0)
    development_code: str | None = None


class PhoneVerificationConfirmResponse(BaseModel):
    verified: bool
    message: str
    attempts_remaining: int = Field(ge=0)