
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CallCreate(BaseModel):
    conversation_id: uuid.UUID
    call_type: Literal["audio", "video"]


class CallResponse(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    initiator_id: uuid.UUID | None
    call_type: Literal["audio", "video"]
    status: Literal[
        "ringing",
        "ongoing",
        "ended",
        "missed",
        "rejected",
        "cancelled",
    ]
    started_at: datetime | None
    ended_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class GroupCallCreateResponse(BaseModel):
    call: CallResponse
    unavailable_user_ids: list[uuid.UUID]
    

class LiveKitTokenResponse(BaseModel):
    url: str
    token: str
    room_name: str



class IceServer(BaseModel):
    urls: str | list[str]
    username: str | None = None
    credential: str | None = None

    @model_validator(mode="after")
    def validate_ice_server(self):
        urls = self.urls if isinstance(self.urls, list) else [self.urls]

        if not urls or any(
            not isinstance(url, str) or not url.strip()
            for url in urls
        ):
            raise ValueError("ICE server URLs must not be empty.")

        requires_credentials = any(
            url.strip().lower().startswith(("turn:", "turns:"))
            for url in urls
        )

        if requires_credentials and (
            not self.username or not self.username.strip()
            or not self.credential or not self.credential.strip()
        ):
            raise ValueError(
                "TURN servers require a username and credential."
            )

        return self


class CallHistoryUser(BaseModel):
    id: uuid.UUID
    username: str
    display_name: str | None


class CallHistoryParticipant(CallHistoryUser):
    participant_status: Literal[
        "invited",
        "ringing",
        "joined",
        "left",
        "declined",
        "missed",
    ]


class CallHistoryResponse(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    conversation_type: Literal["direct", "group"] = "direct"
    conversation_title: str | None = None

    call_type: Literal["audio", "video"]
    status: Literal[
        "ringing",
        "ongoing",
        "ended",
        "missed",
        "rejected",
        "cancelled",
    ]

    direction: Literal["incoming", "outgoing"] | None

    participant_status: Literal[
        "invited",
        "ringing",
        "joined",
        "left",
        "declined",
        "missed",
    ]

    started_at: datetime | None
    ended_at: datetime | None
    created_at: datetime

    # Used by direct-call history.
    other_participant: CallHistoryUser | None = None

    # Used by group-call history.
    other_participants: list[CallHistoryParticipant] = Field(
        default_factory=list
    )


class CallHistoryPage(BaseModel):
    items: list[CallHistoryResponse]
    total: int
    limit: int
    offset: int
