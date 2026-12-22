
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.config import settings
from app.services.attachment_service import (
    AttachmentMetadataMismatchError,
    AttachmentNotFoundError,
    AttachmentService,
    AttachmentUploadError,
    AttachmentVerificationError,
    InvalidAttachmentError,
)
from app.services.storage_service import (
    StorageObjectNotFoundError,
    StorageServiceError,
)


def test_accepts_valid_image_mime_type():
    result = AttachmentService.get_media_type("image/jpeg")

    assert result == "image"


def test_accepts_valid_document_mime_type():
    result = AttachmentService.get_media_type("application/pdf")

    assert result == "document"


def test_rejects_unsupported_mime_type():
    with pytest.raises(InvalidAttachmentError):
        AttachmentService.get_media_type("application/zip")


def test_rejects_empty_file():
    with pytest.raises(InvalidAttachmentError):
        AttachmentService.validate_upload(
            file_name="photo.jpg",
            mime_type="image/jpeg",
            size_bytes=0,
        )


def test_rejects_file_larger_than_configured_limit():
    with pytest.raises(InvalidAttachmentError):
        AttachmentService.validate_upload(
            file_name="video.mp4",
            mime_type="video/mp4",
            size_bytes=settings.MAX_ATTACHMENT_SIZE_BYTES + 1,
        )


@pytest.mark.asyncio
async def test_create_upload_returns_attachment_and_upload_details(
    db_session,
    monkeypatch,
):
    user_id = uuid.uuid4()

    attachment = SimpleNamespace(
        bucket="nextext-media",
        storage_key=f"users/{user_id}/test-file",
    )

    upload_details = {
        "upload_url": (
            "https://testproject.supabase.co/"
            "storage/v1/object/upload/sign/"
            "nextext-media/users/test/file?token=test-token"
        ),
    }

    create_mock = AsyncMock(return_value=attachment)
    storage_mock = AsyncMock(return_value=upload_details)

    monkeypatch.setattr(
        AttachmentService,
        "_generate_storage_key",
        lambda *, user_id: f"users/{user_id}/test-file",
    )
    monkeypatch.setattr(
        "app.services.attachment_service.AttachmentRepository.create",
        create_mock,
    )
    monkeypatch.setattr(
        "app.services.attachment_service.StorageService.create_signed_upload_url",
        storage_mock,
    )

    monkeypatch.setattr(db_session, "commit", AsyncMock())

    result_attachment, result_details = (
        await AttachmentService.create_upload(
            db_session,
            user_id=user_id,
            file_name="photo.jpg",
            mime_type="image/jpeg",
            size_bytes=1024,
        )
    )

    assert result_attachment is attachment
    assert result_details == {
        **upload_details,
        "bucket": "nextext-media",
        "storage_key": f"users/{user_id}/test-file",
    }

    create_mock.assert_awaited_once()
    storage_mock.assert_awaited_once_with(
        bucket="nextext-media",
        storage_key=f"users/{user_id}/test-file",
    )
    db_session.commit.assert_awaited_once()


def test_generate_storage_key_returns_unique_paths():
    user_id = uuid.uuid4()

    first_key = AttachmentService._generate_storage_key(
        user_id=user_id,
    )
    second_key = AttachmentService._generate_storage_key(
        user_id=user_id,
    )

    assert first_key.startswith(f"users/{user_id}/")
    assert second_key.startswith(f"users/{user_id}/")
    assert first_key != second_key


