
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.services.attachment_cleanup_service import (
    AttachmentCleanupService,
)
from app.services.storage_service import StorageServiceError


def make_attachment():
    return SimpleNamespace(
        id=uuid.uuid4(),
        bucket="nextext-media",
        storage_key="users/test/attachment.jpg",
    )


@pytest.mark.asyncio
async def test_cleanup_deletes_storage_object_and_database_record(
    db_session,
    monkeypatch,
):
    attachment = make_attachment()

    candidates_mock = AsyncMock(return_value=[attachment])
    storage_mock = AsyncMock()
    delete_mock = AsyncMock()

    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.AttachmentRepository.get_cleanup_candidates",
        candidates_mock,
    )
    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.StorageService.delete_object",
        storage_mock,
    )
    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.AttachmentRepository.delete",
        delete_mock,
    )

    result = await AttachmentCleanupService.cleanup_abandoned_attachments(
        db_session,
    )

    assert result == 1
    storage_mock.assert_awaited_once_with(
        bucket=attachment.bucket,
        storage_key=attachment.storage_key,
    )
    delete_mock.assert_awaited_once_with(db_session, attachment)


@pytest.mark.asyncio
async def test_cleanup_keeps_database_record_when_storage_deletion_fails(
    db_session,
    monkeypatch,
):
    attachment = make_attachment()

    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.AttachmentRepository.get_cleanup_candidates",
        AsyncMock(return_value=[attachment]),
    )
    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.StorageService.delete_object",
        AsyncMock(
            side_effect=StorageServiceError("Storage unavailable.")
        ),
    )

    delete_mock = AsyncMock()
    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.AttachmentRepository.delete",
        delete_mock,
    )

    result = await AttachmentCleanupService.cleanup_abandoned_attachments(
        db_session,
    )

    assert result == 0
    delete_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_cleanup_continues_after_storage_failure(
    db_session,
    monkeypatch,
):
    first = make_attachment()
    second = make_attachment()

    storage_mock = AsyncMock(
        side_effect=[
            StorageServiceError("Storage unavailable."),
            None,
        ]
    )
    delete_mock = AsyncMock()

    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.AttachmentRepository.get_cleanup_candidates",
        AsyncMock(return_value=[first, second]),
    )
    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.StorageService.delete_object",
        storage_mock,
    )
    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.AttachmentRepository.delete",
        delete_mock,
    )

    result = await AttachmentCleanupService.cleanup_abandoned_attachments(
        db_session,
    )

    assert result == 1
    assert storage_mock.await_count == 2
    delete_mock.assert_awaited_once_with(db_session, second)


@pytest.mark.asyncio
async def test_cleanup_returns_zero_when_no_candidates_exist(
    db_session,
    monkeypatch,
):
    candidates_mock = AsyncMock(return_value=[])
    storage_mock = AsyncMock()

    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.AttachmentRepository.get_cleanup_candidates",
        candidates_mock,
    )
    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.StorageService.delete_object",
        storage_mock,
    )

    result = await AttachmentCleanupService.cleanup_abandoned_attachments(
        db_session,
    )

    assert result == 0
    storage_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_cleanup_uses_retention_cutoff_and_batch_size(
    db_session,
    monkeypatch,
):
    candidates_mock = AsyncMock(return_value=[])

    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.AttachmentRepository.get_cleanup_candidates",
        candidates_mock,
    )

    before = datetime.now(UTC)

    await AttachmentCleanupService.cleanup_abandoned_attachments(
        db_session,
        batch_size=20,
    )

    after = datetime.now(UTC)

    candidates_mock.assert_awaited_once()

    kwargs = candidates_mock.await_args.kwargs

    assert kwargs["batch_size"] == 20
    assert before.timestamp() - 86400 <= kwargs["older_than"].timestamp()
    assert kwargs["older_than"] <= after



@pytest.mark.asyncio
async def test_cleanup_propagates_database_deletion_failure(
    db_session,
    monkeypatch,
):
    attachment = make_attachment()

    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.AttachmentRepository.get_cleanup_candidates",
        AsyncMock(return_value=[attachment]),
    )
    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.StorageService.delete_object",
        AsyncMock(),
    )
    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.AttachmentRepository.delete",
        AsyncMock(side_effect=RuntimeError("Database unavailable.")),
    )

    with pytest.raises(RuntimeError, match="Database unavailable"):
        await AttachmentCleanupService.cleanup_abandoned_attachments(
            db_session,
        )


@pytest.mark.asyncio
async def test_cleanup_processes_failed_attachments(
    db_session,
    monkeypatch,
):
    attachment = make_attachment()
    attachment.status = "failed"

    storage_mock = AsyncMock()
    delete_mock = AsyncMock()

    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.AttachmentRepository.get_cleanup_candidates",
        AsyncMock(return_value=[attachment]),
    )
    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.StorageService.delete_object",
        storage_mock,
    )
    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.AttachmentRepository.delete",
        delete_mock,
    )

    result = await AttachmentCleanupService.cleanup_abandoned_attachments(
        db_session,
    )

    assert result == 1
    storage_mock.assert_awaited_once()
    delete_mock.assert_awaited_once_with(db_session, attachment)


@pytest.mark.asyncio
async def test_cleanup_does_not_commit_transaction(
    db_session,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.AttachmentRepository.get_cleanup_candidates",
        AsyncMock(return_value=[]),
    )

    commit_mock = AsyncMock()
    monkeypatch.setattr(db_session, "commit", commit_mock)

    await AttachmentCleanupService.cleanup_abandoned_attachments(
        db_session,
    )

    commit_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_cleanup_does_not_rollback_transaction(
    db_session,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.AttachmentRepository.get_cleanup_candidates",
        AsyncMock(return_value=[]),
    )

    rollback_mock = AsyncMock()
    monkeypatch.setattr(db_session, "rollback", rollback_mock)

    await AttachmentCleanupService.cleanup_abandoned_attachments(
        db_session,
    )

    rollback_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_cleanup_uses_default_batch_size(
    db_session,
    monkeypatch,
):
    candidates_mock = AsyncMock(return_value=[])

    monkeypatch.setattr(
        "app.services.attachment_cleanup_service.AttachmentRepository.get_cleanup_candidates",
        candidates_mock,
    )

    await AttachmentCleanupService.cleanup_abandoned_attachments(
        db_session,
    )

    candidates_mock.assert_awaited_once()

    assert (
        candidates_mock.await_args.kwargs["batch_size"]
        == AttachmentCleanupService.DEFAULT_BATCH_SIZE
        == 50
    )
