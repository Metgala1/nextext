import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.message import MessageResponse
from app.schemas.message_attachment import MessageAttachmentResponse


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
    content: str | None = Field(
        default=None,
        max_length=10000,
    )
    attachment_ids: list[uuid.UUID] = Field(default_factory=list)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            return None

        return value

    @field_validator("attachment_ids")
    @classmethod
    def validate_attachment_ids(
        cls,
        value: list[uuid.UUID],
    ) -> list[uuid.UUID]:
        if len(value) != len(set(value)):
            raise ValueError("Duplicate attachments are not allowed.")

        return value

    @model_validator(mode="after")
    def validate_message(self):
        if not self.content and not self.attachment_ids:
            raise ValueError(
                "A broadcast must contain text or at least one attachment."
            )

        return self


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
    attachments: list[MessageAttachmentResponse] = Field(
        default_factory=list
    )
    created_at: datetime
    recipient_ids: list[uuid.UUID]


class BroadcastMessageHistoryResponse(BaseModel):
    messages: list[BroadcastMessageHistoryItem]