@pytest.mark.asyncio
async def test_create_upload_marks_attachment_failed_when_supabase_fails(
    db_session,
    monkeypatch,
):
    user_id = uuid.uuid4()

    attachment = SimpleNamespace(
        bucket="nextext-media",
        storage_key="users/test/test-file",
    )

    create_mock = AsyncMock(return_value=attachment)
    storage_mock = AsyncMock(
        side_effect=StorageServiceError("Supabase unavailable.")
    )
    mark_failed_mock = AsyncMock()

    monkeypatch.setattr(
        "app.services.attachment_service.AttachmentRepository.create",
        create_mock,
    )
    monkeypatch.setattr(
        "app.services.attachment_service.StorageService.create_signed_upload_url",
        storage_mock,
    )
    monkeypatch.setattr(
        "app.services.attachment_service.AttachmentRepository.mark_failed",
        mark_failed_mock,
    )

    commit_mock = AsyncMock()
    monkeypatch.setattr(db_session, "commit", commit_mock)

    with pytest.raises(AttachmentUploadError):
        await AttachmentService.create_upload(
            db_session,
            user_id=user_id,
            file_name="photo.jpg",
            mime_type="image/jpeg",
            size_bytes=1024,
        )

    mark_failed_mock.assert_awaited_once_with(
        db_session,
        attachment=attachment,
    )
    assert commit_mock.await_count == 2


@pytest.mark.asyncio
async def test_create_upload_rejects_invalid_mime_before_database_creation(
    db_session,
    monkeypatch,
):
    create_mock = AsyncMock()

    monkeypatch.setattr(
        "app.services.attachment_service.AttachmentRepository.create",
        create_mock,
    )

    with pytest.raises(InvalidAttachmentError):
        await AttachmentService.create_upload(
            db_session,
            user_id=uuid.uuid4(),
            file_name="archive.zip",
            mime_type="application/zip",
            size_bytes=1024,
        )

    create_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_create_upload_rejects_oversized_file_before_database_creation(
    db_session,
    monkeypatch,
):
    create_mock = AsyncMock()

    monkeypatch.setattr(
        "app.services.attachment_service.AttachmentRepository.create",
        create_mock,
    )

    with pytest.raises(InvalidAttachmentError):
        await AttachmentService.create_upload(
            db_session,
            user_id=uuid.uuid4(),
            file_name="video.mp4",
            mime_type="video/mp4",
            size_bytes=settings.MAX_ATTACHMENT_SIZE_BYTES + 1,
        )

    create_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_confirm_upload_verifies_and_marks_attachment_ready(
    db_session,
    monkeypatch,
):
    user_id = uuid.uuid4()
    attachment_id = uuid.uuid4()

    attachment = SimpleNamespace(
        id=attachment_id,
        bucket="nextext-media",
        storage_key="users/test/photo.jpg",
        size_bytes=2048,
        mime_type="image/jpeg",
        status="pending",
    )

    get_owned_mock = AsyncMock(
        side_effect=[attachment, attachment]
    )
    metadata_mock = AsyncMock(
        return_value={
            "size_bytes": 2048,
            "mime_type": "image/jpeg",
        }
    )
    mark_ready_mock = AsyncMock(return_value=attachment)

    monkeypatch.setattr(
        "app.services.attachment_service.AttachmentRepository.get_owned_by_id_for_update",
        get_owned_mock,
    )
    monkeypatch.setattr(
        "app.services.attachment_service.StorageService.get_object_metadata",
        metadata_mock,
    )
    monkeypatch.setattr(
        "app.services.attachment_service.AttachmentRepository.mark_ready",
        mark_ready_mock,
    )

    rollback_mock = AsyncMock()
    monkeypatch.setattr(db_session, "rollback", rollback_mock)

    result = await AttachmentService.confirm_upload(
        db_session,
        user_id=user_id,
        attachment_id=attachment_id,
    )

    assert result is attachment
    rollback_mock.assert_awaited_once()
    assert get_owned_mock.await_count == 2

    metadata_mock.assert_awaited_once_with(
        bucket="nextext-media",
        storage_key="users/test/photo.jpg",
    )
    mark_ready_mock.assert_awaited_once_with(
        db_session,
        attachment=attachment,
    )


