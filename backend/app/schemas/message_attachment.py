
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AttachmentResponse(BaseModel):
    id: uuid.UUID
    file_name: str
    mime_type: str
    media_type: Literal["image", "video", "audio", "document"]
    size_bytes: int = Field(gt=0)

    width: int | None = None
    height: int | None = None
    duration_seconds: int | None = None

    status: Literal["pending", "ready", "failed"]
    created_at: datetime
    uploaded_at: datetime | None = None
    download_url: str | None = None

    model_config = ConfigDict(from_attributes=True)


class MessageAttachmentResponse(BaseModel):
    id: uuid.UUID
    message_id: uuid.UUID
    attachment_id: uuid.UUID
    position: int
    attachment: AttachmentResponse
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
    

class AttachmentUploadRequest(BaseModel):
    file_name: str = Field(min_length=1, max_length=255)
    mime_type: str = Field(min_length=1, max_length=255)
    size_bytes: int = Field(gt=0)


class AttachmentUploadResponse(BaseModel):
    attachment: AttachmentResponse
    upload_url: str
    bucket: str
    storage_key: str

