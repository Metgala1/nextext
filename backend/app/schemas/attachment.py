from pydantic import BaseModel, Field

from app.schemas.message_attachment import AttachmentResponse


class AttachmentUploadRequest(BaseModel):
    file_name: str = Field(min_length=1, max_length=255)
    mime_type: str = Field(min_length=1, max_length=127)
    size_bytes: int = Field(gt=0)



class AttachmentUploadResponse(BaseModel):
    attachment: AttachmentResponse
    upload_endpoint: str
    token: str
