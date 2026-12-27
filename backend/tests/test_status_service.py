
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.services.status_service import (
    InvalidStatusAttachmentError,
    StatusService,
)


def create_test_attachment(
    *,
    media_type: str = "image",
    status: str = "ready",
):
    return SimpleNamespace(
        id=uuid.uuid4(),
        bucket="nextext-media",
        storage_key="users/test/status-media",
        media_type=media_type,
        mime_type="image/jpeg" if media_type == "image" else "video/mp4",
        size_bytes=2048,
        status=status,
    )


def create_test_status(user_id, attachment):
    now = datetime.now(UTC)

    return SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        content=None,
        media_type=attachment.media_type,
        attachment_id=attachment.id,
        storage_key=attachment.storage_key,
        mime_type=attachment.mime_type,
        size_bytes=attachment.size_bytes,
        audience_mode="contacts",
        created_at=now,
        expires_at=now + timedelta(hours=24),
        deleted_at=None,
    )


@pytest.mark.asyncio
async def test_create_image_status_with_ready_attachment(
    db_session,
    monkeypatch,
):
    user_id = uuid.uuid4()
    attachment = create_test_attachment(media_type="image")
    status_update = create_test_status(user_id, attachment)

    get_attachment = AsyncMock(return_value=attachment)
    get_mutual_contacts = AsyncMock(return_value=[])
    create_status = AsyncMock(return_value=status_update)
    create_audience = AsyncMock()

    monkeypatch.setattr(
        "app.services.status_service.AttachmentRepository.get_owned_by_id",
        get_attachment,
    )
    monkeypatch.setattr(
        "app.services.status_service.ContactRepository.get_mutual_contact_ids",
        get_mutual_contacts,
    )
    monkeypatch.setattr(
        "app.services.status_service.StatusRepository.create",
        create_status,
    )
    monkeypatch.setattr(
        "app.services.status_service.StatusRepository.create_audience",
        create_audience,
    )

    result = await StatusService.create_status(
        db_session,
        user_id=user_id,
        media_type="image",
        content=None,
        attachment_id=attachment.id,
        audience_mode="contacts",
        audience_user_ids=[],
    )

    assert result is status_update

    create_status.assert_awaited_once()
    create_audience.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_video_status_with_ready_attachment(
    db_session,
    monkeypatch,
):
    user_id = uuid.uuid4()
    attachment = create_test_attachment(media_type="video")
    status_update = create_test_status(user_id, attachment)

    monkeypatch.setattr(
        "app.services.status_service.AttachmentRepository.get_owned_by_id",
        AsyncMock(return_value=attachment),
    )
    monkeypatch.setattr(
        "app.services.status_service.ContactRepository.get_mutual_contact_ids",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        "app.services.status_service.StatusRepository.create",
        AsyncMock(return_value=status_update),
    )
    create_audience = AsyncMock()
    monkeypatch.setattr(
        "app.services.status_service.StatusRepository.create_audience",
        create_audience,
    )

    result = await StatusService.create_status(
        db_session,
        user_id=user_id,
        media_type="video",
        content=None,
        attachment_id=attachment.id,
        audience_mode="contacts",
        audience_user_ids=[],
    )

    assert result is status_update
    create_audience.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_media_status_rejects_unowned_attachment(
    db_session,
    monkeypatch,
):
    get_attachment = AsyncMock(return_value=None)

    monkeypatch.setattr(
        "app.services.status_service.AttachmentRepository.get_owned_by_id",
        get_attachment,
    )

    with pytest.raises(InvalidStatusAttachmentError):
        await StatusService.create_status(
            db_session,
            user_id=uuid.uuid4(),
            media_type="image",
            content=None,
            attachment_id=uuid.uuid4(),
            audience_mode="contacts",
            audience_user_ids=[],
        )

    get_attachment.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_media_status_rejects_pending_attachment(
    db_session,
    monkeypatch,
):
    user_id = uuid.uuid4()
    attachment = create_test_attachment(status="pending")

    monkeypatch.setattr(
        "app.services.status_service.AttachmentRepository.get_owned_by_id",
        AsyncMock(return_value=attachment),
    )

    with pytest.raises(InvalidStatusAttachmentError):
        await StatusService.create_status(
            db_session,
            user_id=user_id,
            media_type="image",
            content=None,
            attachment_id=attachment.id,
            audience_mode="contacts",
            audience_user_ids=[],
        )


