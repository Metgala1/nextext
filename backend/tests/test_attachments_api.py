
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import app.api.attachments as attachments_api
from app.services.attachment_service import (
    AttachmentMetadataMismatchError,
    AttachmentNotFoundError,
    AttachmentUploadError,
    AttachmentVerificationError,
)


async def register_and_login(api_client, phone_number: str, username: str):
    otp_response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={
            "phone_number": phone_number,
            "purpose": "registration",
        },
    )
    assert otp_response.status_code == 201
    otp_data = otp_response.json()

    confirm_response = await api_client.post(
        "/api/v1/auth/confirm-otp",
        json={
            "verification_id": otp_data["verification_id"],
            "code": otp_data["development_code"],
        },
    )
    assert confirm_response.status_code == 200

    register_response = await api_client.post(
        "/api/v1/auth/register",
        json={
            "verification_id": otp_data["verification_id"],
            "username": username,
        },
    )
    assert register_response.status_code == 201

    login_otp = await api_client.post(
        "/api/v1/auth/request-otp",
        json={
            "phone_number": phone_number,
            "purpose": "login",
        },
    )
    assert login_otp.status_code == 201
    login_data = login_otp.json()

    login_confirm = await api_client.post(
        "/api/v1/auth/confirm-otp",
        json={
            "verification_id": login_data["verification_id"],
            "code": login_data["development_code"],
        },
    )
    assert login_confirm.status_code == 200

    login_response = await api_client.post(
        "/api/v1/auth/login",
        json={"verification_id": login_data["verification_id"]},
    )
    assert login_response.status_code == 200


@pytest.mark.asyncio
async def test_upload_requires_authentication(api_client):
    response = await api_client.post(
        "/api/v1/attachments/uploads",
        json={
            "file_name": "photo.jpg",
            "mime_type": "image/jpeg",
            "size_bytes": 1024,
        },
    )

    assert response.status_code == 401



