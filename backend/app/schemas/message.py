
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.message_attachment import MessageAttachmentResponse


class MessageReactionSummary(BaseModel):
    user_id: uuid.UUID
    emoji: str

    model_config = ConfigDict(from_attributes=True)


class MessageCreate(BaseModel):
    conversation_id: uuid.UUID
    content: str | None = Field(default=None, max_length=10000)
    reply_to_message_id: uuid.UUID | None = None
    attachment_ids: list[uuid.UUID] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_content(self):
        if (
            self.content is not None
            and not self.content.strip()
            and not self.attachment_ids
        ):
            raise ValueError(
                "A message must contain text or at least one attachment."
            )

        if not self.content and not self.attachment_ids:
            raise ValueError(
                "A message must contain text or at least one attachment."
            )

        if len(self.attachment_ids) != len(set(self.attachment_ids)):
            raise ValueError("Duplicate attachments are not allowed.")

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
    is_forwarded: bool
    reply_to_message_id: uuid.UUID | None
    reply_to_message: MessageReplyPreview | None = None
    created_at: datetime
    updated_at: datetime
    edited_at: datetime | None
    deleted_at: datetime | None
    delivered_at: datetime | None = None
    read_at: datetime | None = None
    reactions: list[MessageReactionSummary] = Field(default_factory=list)
    attachments: list[MessageAttachmentResponse] = Field(default_factory=list)
    status_reply: MessageStatusReplyPreview | None = None

    model_config = ConfigDict(from_attributes=True)
    
class MessageStatusReplyPreview(BaseModel):
    status_id: uuid.UUID
    author_id: uuid.UUID
    author_name: str
    media_type: Literal["text", "image", "video"]
    content: str | None
    download_url: str | None = None



class MessageSendRequest(BaseModel):
    content: str | None = Field(default=None, max_length=10000)
    reply_to_message_id: uuid.UUID | None = None
    attachment_ids: list[uuid.UUID] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_content(self):
        if (
            self.content is not None
            and not self.content.strip()
            and not self.attachment_ids
        ):
            raise ValueError(
                "A message must contain text or at least one attachment."
            )

        if not self.content and not self.attachment_ids:
            raise ValueError(
                "A message must contain text or at least one attachment."
            )

        if len(self.attachment_ids) != len(set(self.attachment_ids)):
            raise ValueError("Duplicate attachments are not allowed.")

        return self



class MessageForwardRequest(BaseModel):
    destination_user_id: uuid.UUID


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


class StarredMessageResponse(BaseModel):
    starred_at: datetime
    message: MessageResponse


class PinMessageRequest(BaseModel):
    scope: Literal["personal", "group"]


class PinnedMessageResponse(BaseModel):
    pinned_at: datetime
    scope: Literal["personal", "group"]
    message: MessageResponse
