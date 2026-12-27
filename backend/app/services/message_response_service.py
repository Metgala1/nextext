
import uuid
from contextlib import suppress

from app.core.config import settings
from app.models.message import Message
from app.schemas.message import MessageResponse, MessageStatusReplyPreview
from app.services.storage_service import (
    StorageService,
    StorageServiceError,
)


class MessageResponseService:
    @staticmethod
    async def add_download_urls(
        response: MessageResponse,
        message: Message,
        *,
        url_cache: dict[uuid.UUID, str] | None = None,
    ) -> MessageResponse:
        """Add temporary download URLs for ready message attachments."""

        if url_cache is None:
            url_cache = {}

        links_by_attachment_id = {
            link.attachment_id: link.attachment
            for link in message.attachments
        }

        for attachment_response in response.attachments:
            attachment_id = attachment_response.attachment_id
            attachment = links_by_attachment_id.get(attachment_id)

            if attachment is None or attachment.status != "ready":
                continue

            if attachment_id in url_cache:
                attachment_response.attachment.download_url = (
                    url_cache[attachment_id]
                )
                continue

            try:
                download_url = (
                    await StorageService.create_signed_download_url(
                        bucket=attachment.bucket,
                        storage_key=attachment.storage_key,
                    )
                )
            except StorageServiceError:
                # Keep the message available even if temporary URL
                # generation fails. The attachment remains in the response.
                continue

            url_cache[attachment_id] = download_url
            attachment_response.attachment.download_url = download_url

        return response
    
    @staticmethod
    async def add_status_reply_preview(
        response: MessageResponse,
        status_reply_data: tuple,
    ) -> MessageResponse:
        _, status_update, author = status_reply_data

        download_url = None

        if status_update.media_type in {"image", "video"}:
            with suppress(StorageServiceError):
                download_url = (
                    await StorageService.create_signed_download_url(
                        bucket=settings.SUPABASE_STORAGE_BUCKET,
                        storage_key=status_update.storage_key,
                    )
                )

        response.status_reply = MessageStatusReplyPreview(
            status_id=status_update.id,
            author_id=author.id,
            author_name=author.display_name or author.username,
            media_type=status_update.media_type,
            content=status_update.content,
            download_url=download_url,
        )

        return response