@pytest.mark.asyncio
async def test_authenticated_user_can_prepare_attachment_upload(
    api_client,
    monkeypatch,
):
    await register_and_login(
        api_client,
        "+237699310001",
        "attachment_alice",
    )

    attachment = SimpleNamespace(
        id=uuid.uuid4(),
        file_name="photo.jpg",
        mime_type="image/jpeg",
        media_type="image",
        size_bytes=1024,
        width=None,
        height=None,
        duration_seconds=None,
        status="pending",
        created_at=datetime.now(UTC),
        uploaded_at=None,
        bucket="nextext-media",
        storage_key="users/test-user/test-file",
    )

    upload_details = {
        "upload_url": (
            "https://testproject.supabase.co/"
            "storage/v1/object/upload/sign/"
            "nextext-media/users/test-user/test-file?token=test-token"
        ),
        "bucket": "nextext-media",
        "storage_key": "users/test-user/test-file",
    }

    create_upload_mock = AsyncMock(
        return_value=(attachment, upload_details)
    )

    monkeypatch.setattr(
        attachments_api.AttachmentService,
        "create_upload",
        create_upload_mock,
    )

    response = await api_client.post(
        "/api/v1/attachments/uploads",
        json={
            "file_name": "photo.jpg",
            "mime_type": "image/jpeg",
            "size_bytes": 1024,
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["attachment"]["id"] == str(attachment.id)
    assert data["attachment"]["file_name"] == "photo.jpg"
    assert data["attachment"]["media_type"] == "image"
    assert data["attachment"]["status"] == "pending"

    assert data["upload_url"] == upload_details["upload_url"]
    assert data["bucket"] == "nextext-media"
    assert data["storage_key"] == "users/test-user/test-file"

    create_upload_mock.assert_awaited_once()



@pytest.mark.asyncio
async def test_upload_rejects_unsupported_mime_type(api_client):
    await register_and_login(
        api_client,
        "+237699310002",
        "attachment_bob",
    )

    response = await api_client.post(
        "/api/v1/attachments/uploads",
        json={
            "file_name": "archive.zip",
            "mime_type": "application/zip",
            "size_bytes": 1024,
        },
    )

    assert response.status_code == 400


@pytest.mark.asyncio
async def test_upload_rejects_oversized_file(api_client):
    from app.core.config import settings

    await register_and_login(
        api_client,
        "+237699310003",
        "attachment_charlie",
    )

    response = await api_client.post(
        "/api/v1/attachments/uploads",
        json={
            "file_name": "large-video.mp4",
            "mime_type": "video/mp4",
            "size_bytes": settings.MAX_ATTACHMENT_SIZE_BYTES + 1,
        },
    )

    assert response.status_code == 400


@pytest.mark.asyncio
async def test_upload_returns_502_when_supabase_preparation_fails(
    api_client,
    monkeypatch,
):
    await register_and_login(
        api_client,
        "+237699310004",
        "attachment_david",
    )

    create_upload_mock = AsyncMock(
        side_effect=AttachmentUploadError(
            "Could not prepare the file upload."
        )
    )

    monkeypatch.setattr(
        attachments_api.AttachmentService,
        "create_upload",
        create_upload_mock,
    )

    response = await api_client.post(
        "/api/v1/attachments/uploads",
        json={
            "file_name": "photo.jpg",
            "mime_type": "image/jpeg",
            "size_bytes": 1024,
        },
    )

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "Could not prepare the file upload."
    )
    create_upload_mock.assert_awaited_once()



@pytest.mark.asyncio
async def test_confirm_upload_requires_authentication(api_client):
    attachment_id = uuid.uuid4()

    response = await api_client.post(
        f"/api/v1/attachments/uploads/{attachment_id}/confirm",
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_authenticated_user_can_confirm_attachment_upload(
    api_client,
    monkeypatch,
):
    await register_and_login(
        api_client,
        "+237699310005",
        "attachment_eve",
    )

    attachment_id = uuid.uuid4()

    attachment = SimpleNamespace(
        id=attachment_id,
        file_name="photo.jpg",
        mime_type="image/jpeg",
        media_type="image",
        size_bytes=2048,
        width=None,
        height=None,
        duration_seconds=None,
        status="ready",
        created_at=datetime.now(UTC),
        uploaded_at=datetime.now(UTC),
    )

    confirm_mock = AsyncMock(return_value=attachment)

    monkeypatch.setattr(
        attachments_api.AttachmentService,
        "confirm_upload",
        confirm_mock,
    )

    response = await api_client.post(
        f"/api/v1/attachments/uploads/{attachment_id}/confirm",
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == str(attachment_id)
    assert data["file_name"] == "photo.jpg"
    assert data["media_type"] == "image"
    assert data["status"] == "ready"
    assert data["uploaded_at"] is not None

    confirm_mock.assert_awaited_once()


@pytest.mark.asyncio
async def test_confirm_upload_returns_404_when_attachment_is_not_found(
    api_client,
    monkeypatch,
):
    await register_and_login(
        api_client,
        "+237699310006",
        "attachment_frank",
    )

    attachment_id = uuid.uuid4()

    confirm_mock = AsyncMock(
        side_effect=AttachmentNotFoundError(
            "Attachment not found."
        )
    )

    monkeypatch.setattr(
        attachments_api.AttachmentService,
        "confirm_upload",
        confirm_mock,
    )

    response = await api_client.post(
        f"/api/v1/attachments/uploads/{attachment_id}/confirm",
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Attachment not found."

    confirm_mock.assert_awaited_once()


@pytest.mark.asyncio
async def test_confirm_upload_returns_400_when_metadata_does_not_match(
    api_client,
    monkeypatch,
):
    await register_and_login(
        api_client,
        "+237699310007",
        "attachment_grace",
    )

    attachment_id = uuid.uuid4()

    confirm_mock = AsyncMock(
        side_effect=AttachmentMetadataMismatchError(
            "Uploaded file metadata does not match."
        )
    )

    monkeypatch.setattr(
        attachments_api.AttachmentService,
        "confirm_upload",
        confirm_mock,
    )

    response = await api_client.post(
        f"/api/v1/attachments/uploads/{attachment_id}/confirm",
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Uploaded file metadata does not match."
    )

    confirm_mock.assert_awaited_once()


@pytest.mark.asyncio
async def test_confirm_upload_returns_502_when_storage_verification_fails(
    api_client,
    monkeypatch,
):
    await register_and_login(
        api_client,
        "+237699310008",
        "attachment_henry",
    )

    attachment_id = uuid.uuid4()

    confirm_mock = AsyncMock(
        side_effect=AttachmentVerificationError(
            "Could not verify the uploaded file."
        )
    )

    monkeypatch.setattr(
        attachments_api.AttachmentService,
        "confirm_upload",
        confirm_mock,
    )

    response = await api_client.post(
        f"/api/v1/attachments/uploads/{attachment_id}/confirm",
    )

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "Could not verify the uploaded file."
    )

    confirm_mock.assert_awaited_once()
