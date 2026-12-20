
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.schemas.message import MessageResponse
from app.schemas.message_attachment import (
    AttachmentResponse,
    MessageAttachmentResponse,
)
from app.services.message_response_service import MessageResponseService
from app.services.storage_service import StorageService, StorageServiceError


def create_test_response(
    attachment_id: uuid.UUID,
    *,
    status: str = "ready",
) -> MessageResponse:
    now = datetime.now(UTC)

    attachment_response = AttachmentResponse(
        id=attachment_id,
        file_name="photo.jpg",
        mime_type="image/jpeg",
        media_type="image",
        size_bytes=1024,
        status=status,
        created_at=now,
    )

    message_attachment = MessageAttachmentResponse(
        id=uuid.uuid4(),
        message_id=uuid.uuid4(),
        attachment_id=attachment_id,
        position=0,
        attachment=attachment_response,
        created_at=now,
    )

    return MessageResponse(
        id=uuid.uuid4(),
        conversation_id=uuid.uuid4(),
        sender_id=uuid.uuid4(),
        content=None,
        is_forwarded=False,
        reply_to_message_id=None,
        created_at=now,
        updated_at=now,
        edited_at=None,
        deleted_at=None,
        attachments=[message_attachment],
    )


def create_test_message(
    attachment_id: uuid.UUID,
    *,
    status: str = "ready",
) -> SimpleNamespace:
    attachment = SimpleNamespace(
        id=attachment_id,
        bucket="nextext-media",
        storage_key="users/test/photo.jpg",
        status=status,
    )

    link = SimpleNamespace(
        attachment_id=attachment_id,
        attachment=attachment,
    )

    return SimpleNamespace(attachments=[link])


@pytest.mark.asyncio
async def test_add_download_urls_generates_url_for_ready_attachment(
    monkeypatch,
):
    attachment_id = uuid.uuid4()
    response = create_test_response(attachment_id)
    message = create_test_message(attachment_id)

    create_url = AsyncMock(
        return_value="https://storage.example/photo.jpg?token=test"
    )
    monkeypatch.setattr(
        StorageService,
        "create_signed_download_url",
        create_url,
    )

    result = await MessageResponseService.add_download_urls(
        response,
        message,
    )

    assert result is response
    assert (
        result.attachments[0].attachment.download_url
        == "https://storage.example/photo.jpg?token=test"
    )

    create_url.assert_awaited_once_with(
        bucket="nextext-media",
        storage_key="users/test/photo.jpg",
    )


@pytest.mark.asyncio
async def test_add_download_urls_reuses_cached_url(monkeypatch):
    attachment_id = uuid.uuid4()
    response = create_test_response(attachment_id)
    message = create_test_message(attachment_id)

    cached_url = "https://storage.example/photo.jpg?token=cached"
    url_cache = {attachment_id: cached_url}

    create_url = AsyncMock()
    monkeypatch.setattr(
        StorageService,
        "create_signed_download_url",
        create_url,
    )

    result = await MessageResponseService.add_download_urls(
        response,
        message,
        url_cache=url_cache,
    )

    assert result.attachments[0].attachment.download_url == cached_url
    create_url.assert_not_awaited()


@pytest.mark.asyncio
async def test_add_download_urls_skips_pending_attachment(monkeypatch):
    attachment_id = uuid.uuid4()
    response = create_test_response(
        attachment_id,
        status="pending",
    )
    message = create_test_message(
        attachment_id,
        status="pending",
    )

    create_url = AsyncMock()
    monkeypatch.setattr(
        StorageService,
        "create_signed_download_url",
        create_url,
    )

    result = await MessageResponseService.add_download_urls(
        response,
        message,
    )

    assert result.attachments[0].attachment.download_url is None
    create_url.assert_not_awaited()


@pytest.mark.asyncio
async def test_add_download_urls_skips_missing_attachment_relationship(
    monkeypatch,
):
    attachment_id = uuid.uuid4()
    response = create_test_response(attachment_id)

    message = SimpleNamespace(attachments=[])

    create_url = AsyncMock()
    monkeypatch.setattr(
        StorageService,
        "create_signed_download_url",
        create_url,
    )

    result = await MessageResponseService.add_download_urls(
        response,
        message,
    )

    assert result.attachments[0].attachment.download_url is None
    create_url.assert_not_awaited()


@pytest.mark.asyncio
async def test_add_download_urls_keeps_response_when_storage_fails(
    monkeypatch,
):
    attachment_id = uuid.uuid4()
    response = create_test_response(attachment_id)
    message = create_test_message(attachment_id)

    create_url = AsyncMock(
        side_effect=StorageServiceError("Storage request failed")
    )
    monkeypatch.setattr(
        StorageService,
        "create_signed_download_url",
        create_url,
    )

    result = await MessageResponseService.add_download_urls(
        response,
        message,
    )

    assert result is response
    assert result.attachments[0].attachment.download_url is None
    create_url.assert_awaited_once()
