import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.models.message_attachment import MessageAttachment
from app.repositories.attachment_repository import AttachmentRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_repository import MessageRepository
from app.repositories.user_repository import UserRepository


async def create_test_user(db_session, username):
    return await UserRepository.create(
        db_session,
        username=username,
        phone_number=f"+237{uuid.uuid4().int % 10**9:09d}",
        display_name=username,
    )


async def create_test_attachment(
    db_session,
    user_id,
    *,
    status="pending",
    created_at=None,
):
    attachment = await AttachmentRepository.create(
        db_session,
        uploaded_by_user_id=user_id,
        bucket="nextext-media",
        storage_key=f"users/{user_id}/{uuid.uuid4()}",
        file_name="photo.jpg",
        mime_type="image/jpeg",
        media_type="image",
        size_bytes=2048,
    )

    attachment.status = status

    if created_at is not None:
        attachment.created_at = created_at

    await db_session.flush()

    return attachment


@pytest.mark.asyncio
async def test_get_owned_by_id_returns_attachment_for_owner(db_session):
    user = await create_test_user(db_session, "attachment_owner")
    attachment = await create_test_attachment(db_session, user.id)

    result = await AttachmentRepository.get_owned_by_id(
        db_session,
        attachment_id=attachment.id,
        user_id=user.id,
    )

    assert result is not None
    assert result.id == attachment.id
    assert result.uploaded_by_user_id == user.id


@pytest.mark.asyncio
async def test_get_owned_by_id_does_not_return_another_users_attachment(
    db_session,
):
    owner = await create_test_user(db_session, "attachment_owner_two")
    another_user = await create_test_user(
        db_session,
        "attachment_other_user",
    )
    attachment = await create_test_attachment(db_session, owner.id)

    result = await AttachmentRepository.get_owned_by_id(
        db_session,
        attachment_id=attachment.id,
        user_id=another_user.id,
    )

    assert result is None


@pytest.mark.asyncio
async def test_get_owned_by_id_returns_none_for_missing_attachment(
    db_session,
):
    user = await create_test_user(db_session, "attachment_missing_user")

    result = await AttachmentRepository.get_owned_by_id(
        db_session,
        attachment_id=uuid.uuid4(),
        user_id=user.id,
    )

    assert result is None


@pytest.mark.asyncio
async def test_mark_ready_changes_attachment_status(db_session):
    user = await create_test_user(db_session, "attachment_ready_user")
    attachment = await create_test_attachment(db_session, user.id)

    assert attachment.status == "pending"

    result = await AttachmentRepository.mark_ready(
        db_session,
        attachment=attachment,
    )

    assert result.status == "ready"


@pytest.mark.asyncio
async def test_mark_ready_records_timezone_aware_upload_timestamp(
    db_session,
):
    user = await create_test_user(db_session, "attachment_timestamp_user")
    attachment = await create_test_attachment(db_session, user.id)

    result = await AttachmentRepository.mark_ready(
        db_session,
        attachment=attachment,
    )

    assert result.uploaded_at is not None
    assert result.uploaded_at.tzinfo is not None
    assert result.uploaded_at.utcoffset() == UTC.utcoffset(
        result.uploaded_at
    )



@pytest.mark.asyncio
async def test_cleanup_candidates_returns_old_pending_attachments(db_session):
    user = await create_test_user(db_session, "cleanup_pending_user")

    old_time = datetime.now(UTC) - timedelta(hours=25)

    attachment = await create_test_attachment(
        db_session,
        user.id,
        status="pending",
        created_at=old_time,
    )

    result = await AttachmentRepository.get_cleanup_candidates(
        db_session,
        older_than=datetime.now(UTC) - timedelta(hours=24),
    )

    assert [item.id for item in result] == [attachment.id]


@pytest.mark.asyncio
async def test_cleanup_candidates_returns_old_failed_attachments(db_session):
    user = await create_test_user(db_session, "cleanup_failed_user")

    old_time = datetime.now(UTC) - timedelta(hours=25)

    attachment = await create_test_attachment(
        db_session,
        user.id,
        status="failed",
        created_at=old_time,
    )

    result = await AttachmentRepository.get_cleanup_candidates(
        db_session,
        older_than=datetime.now(UTC) - timedelta(hours=24),
    )

    assert [item.id for item in result] == [attachment.id]


@pytest.mark.asyncio
async def test_cleanup_candidates_excludes_recent_attachments(db_session):
    user = await create_test_user(db_session, "cleanup_recent_user")

    attachment = await create_test_attachment(
        db_session,
        user.id,
        created_at=datetime.now(UTC) - timedelta(hours=2),
    )

    result = await AttachmentRepository.get_cleanup_candidates(
        db_session,
        older_than=datetime.now(UTC) - timedelta(hours=24),
    )

    assert attachment.id not in [item.id for item in result]


@pytest.mark.asyncio
async def test_cleanup_candidates_excludes_ready_attachments(db_session):
    user = await create_test_user(db_session, "cleanup_ready_user")

    attachment = await create_test_attachment(
        db_session,
        user.id,
        status="ready",
        created_at=datetime.now(UTC) - timedelta(days=2),
    )

    result = await AttachmentRepository.get_cleanup_candidates(
        db_session,
        older_than=datetime.now(UTC) - timedelta(hours=24),
    )

    assert attachment.id not in [item.id for item in result]

@pytest.mark.asyncio
async def test_cleanup_candidates_excludes_message_linked_attachments(
    db_session,
):
    alice = await create_test_user(db_session, "cleanup_linked_alice")
    bob = await create_test_user(db_session, "cleanup_linked_bob")

    attachment = await create_test_attachment(
        db_session,
        alice.id,
        status="pending",
        created_at=datetime.now(UTC) - timedelta(days=2),
    )

    conversation = await ConversationRepository.create_direct(
        db_session,
        created_by_id=alice.id,
        user_low_id=min(alice.id, bob.id),
        user_high_id=max(alice.id, bob.id),
    )

    message = await MessageRepository.create(
        db_session,
        conversation_id=conversation.id,
        sender_id=alice.id,
        content="Attachment protection test",
    )

    db_session.add(
        MessageAttachment(
            message_id=message.id,
            attachment_id=attachment.id,
            position=0,
        )
    )

    await db_session.flush()

    result = await AttachmentRepository.get_cleanup_candidates(
        db_session,
        older_than=datetime.now(UTC) - timedelta(hours=24),
    )

    assert attachment.id not in [item.id for item in result]
    
@pytest.mark.asyncio
async def test_cleanup_candidates_respects_batch_size(db_session):
    user = await create_test_user(db_session, "cleanup_batch_user")

    old_date = datetime.now(UTC) - timedelta(days=2)

    attachments = [
        await create_test_attachment(
            db_session,
            user.id,
            status="pending",
            created_at=old_date,
        )
        for _ in range(3)
    ]

    result = await AttachmentRepository.get_cleanup_candidates(
        db_session,
        older_than=datetime.now(UTC) - timedelta(hours=24),
        batch_size=2,
    )

    result_ids = {attachment.id for attachment in result}
    expected_ids = {attachment.id for attachment in attachments}

    assert len(result) == 2
    assert result_ids.issubset(expected_ids)
    