@pytest.mark.asyncio
async def test_create_media_status_rejects_mismatched_media_type(
    db_session,
    monkeypatch,
):
    user_id = uuid.uuid4()
    attachment = create_test_attachment(media_type="video")

    monkeypatch.setattr(
        "app.services.status_service.AttachmentRepository.get_owned_by_id",
        AsyncMock(return_value=attachment),
    )

    with pytest.raises(InvalidStatusAttachmentError):
        await StatusService.create_status(
            db_session,
            user_id=user_id,
            media_type="image",
            content=None,
            attachment_id=attachment.id,
            audience_mode="contacts",
            audience_user_ids=[],
        )


@pytest.mark.asyncio
async def test_image_status_response_includes_signed_download_url(
    db_session,
    monkeypatch,
):
    user_id = uuid.uuid4()
    attachment = create_test_attachment(media_type="image")
    status_update = create_test_status(user_id, attachment)

    expected_url = "https://storage.example/image.jpg?token=test"
    create_url = AsyncMock(return_value=expected_url)

    monkeypatch.setattr(
        "app.services.status_service.StorageService.create_signed_download_url",
        create_url,
    )

    response = await StatusService.build_status_response(
        db_session,
        status_update=status_update,
        requester_id=user_id,
    )

    assert response.media_type == "image"
    assert response.download_url == expected_url

    create_url.assert_awaited_once_with(
        bucket="nextext-media",
        storage_key=attachment.storage_key,
    )

@pytest.mark.asyncio
async def test_video_status_response_includes_signed_download_url(
    db_session,
    monkeypatch,
):
    user_id = uuid.uuid4()
    attachment = create_test_attachment(media_type="video")
    status_update = create_test_status(user_id, attachment)

    expected_url = "https://storage.example/video.mp4?token=test"

    create_url = AsyncMock(return_value=expected_url)
    monkeypatch.setattr(
        "app.services.status_service.StorageService.create_signed_download_url",
        create_url,
    )

    response = await StatusService.build_status_response(
        db_session,
        status_update=status_update,
        requester_id=user_id,
    )

    assert response.media_type == "video"
    assert response.download_url == expected_url

    create_url.assert_awaited_once_with(
        bucket="nextext-media",
        storage_key=attachment.storage_key,
    )


@pytest.mark.asyncio
async def test_text_status_response_does_not_generate_download_url(
    db_session,
    monkeypatch,
):
    now = datetime.now(UTC)
    user_id = uuid.uuid4()

    status_update = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        content="Hello from NexText!",
        media_type="text",
        mime_type=None,
        size_bytes=None,
        audience_mode="contacts",
        created_at=now,
        expires_at=now + timedelta(hours=24),
        deleted_at=None,
    )

    create_url = AsyncMock()
    monkeypatch.setattr(
        "app.services.status_service.StorageService.create_signed_download_url",
        create_url,
    )

    response = await StatusService.build_status_response(
        db_session,
        status_update=status_update,
        requester_id=user_id,
    )

    assert response.content == "Hello from NexText!"
    assert response.download_url is None

    create_url.assert_not_awaited()


@pytest.mark.asyncio
async def test_status_response_uses_configured_storage_bucket(
    db_session,
    monkeypatch,
):
    from app.core.config import settings

    user_id = uuid.uuid4()
    attachment = create_test_attachment(media_type="image")
    status_update = create_test_status(user_id, attachment)

    create_url = AsyncMock(
        return_value="https://storage.example/image.jpg?token=test"
    )

    monkeypatch.setattr(
        "app.services.status_service.StorageService.create_signed_download_url",
        create_url,
    )

    await StatusService.build_status_response(
        db_session,
        status_update=status_update,
        requester_id=user_id,
    )

    create_url.assert_awaited_once_with(
        bucket=settings.SUPABASE_STORAGE_BUCKET,
        storage_key=attachment.storage_key,
    )