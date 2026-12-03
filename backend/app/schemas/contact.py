
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ContactCreate(BaseModel):
    phone_number: str = Field(min_length=1, max_length=20)

    @field_validator("phone_number")
    @classmethod
    def validate_phone_number(cls, value: str) -> str:
        from app.core.phone_numbers import normalize_phone_number

        return normalize_phone_number(value)


class ContactResponse(BaseModel):
    id: uuid.UUID
    contact_user_id: uuid.UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class ContactListItem(BaseModel):
    id: uuid.UUID
    contact_user_id: uuid.UUID
    username: str
    phone_number: str
    display_name: str | None
    created_at: datetime