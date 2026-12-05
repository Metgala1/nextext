import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class MessageCreate(BaseModel):
    conversation_id: uuid.UUID
    content: str | None = Field(default=None, max_length=10000)
    reply_to_message_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def validate_content(self):
        if self.content is not None and not self.content.strip():
            raise ValueError("Message content cannot be empty.")

        return self


class MessageUpdate(BaseModel):
    content: str = Field(min_length=1, max_length=10000)

    @model_validator(mode="after")
    def validate_content(self):
        if not self.content.strip():
            raise ValueError("Message content cannot be empty.")

        return self


class MessageResponse(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    sender_id: uuid.UUID | None
    content: str | None
    reply_to_message_id: uuid.UUID | None
    reply_to_message: MessageReplyPreview | None = None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None

    model_config = ConfigDict(from_attributes=True)
    

class MessageSendRequest(BaseModel):
    content: str = Field(min_length=1, max_length=10000)
    reply_to_message_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def validate_content(self):
        if not self.content.strip():
            raise ValueError("Message content cannot be empty.")
        return self

class MessageHistoryResponse(BaseModel):
    messages: list[MessageResponse]
    next_cursor: str | None = None
    has_more: bool

class MessageReplyPreview(BaseModel):
    id: uuid.UUID
    sender_id: uuid.UUID | None
    content: str | None
    deleted_at: datetime | None

    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="after")
    def hide_deleted_message_content(self):
        if self.deleted_at is not None:
            self.content = None

        return self