import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.message import MessageResponse


class BroadcastMessageResponse(BaseModel):
    id: uuid.UUID
    broadcast_list_id: uuid.UUID
    recipient_id: uuid.UUID
    message_id: uuid.UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
    


class BroadcastDeliveryResponse(BaseModel):
    recipient_id: uuid.UUID
    message: MessageResponse
    
class BroadcastMessageSendRequest(BaseModel):
    content: str = Field(min_length=1, max_length=10000)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Message content cannot be empty.")

        return value


class BroadcastSendResponse(BaseModel):
    send_id: uuid.UUID
    broadcast_list_id: uuid.UUID
    delivered_count: int
    deliveries: list[BroadcastDeliveryResponse]
    skipped_user_ids: list[uuid.UUID]

    model_config = ConfigDict(from_attributes=True)
    
class BroadcastMessageHistoryItem(BaseModel):
    id: uuid.UUID
    broadcast_list_id: uuid.UUID
    content: str | None
    created_at: datetime
    recipient_ids: list[uuid.UUID]


class BroadcastMessageHistoryResponse(BaseModel):
    messages: list[BroadcastMessageHistoryItem]