@pytest.mark.asyncio
async def test_confirm_upload_rejects_attachment_not_owned_by_user(
    db_session,
    monkeypatch,
):
    get_owned_mock = AsyncMock(return_value=None)
    metadata_mock = AsyncMock()

    monkeypatch.setattr(
        "app.services.attachment_service.AttachmentRepository.get_owned_by_id_for_update",
        get_owned_mock,
    )
    monkeypatch.setattr(
        "app.services.attachment_service.StorageService.get_object_metadata",
        metadata_mock,
    )

    with pytest.raises(AttachmentNotFoundError):
        await AttachmentService.confirm_upload(
            db_session,
            user_id=uuid.uuid4(),
            attachment_id=uuid.uuid4(),
        )

    get_owned_mock.assert_awaited_once()
    metadata_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_confirm_upload_rejects_missing_supabase_object(
    db_session,
    monkeypatch,
):
    user_id = uuid.uuid4()
    attachment_id = uuid.uuid4()

    attachment = SimpleNamespace(
        id=attachment_id,
        bucket="nextext-media",
        storage_key="users/test/photo.jpg",
        size_bytes=2048,
        mime_type="image/jpeg",
        status="pending",
    )

    monkeypatch.setattr(
        "app.services.attachment_service.AttachmentRepository.get_owned_by_id_for_update",
        AsyncMock(return_value=attachment),
    )
    monkeypatch.setattr(
        "app.services.attachment_service.StorageService.get_object_metadata",
        AsyncMock(
            side_effect=StorageObjectNotFoundError(
                "Uploaded file was not found."
            )
        ),
    )

    monkeypatch.setattr(
        db_session,
        "rollback",
        AsyncMock(),
    )

    with pytest.raises(AttachmentVerificationError):
        await AttachmentService.confirm_upload(
            db_session,
            user_id=user_id,
            attachment_id=attachment_id,
        )


@pytest.mark.asyncio
async def test_confirm_upload_rejects_metadata_mismatch(
    db_session,
    monkeypatch,
):
    user_id = uuid.uuid4()
    attachment_id = uuid.uuid4()

    attachment = SimpleNamespace(
        id=attachment_id,
        bucket="nextext-media",
        storage_key="users/test/photo.jpg",
        size_bytes=2048,
        mime_type="image/jpeg",
        status="pending",
    )

    monkeypatch.setattr(
        "app.services.attachment_service.AttachmentRepository.get_owned_by_id_for_update",
        AsyncMock(return_value=attachment),
    )
    monkeypatch.setattr(
        "app.services.attachment_service.StorageService.get_object_metadata",
        AsyncMock(
            return_value={
                "size_bytes": 1024,
                "mime_type": "image/jpeg",
            }
        ),
    )

    monkeypatch.setattr(
        db_session,
        "rollback",
        AsyncMock(),
    )

    mark_ready_mock = AsyncMock()

    monkeypatch.setattr(
        "app.services.attachment_service.AttachmentRepository.mark_ready",
        mark_ready_mock,
    )

    with pytest.raises(AttachmentMetadataMismatchError):
        await AttachmentService.confirm_upload(
            db_session,
            user_id=user_id,
            attachment_id=attachment_id,
        )

    mark_ready_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_confirm_upload_returns_already_ready_attachment(
    db_session,
    monkeypatch,
):
    user_id = uuid.uuid4()
    attachment_id = uuid.uuid4()

    attachment = SimpleNamespace(
        id=attachment_id,
        status="ready",
    )

    get_owned_mock = AsyncMock(return_value=attachment)
    metadata_mock = AsyncMock()
    mark_ready_mock = AsyncMock()

    monkeypatch.setattr(
        "app.services.attachment_service.AttachmentRepository.get_owned_by_id_for_update",
        get_owned_mock,
    )
    monkeypatch.setattr(
        "app.services.attachment_service.StorageService.get_object_metadata",
        metadata_mock,
    )
    monkeypatch.setattr(
        "app.services.attachment_service.AttachmentRepository.mark_ready",
        mark_ready_mock,
    )

    result = await AttachmentService.confirm_upload(
        db_session,
        user_id=user_id,
        attachment_id=attachment_id,
    )

    assert result is attachment
    get_owned_mock.assert_awaited_once()
    metadata_mock.assert_not_awaited()
    mark_ready_mock.assert_not_awaited()
