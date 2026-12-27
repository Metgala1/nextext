import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StatusReactionCreate(BaseModel):
    emoji: str = Field(min_length=1, max_length=32)

    @field_validator("emoji")
    @classmethod
    def validate_emoji(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Reaction emoji cannot be empty.")

        return value


class StatusReactionResponse(BaseModel):
    id: uuid.UUID
    status_id: uuid.UUID
    user_id: uuid.UUID
    emoji: str
    username: str | None = None
    display_name: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
