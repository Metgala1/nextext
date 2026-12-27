
import uuid
from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

from app.schemas.status_reaction import StatusReactionResponse


class StatusUpdateCreate(BaseModel):
    media_type: Literal["text", "image", "video"]

    content: str | None = Field(
        default=None,
        max_length=700,
    )

    attachment_id: uuid.UUID | None = None

    audience_mode: Literal[
        "contacts",
        "contacts_except",
        "only_share_with",
    ] = "contacts"

    audience_user_ids: list[uuid.UUID] = Field(
        default_factory=list,
    )

    @model_validator(mode="after")
    def validate_status(self):
        if self.media_type == "text":
            self.content = (self.content or "").strip()

            if not self.content:
                raise ValueError(
                    "Text statuses must contain non-empty text."
                )

            if self.attachment_id is not None:
                raise ValueError(
                    "Text statuses cannot have an attachment."
                )

        else:
            if self.attachment_id is None:
                raise ValueError(
                    "Image and video statuses require an attachment."
                )

            if self.content is not None:
                self.content = self.content.strip() or None

        if (
            self.audience_mode == "only_share_with"
            and not self.audience_user_ids
        ):
            raise ValueError(
                "Select at least one contact to share with."
            )

        return self


class StatusUpdateResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    content: str | None
    media_type: Literal["text", "image", "video"]
    mime_type: str | None
    size_bytes: int | None
    download_url: str | None = None

    audience_mode: Literal[
        "contacts",
        "contacts_except",
        "only_share_with",
    ]

    created_at: datetime
    expires_at: datetime
    deleted_at: datetime | None
    
    my_reaction: StatusReactionResponse | None = None
    reactions: list[StatusReactionResponse] = Field(
        default_factory=list,
    )

    model_config = ConfigDict(from_attributes=True)
