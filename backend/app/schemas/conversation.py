import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class LastMessageResponse(BaseModel):
    id: uuid.UUID
    sender_id: uuid.UUID | None
    content: str | None
    created_at: datetime

class ConversationCreate(BaseModel):
    type: Literal["direct", "group"]
    participant_ids: list[uuid.UUID] = Field(min_length=1)
    title: str | None = Field(default=None, max_length=100)


class ConversationResponse(BaseModel):
    id: uuid.UUID
    type: str
    title: str | None
    description: str | None = None
    created_by_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
    

class DirectConversationCreate(BaseModel):
    contact_user_id: uuid.UUID

class ConversationMuteUpdate(BaseModel):
    is_muted: bool


class ConversationParticipantResponse(BaseModel):
    id: uuid.UUID
    username: str
    display_name: str | None
    role: Literal["admin", "member"] = "member"

    model_config = ConfigDict(from_attributes=True)


class DirectConversationResponse(BaseModel):
    id: uuid.UUID
    type: Literal["direct"]
    created_at: datetime
    participants: list[ConversationParticipantResponse]
    is_new: bool

class UserConversationResponse(BaseModel):
    id: uuid.UUID
    type: Literal["direct", "group"]
    title: str | None
    description: str | None = None
    created_by_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    participants: list[ConversationParticipantResponse]
    last_message: LastMessageResponse | None = None
    unread_count: int = 0
    is_muted: bool = False

    model_config = ConfigDict(from_attributes=True)
    
class GroupConversationCreate(BaseModel):
    title: str = Field(min_length=1, max_length=40)
    description: str | None = Field(default=None, max_length=120)
    participant_ids: list[uuid.UUID] = Field(min_length=1)

class GroupConversationUpdate(BaseModel):
    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=40,
    )
    description: str | None = Field(
        default=None,
        max_length=120,
    )

class GroupMembersAddRequest(BaseModel):
    user_ids: list[uuid.UUID] = Field(min_length=1)


class GroupMembersAddResponse(BaseModel):
    added_user_ids: list[uuid.UUID]
    restored_user_ids: list[uuid.UUID]
    skipped_user_ids: list[uuid.UUID]