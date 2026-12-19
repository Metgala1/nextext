import uuid
from datetime import UTC

import pytest

from app.repositories.attachment_repository import AttachmentRepository
from app.repositories.user_repository import UserRepository


async def create_test_user(db_session, username):
    return await UserRepository.create(
        db_session,
        username=username,
        phone_number=f"+237{uuid.uuid4().int % 10**9:09d}",
        display_name=username,
    )


async def create_test_attachment(db_session, user_id):
    return await AttachmentRepository.create(
        db_session,
        uploaded_by_user_id=user_id,
        bucket="nextext-media",
        storage_key=f"users/{user_id}/{uuid.uuid4()}",
        file_name="photo.jpg",
        mime_type="image/jpeg",
        media_type="image",
        size_bytes=2048,
    )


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
