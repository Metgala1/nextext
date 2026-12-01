import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.user import UserResponse


class RegisterRequest(BaseModel):
    verification_id: uuid.UUID
    username: str = Field(min_length=3, max_length=30)
    display_name: str | None = Field(
        default=None,
        max_length=80,
    )


class LoginRequest(BaseModel):
    verification_id: uuid.UUID


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserResponse