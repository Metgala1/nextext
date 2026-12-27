import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError
from sqlalchemy import select

from app.models.attachment import Attachment
from app.models.status_reaction import StatusReaction
from app.models.status_update import StatusUpdate
from app.schemas.status_update import StatusUpdateCreate
from app.services.storage_service import StorageService
from tests.helpers import login_user, register_and_login, register_user


async def add_contact(api_client, phone_number: str) -> None:
    response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": phone_number},
    )
    assert response.status_code == 201

async def create_ready_attachment(
    db_session,
    *,
    user_id,
    media_type: str,
):
    attachment = Attachment(
        uploaded_by_user_id=user_id,
        storage_provider="supabase",
        bucket="nextext-media",
        storage_key=f"users/{user_id}/{uuid.uuid4()}",
        file_name="status-media.jpg" if media_type == "image" else "status-media.mp4",
        mime_type="image/jpeg" if media_type == "image" else "video/mp4",
        media_type=media_type,
        size_bytes=2048,
        status="ready",
        uploaded_at=datetime.now(UTC),
    )

    db_session.add(attachment)
    await db_session.flush()

    return attachment


async def test_create_text_status(api_client):
    await register_and_login(
        api_client,
        "+237699400501",
        "status_author",
    )

    response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "text",
            "content": "Hello from NexText!",
            "audience_mode": "contacts",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["content"] == "Hello from NexText!"
    assert data["media_type"] == "text"
    assert data["audience_mode"] == "contacts"
    assert data["user_id"] is not None
    assert data["expires_at"] is not None


async def test_blank_text_status_is_rejected(api_client):
    await register_and_login(
        api_client,
        "+237699400502",
        "blank_status_author",
    )

    for content in ("", "   "):
        response = await api_client.post(
            "/api/v1/statuses",
            json={
                "media_type": "text",
                "content": content,
                "audience_mode": "contacts",
            },
        )

        assert response.status_code == 422

    my_statuses = await api_client.get("/api/v1/statuses/mine")

    assert my_statuses.status_code == 200
    assert my_statuses.json() == []


async def test_non_mutual_contact_cannot_be_selected_as_audience(
    api_client,
):
    await register_and_login(
        api_client,
        "+237699400503",
        "status_audience_author",
    )
    bob = await register_user(
        api_client,
        "+237699400504",
        "status_audience_target",
    )

    # Alice saves Bob, but Bob does not save Alice.
    await add_contact(api_client, "+237699400504")
    

    response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "text",
            "content": "Private update",
            "audience_mode": "only_share_with",
            "audience_user_ids": [
                bob["id"]
            ],
        },
    )

    # The selected ID is not a mutual contact.
    assert response.status_code == 400

    my_statuses = await api_client.get("/api/v1/statuses/mine")

    assert my_statuses.status_code == 200
    assert my_statuses.json() == []


async def test_contacts_audience_only_includes_mutual_contacts(
    api_client,
):
    await register_and_login(
        api_client,
        "+237699400505",
        "status_contacts_author",
    )

    await register_user(
        api_client,
        "+237699400506",
        "status_mutual_viewer",
    )

    await register_user(
        api_client,
        "+237699400507",
        "status_one_way_viewer",
    )

    # Alice saves both Bob and Carol.
    await add_contact(api_client, "+237699400506")
    await add_contact(api_client, "+237699400507")

    # Bob also saves Alice, making their relationship mutual.
    await login_user(api_client, "+237699400506")
    await add_contact(api_client, "+237699400505")

    # Alice publishes the status.
    await login_user(api_client, "+237699400505")

    create_response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "text",
            "content": "Only mutual contacts should see this.",
            "audience_mode": "contacts",
        },
    )

    assert create_response.status_code == 201

    status_id = create_response.json()["id"]

    # Bob is a mutual contact and should see it.
    await login_user(api_client, "+237699400506")

    bob_feed = await api_client.get("/api/v1/statuses/feed")

    assert bob_feed.status_code == 200
    assert [item["id"] for item in bob_feed.json()] == [status_id]

    # Carol is only Alice's contact, not a mutual contact.
    await login_user(api_client, "+237699400507")

    carol_feed = await api_client.get("/api/v1/statuses/feed")

    assert carol_feed.status_code == 200
    assert carol_feed.json() == []


async def test_removing_mutual_contact_revokes_status_feed_access(
    api_client,
):
    await register_and_login(
        api_client,
        "+237699400508",
        "status_revocation_author",
    )

    await register_user(
        api_client,
        "+237699400509",
        "status_revocation_viewer",
    )

    # Alice saves Bob.
    await add_contact(api_client, "+237699400509")

    # Bob saves Alice.
    await login_user(api_client, "+237699400509")
    await add_contact(api_client, "+237699400508")

    # Alice publishes a status.
    await login_user(api_client, "+237699400508")

    create_response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "text",
            "content": "This access can be revoked.",
            "audience_mode": "contacts",
        },
    )

    assert create_response.status_code == 201

    # Bob initially sees the status.
    await login_user(api_client, "+237699400509")

    feed_before_removal = await api_client.get("/api/v1/statuses/feed")

    assert feed_before_removal.status_code == 200
    assert len(feed_before_removal.json()) == 1

    # Bob removes Alice from his contacts.
    contacts_response = await api_client.get("/api/v1/contacts")

    assert contacts_response.status_code == 200

    alice_contact = next(
        contact
        for contact in contacts_response.json()
        if contact["phone_number"] == "+237699400508"
    )

    delete_response = await api_client.delete(
        f"/api/v1/contacts/{alice_contact['id']}"
    )

    assert delete_response.status_code == 204

    # The status audience row still exists, but access is revoked.
    feed_after_removal = await api_client.get("/api/v1/statuses/feed")

    assert feed_after_removal.status_code == 200
    assert feed_after_removal.json() == []


async def test_contacts_except_excludes_selected_mutual_contact(api_client):
    await register_and_login(
        api_client,
        "+237699400510",
        "status_except_author",
    )

    bob = await register_user(
        api_client,
        "+237699400511",
        "status_except_bob",
    )
    carol = await register_user(
        api_client,
        "+237699400512",
        "status_except_carol",
    )

    # Alice adds Bob and Carol.
    await add_contact(api_client, "+237699400511")
    await add_contact(api_client, "+237699400512")

    # Bob and Carol both add Alice.
    await login_user(api_client, "+237699400511")
    await add_contact(api_client, "+237699400510")

    await login_user(api_client, "+237699400512")
    await add_contact(api_client, "+237699400510")

    # Alice excludes Bob.
    await login_user(api_client, "+237699400510")

    create_response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "text",
            "content": "Bob should not see this.",
            "audience_mode": "contacts_except",
            "audience_user_ids": [bob["id"]],
        },
    )

    assert create_response.status_code == 201

    status_id = create_response.json()["id"]

    await login_user(api_client, "+237699400511")
    bob_feed = await api_client.get("/api/v1/statuses/feed")

    assert bob_feed.status_code == 200
    assert bob_feed.json() == []

    await login_user(api_client, "+237699400512")
    carol_feed = await api_client.get("/api/v1/statuses/feed")

    assert carol_feed.status_code == 200
    assert [item["id"] for item in carol_feed.json()] == [status_id]


async def test_contacts_except_rejects_non_mutual_contact(api_client):
    await register_and_login(
        api_client,
        "+237699400513",
        "status_except_validation",
    )

    bob = await register_user(
        api_client,
        "+237699400514",
        "status_except_non_mutual",
    )

    # Alice adds Bob, but Bob does not add Alice.
    await add_contact(api_client, "+237699400514")

    response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "text",
            "content": "Test exclusion.",
            "audience_mode": "contacts_except",
            "audience_user_ids": [bob["id"]],
        },
    )

    assert response.status_code == 400


async def test_only_share_with_includes_selected_mutual_contact(api_client):
    await register_and_login(
        api_client,
        "+237699400515",
        "status_only_author",
    )

    bob = await register_user(
        api_client,
        "+237699400516",
        "status_only_bob",
    )
    carol = await register_user(
        api_client,
        "+237699400517",
        "status_only_carol",
    )

    # Alice adds both contacts.
    await add_contact(api_client, "+237699400516")
    await add_contact(api_client, "+237699400517")

    # Bob and Carol both add Alice.
    await login_user(api_client, "+237699400516")
    await add_contact(api_client, "+237699400515")

    await login_user(api_client, "+237699400517")
    await add_contact(api_client, "+237699400515")

    # Alice shares only with Bob.
    await login_user(api_client, "+237699400515")

    create_response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "text",
            "content": "Only Bob should see this.",
            "audience_mode": "only_share_with",
            "audience_user_ids": [bob["id"]],
        },
    )

    assert create_response.status_code == 201

    status_id = create_response.json()["id"]

    await login_user(api_client, "+237699400516")
    bob_feed = await api_client.get("/api/v1/statuses/feed")

    assert bob_feed.status_code == 200
    assert [item["id"] for item in bob_feed.json()] == [status_id]

    await login_user(api_client, "+237699400517")
    carol_feed = await api_client.get("/api/v1/statuses/feed")

    assert carol_feed.status_code == 200
    assert carol_feed.json() == []


async def test_only_share_with_rejects_unselected_mutual_contact(api_client):
    await register_and_login(
        api_client,
        "+237699400518",
        "status_only_unselected_author",
    )

    bob = await register_user(
        api_client,
        "+237699400519",
        "status_only_unselected_bob",
    )

    await add_contact(api_client, "+237699400519")

    await login_user(api_client, "+237699400519")
    await add_contact(api_client, "+237699400518")

    # Alice selects nobody. Schema validation should reject this.
    await login_user(api_client, "+237699400518")

    response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "text",
            "content": "Nobody should see this.",
            "audience_mode": "only_share_with",
            "audience_user_ids": [],
        },
    )

    assert response.status_code == 422


async def test_only_share_with_rejects_non_mutual_contact(api_client):
    await register_and_login(
        api_client,
        "+237699400520",
        "status_only_validation_author",
    )

    bob = await register_user(
        api_client,
        "+237699400521",
        "status_only_validation_bob",
    )

    # Alice adds Bob, but Bob does not add Alice.
    await add_contact(api_client, "+237699400521")

    response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "text",
            "content": "Test restricted audience.",
            "audience_mode": "only_share_with",
            "audience_user_ids": [bob["id"]],
        },
    )

    assert response.status_code == 400



async def test_create_image_status_returns_signed_download_url(
    api_client,
    db_session,
    monkeypatch,
):
    user = await register_and_login(
        api_client,
        "+237699400530",
        "status_image_author",
    )

    attachment = await create_ready_attachment(
        db_session,
        user_id=uuid.UUID(user["id"]),
        media_type="image",
    )

    expected_url = "https://storage.example/image.jpg?token=test"

    create_url = AsyncMock(return_value=expected_url)
    monkeypatch.setattr(
        StorageService,
        "create_signed_download_url",
        create_url,
    )

    response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "image",
            "content": "A beautiful afternoon!",
            "attachment_id": str(attachment.id),
            "audience_mode": "contacts",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["media_type"] == "image"
    assert data["content"] == "A beautiful afternoon!"
    assert data["download_url"] == expected_url

    stored_status = await db_session.scalar(
        select(StatusUpdate).where(
            StatusUpdate.id == uuid.UUID(data["id"])
        )
    )
    assert stored_status is not None
    assert stored_status.content == "A beautiful afternoon!"

    create_url.assert_awaited_once()


async def test_create_video_status_returns_signed_download_url(
    api_client,
    db_session,
    monkeypatch,
):
    user = await register_and_login(
        api_client,
        "+237699400531",
        "status_video_author",
    )

    attachment = await create_ready_attachment(
        db_session,
        user_id=uuid.UUID(user["id"]),
        media_type="video",
    )

    expected_url = "https://storage.example/video.mp4?token=test"

    create_url = AsyncMock(return_value=expected_url)
    monkeypatch.setattr(
        StorageService,
        "create_signed_download_url",
        create_url,
    )

    response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "video",
            "content": "A little moment worth sharing.",
            "attachment_id": str(attachment.id),
            "audience_mode": "contacts",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["media_type"] == "video"
    assert data["content"] == "A little moment worth sharing."
    assert data["download_url"] == expected_url

    stored_status = await db_session.scalar(
        select(StatusUpdate).where(
            StatusUpdate.id == uuid.UUID(data["id"])
        )
    )
    assert stored_status is not None
    assert stored_status.content == "A little moment worth sharing."

    create_url.assert_awaited_once()


async def test_create_text_status_returns_null_download_url(api_client):
    await register_and_login(
        api_client,
        "+237699400532",
        "status_text_url_author",
    )

    response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "text",
            "content": "A normal text status.",
            "audience_mode": "contacts",
        },
    )

    assert response.status_code == 201
    assert response.json()["download_url"] is None


async def test_my_statuses_returns_signed_media_url(
    api_client,
    db_session,
    monkeypatch,
):
    user = await register_and_login(
        api_client,
        "+237699400533",
        "status_mine_media_author",
    )

    attachment = await create_ready_attachment(
        db_session,
        user_id=uuid.UUID(user["id"]),
        media_type="image",
    )

    expected_url = "https://storage.example/mine.jpg?token=test"

    monkeypatch.setattr(
        StorageService,
        "create_signed_download_url",
        AsyncMock(return_value=expected_url),
    )

    create_response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "image",
            "attachment_id": str(attachment.id),
            "audience_mode": "contacts",
        },
    )

    assert create_response.status_code == 201

    mine_response = await api_client.get("/api/v1/statuses/mine")

    assert mine_response.status_code == 200
    assert len(mine_response.json()) == 1
    assert mine_response.json()[0]["download_url"] == expected_url


async def test_feed_returns_signed_media_url(
    api_client,
    db_session,
    monkeypatch,
):
    author = await register_and_login(
        api_client,
        "+237699400534",
        "status_feed_media_author",
    )

    viewer = await register_user(
        api_client,
        "+237699400535",
        "status_feed_media_viewer",
    )

    # Create a mutual contact relationship.
    await add_contact(api_client, "+237699400535")

    await login_user(api_client, "+237699400535")
    await add_contact(api_client, "+237699400534")

    await login_user(api_client, "+237699400534")

    attachment = await create_ready_attachment(
        db_session,
        user_id=uuid.UUID(author["id"]),
        media_type="image",
    )

    expected_url = "https://storage.example/feed.jpg?token=test"

    monkeypatch.setattr(
        StorageService,
        "create_signed_download_url",
        AsyncMock(return_value=expected_url),
    )

    create_response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "image",
            "attachment_id": str(attachment.id),
            "audience_mode": "contacts",
        },
    )

    assert create_response.status_code == 201

    await login_user(api_client, "+237699400535")

    feed_response = await api_client.get("/api/v1/statuses/feed")

    assert feed_response.status_code == 200
    assert len(feed_response.json()) == 1
    assert feed_response.json()[0]["download_url"] == expected_url

async def create_mutual_contact_status(
    api_client,
    *,
    author_phone: str,
    author_username: str,
    viewer_phone: str,
    viewer_username: str,
):
    await register_and_login(
        api_client,
        author_phone,
        author_username,
    )

    viewer = await register_user(
        api_client,
        viewer_phone,
        viewer_username,
    )

    # Author saves viewer.
    await add_contact(api_client, viewer_phone)

    # Viewer saves author, completing the mutual relationship.
    await login_user(api_client, viewer_phone)
    await add_contact(api_client, author_phone)

    # Author publishes the status.
    await login_user(api_client, author_phone)

    response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "text",
            "content": "Testing NexText status views.",
            "audience_mode": "contacts",
        },
    )

    assert response.status_code == 201

    status_id = response.json()["id"]

    # Leave the authenticated client logged in as the viewer.
    await login_user(api_client, viewer_phone)

    return status_id, viewer

async def test_user_can_record_status_view(api_client):
    status_id, viewer = await create_mutual_contact_status(
        api_client,
        author_phone="+237699400601",
        author_username="view_author",
        viewer_phone="+237699400602",
        viewer_username="view_viewer",
    )

    response = await api_client.post(
        f"/api/v1/statuses/{status_id}/view"
    )

    assert response.status_code == 204

    # The owner should see the recorded viewer.
    await login_user(api_client, "+237699400601")

    viewers_response = await api_client.get(
        f"/api/v1/statuses/{status_id}/views"
    )

    assert viewers_response.status_code == 200
    assert len(viewers_response.json()) == 1
    assert viewers_response.json()[0]["viewer_id"] == viewer["id"]


async def test_repeated_status_views_do_not_create_duplicates(
    api_client,
):
    status_id, viewer = await create_mutual_contact_status(
        api_client,
        author_phone="+237699400603",
        author_username="duplicate_author",
        viewer_phone="+237699400604",
        viewer_username="duplicate_viewer",
    )

    first_response = await api_client.post(
        f"/api/v1/statuses/{status_id}/view"
    )

    second_response = await api_client.post(
        f"/api/v1/statuses/{status_id}/view"
    )

    assert first_response.status_code == 204
    assert second_response.status_code == 204

    await login_user(api_client, "+237699400603")

    viewers_response = await api_client.get(
        f"/api/v1/statuses/{status_id}/views"
    )

    assert viewers_response.status_code == 200
    assert len(viewers_response.json()) == 1
    assert viewers_response.json()[0]["viewer_id"] == viewer["id"]


async def test_user_cannot_record_view_of_own_status(api_client):
    await register_and_login(
        api_client,
        "+237699400605",
        "self_view_author",
    )

    create_response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "text",
            "content": "My own status.",
            "audience_mode": "contacts",
        },
    )

    assert create_response.status_code == 201

    status_id = create_response.json()["id"]

    response = await api_client.post(
        f"/api/v1/statuses/{status_id}/view"
    )

    assert response.status_code == 404

    viewers_response = await api_client.get(
        f"/api/v1/statuses/{status_id}/views"
    )

    assert viewers_response.status_code == 200
    assert viewers_response.json() == []


async def test_non_owner_cannot_retrieve_status_viewers(api_client):
    status_id, _ = await create_mutual_contact_status(
        api_client,
        author_phone="+237699400606",
        author_username="private_view_author",
        viewer_phone="+237699400607",
        viewer_username="private_view_viewer",
    )

    response = await api_client.get(
        f"/api/v1/statuses/{status_id}/views"
    )

    assert response.status_code == 404


async def test_owner_can_retrieve_status_viewer_details(api_client):
    status_id, viewer = await create_mutual_contact_status(
        api_client,
        author_phone="+237699400608",
        author_username="viewer_details_author",
        viewer_phone="+237699400609",
        viewer_username="viewer_details_user",
    )

    view_response = await api_client.post(
        f"/api/v1/statuses/{status_id}/view"
    )

    assert view_response.status_code == 204

    # Only the owner can retrieve the viewers list.
    await login_user(api_client, "+237699400608")

    response = await api_client.get(
        f"/api/v1/statuses/{status_id}/views"
    )

    assert response.status_code == 200

    viewers = response.json()

    assert len(viewers) == 1
    assert viewers[0]["status_id"] == status_id
    assert viewers[0]["viewer_id"] == viewer["id"]
    assert viewers[0]["username"] == "viewer_details_user"
    assert "viewed_at" in viewers[0]


async def test_expired_status_cannot_receive_view(
    api_client,
    db_session,
):
    status_id, _ = await create_mutual_contact_status(
        api_client,
        author_phone="+237699400610",
        author_username="expired_view_author",
        viewer_phone="+237699400611",
        viewer_username="expired_view_user",
    )

    status_update = await db_session.scalar(
        select(StatusUpdate).where(StatusUpdate.id == uuid.UUID(status_id))
    )

    assert status_update is not None

    now = datetime.now(UTC)

    status_update.created_at = now - timedelta(hours=25)
    status_update.expires_at = now - timedelta(hours=1)

    await db_session.flush()

    response = await api_client.post(
        f"/api/v1/statuses/{status_id}/view"
    )

    assert response.status_code == 404
    
async def test_deleted_status_cannot_receive_view(
    api_client,
    db_session,
):
    status_id, _ = await create_mutual_contact_status(
        api_client,
        author_phone="+237699400612",
        author_username="deleted_view_author",
        viewer_phone="+237699400613",
        viewer_username="deleted_view_user",
    )

    status_update = await db_session.scalar(
        select(StatusUpdate).where(StatusUpdate.id == uuid.UUID(status_id))
    )

    assert status_update is not None

    status_update.deleted_at = datetime.now(UTC)
    await db_session.flush()

    response = await api_client.post(
        f"/api/v1/statuses/{status_id}/view"
    )

    assert response.status_code == 404
    
async def test_removing_mutual_contact_revokes_status_view_access(
    api_client,
):
    status_id, _ = await create_mutual_contact_status(
        api_client,
        author_phone="+237699400614",
        author_username="revoked_view_author",
        viewer_phone="+237699400615",
        viewer_username="revoked_view_user",
    )

    # Viewer initially has permission to record a view.
    first_response = await api_client.post(
        f"/api/v1/statuses/{status_id}/view"
    )

    assert first_response.status_code == 204

    # Viewer removes the author's contact.
    contacts_response = await api_client.get("/api/v1/contacts")

    assert contacts_response.status_code == 200

    author_contact = next(
        contact
        for contact in contacts_response.json()
        if contact["phone_number"] == "+237699400614"
    )

    delete_response = await api_client.delete(
        f"/api/v1/contacts/{author_contact['id']}"
    )

    assert delete_response.status_code == 204

    # The old audience entry must no longer grant access.
    second_response = await api_client.post(
        f"/api/v1/statuses/{status_id}/view"
    )

    assert second_response.status_code == 404
    
    
def test_image_status_accepts_optional_caption():
    request = StatusUpdateCreate(
        media_type="image",
        attachment_id=uuid.uuid4(),
    )

    assert request.content is None


def test_media_status_normalizes_blank_caption():
    request = StatusUpdateCreate(
        media_type="video",
        attachment_id=uuid.uuid4(),
        content="   ",
    )

    assert request.content is None


def test_media_status_rejects_caption_over_700_characters():
    with pytest.raises(ValidationError):
        StatusUpdateCreate(
            media_type="image",
            attachment_id=uuid.uuid4(),
            content="a" * 701,
        )

def test_image_status_accepts_optional_caption():
    request = StatusUpdateCreate(
        media_type="image",
        attachment_id=uuid.uuid4(),
    )

    assert request.content is None


def test_media_status_normalizes_blank_caption():
    request = StatusUpdateCreate(
        media_type="video",
        attachment_id=uuid.uuid4(),
        content="   ",
    )

    assert request.content is None


def test_media_status_rejects_caption_over_700_characters():
    with pytest.raises(ValidationError):
        StatusUpdateCreate(
            media_type="image",
            attachment_id=uuid.uuid4(),
            content="a" * 701,
        )

async def test_owner_can_delete_own_status(api_client):
    await register_and_login(
        api_client,
        "+237699400620",
        "delete_status_owner",
    )

    create_response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "text",
            "content": "This status will be deleted.",
            "audience_mode": "contacts",
        },
    )

    assert create_response.status_code == 201

    status_id = create_response.json()["id"]

    delete_response = await api_client.delete(
        f"/api/v1/statuses/{status_id}"
    )

    assert delete_response.status_code == 204
    assert delete_response.content == b""


async def test_deleted_status_disappears_from_my_statuses(api_client):
    await register_and_login(
        api_client,
        "+237699400621",
        "delete_status_disappear",
    )

    create_response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "text",
            "content": "This should disappear.",
            "audience_mode": "contacts",
        },
    )

    assert create_response.status_code == 201

    status_id = create_response.json()["id"]

    delete_response = await api_client.delete(
        f"/api/v1/statuses/{status_id}"
    )

    assert delete_response.status_code == 204

    mine_response = await api_client.get("/api/v1/statuses/mine")

    assert mine_response.status_code == 200
    assert all(
        status["id"] != status_id
        for status in mine_response.json()
    )


async def test_non_owner_cannot_delete_another_users_status(api_client):
    await register_and_login(
        api_client,
        "+237699400622",
        "delete_status_author",
    )

    create_response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "text",
            "content": "Only my owner can delete this.",
            "audience_mode": "contacts",
        },
    )

    assert create_response.status_code == 201

    status_id = create_response.json()["id"]

    await register_and_login(
        api_client,
        "+237699400623",
        "delete_status_other_user",
    )

    delete_response = await api_client.delete(
        f"/api/v1/statuses/{status_id}"
    )

    assert delete_response.status_code == 404


async def test_repeated_status_deletion_returns_404(api_client):
    await register_and_login(
        api_client,
        "+237699400624",
        "delete_status_repeat",
    )

    create_response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "text",
            "content": "Delete me only once.",
            "audience_mode": "contacts",
        },
    )

    assert create_response.status_code == 201

    status_id = create_response.json()["id"]

    first_delete = await api_client.delete(
        f"/api/v1/statuses/{status_id}"
    )

    second_delete = await api_client.delete(
        f"/api/v1/statuses/{status_id}"
    )

    assert first_delete.status_code == 204
    assert second_delete.status_code == 404


async def test_expired_status_cannot_be_deleted(
    api_client,
    db_session,
):
    await register_and_login(
        api_client,
        "+237699400625",
        "delete_status_expired",
    )

    create_response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "text",
            "content": "This status has expired.",
            "audience_mode": "contacts",
        },
    )

    assert create_response.status_code == 201

    status_id = create_response.json()["id"]

    status_update = await db_session.scalar(
        select(StatusUpdate).where(
            StatusUpdate.id == uuid.UUID(status_id)
        )
    )

    assert status_update is not None

    now = datetime.now(UTC)

    status_update.created_at = now - timedelta(hours=25)
    status_update.expires_at = now - timedelta(hours=1)

    await db_session.flush()

    delete_response = await api_client.delete(
        f"/api/v1/statuses/{status_id}"
    )

    assert delete_response.status_code == 404
    
async def test_user_can_react_to_visible_status(
    api_client,
    db_session,
):
    status_id, viewer = await create_mutual_contact_status(
        api_client,
        author_phone="+237699400701",
        author_username="reaction_author",
        viewer_phone="+237699400702",
        viewer_username="reaction_viewer",
    )

    response = await api_client.put(
        f"/api/v1/statuses/{status_id}/reaction",
        json={"emoji": "❤️"},
    )

    assert response.status_code == 200

    data = response.json()
    assert data["emoji"] == "❤️"
    assert data["user_id"] == viewer["id"]
    assert data["username"] == "reaction_viewer"

    # The owner should see the reaction on their status.
    await login_user(api_client, "+237699400701")

    my_statuses = await api_client.get("/api/v1/statuses/mine")

    assert my_statuses.status_code == 200

    status = next(
        item for item in my_statuses.json()
        if item["id"] == status_id
    )

    assert len(status["reactions"]) == 1
    assert status["reactions"][0]["emoji"] == "❤️"
    assert status["reactions"][0]["user_id"] == viewer["id"]

    # Verify that the reaction was persisted.
    result = await db_session.execute(
        select(StatusReaction).where(
            StatusReaction.status_id == uuid.UUID(status_id),
            StatusReaction.user_id == uuid.UUID(viewer["id"]),
        )
    )

    assert result.scalar_one_or_none() is not None
    
async def test_reacting_again_updates_existing_reaction(
    api_client,
    db_session,
):
    status_id, viewer = await create_mutual_contact_status(
        api_client,
        author_phone="+237699400703",
        author_username="update_reaction_author",
        viewer_phone="+237699400704",
        viewer_username="update_reaction_viewer",
    )

    first_response = await api_client.put(
        f"/api/v1/statuses/{status_id}/reaction",
        json={"emoji": "❤️"},
    )

    second_response = await api_client.put(
        f"/api/v1/statuses/{status_id}/reaction",
        json={"emoji": "😂"},
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert second_response.json()["emoji"] == "😂"

    result = await db_session.execute(
        select(StatusReaction).where(
            StatusReaction.status_id == uuid.UUID(status_id),
            StatusReaction.user_id == uuid.UUID(viewer["id"]),
        )
    )

    reactions = result.scalars().all()

    assert len(reactions) == 1
    assert reactions[0].emoji == "😂"
    
async def test_user_can_remove_status_reaction(
    api_client,
    db_session,
):
    status_id, viewer = await create_mutual_contact_status(
        api_client,
        author_phone="+237699400705",
        author_username="remove_reaction_author",
        viewer_phone="+237699400706",
        viewer_username="remove_reaction_viewer",
    )

    create_response = await api_client.put(
        f"/api/v1/statuses/{status_id}/reaction",
        json={"emoji": "🔥"},
    )

    assert create_response.status_code == 200

    delete_response = await api_client.delete(
        f"/api/v1/statuses/{status_id}/reaction"
    )

    assert delete_response.status_code == 204

    result = await db_session.execute(
        select(StatusReaction).where(
            StatusReaction.status_id == uuid.UUID(status_id),
            StatusReaction.user_id == uuid.UUID(viewer["id"]),
        )
    )

    assert result.scalar_one_or_none() is None
    
async def test_removing_status_reaction_notifies_status_owner(
    api_client,
    db_session,
    monkeypatch,
):
    status_id, viewer = await create_mutual_contact_status(
        api_client,
        author_phone="+237699400741",
        author_username="delete_event_author",
        viewer_phone="+237699400742",
        viewer_username="delete_event_viewer",
    )

    create_response = await api_client.put(
        f"/api/v1/statuses/{status_id}/reaction",
        json={"emoji": "🔥"},
    )
    assert create_response.status_code == 200

    from sqlalchemy import select

    owner_result = await db_session.execute(
        select(StatusUpdate.user_id).where(
            StatusUpdate.id == uuid.UUID(status_id)
        )
    )
    owner_id = owner_result.scalar_one()

    broadcast_mock = AsyncMock()

    monkeypatch.setattr(
        "app.api.statuses.broadcast_status_event",
        broadcast_mock,
    )

    response = await api_client.delete(
        f"/api/v1/statuses/{status_id}/reaction"
    )

    assert response.status_code == 204

    broadcast_mock.assert_awaited_once()

    kwargs = broadcast_mock.await_args.kwargs

    assert kwargs["recipient_id"] == owner_id
    assert kwargs["payload"] == {
        "event": "status.reaction.deleted",
        "status_id": status_id,
        "user_id": viewer["id"],
    }
    
async def test_non_mutual_contact_cannot_react_to_status(api_client):
    await register_and_login(
        api_client,
        "+237699400707",
        "private_reaction_author",
    )

    await register_user(
        api_client,
        "+237699400708",
        "private_reaction_viewer",
    )

    create_response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "text",
            "content": "Only mutual contacts can see this.",
            "audience_mode": "contacts",
        },
    )

    assert create_response.status_code == 201

    status_id = create_response.json()["id"]

    await login_user(api_client, "+237699400708")

    response = await api_client.put(
        f"/api/v1/statuses/{status_id}/reaction",
        json={"emoji": "❤️"},
    )

    assert response.status_code == 404
    
async def test_user_cannot_react_to_own_status(api_client):
    await register_and_login(
        api_client,
        "+237699400709",
        "own_reaction_author",
    )

    create_response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "text",
            "content": "My own status.",
            "audience_mode": "contacts",
        },
    )

    assert create_response.status_code == 201

    status_id = create_response.json()["id"]

    response = await api_client.put(
        f"/api/v1/statuses/{status_id}/reaction",
        json={"emoji": "❤️"},
    )

    assert response.status_code == 404
    

async def test_expired_status_cannot_receive_reaction(
    api_client,
    db_session,
):
    status_id, _ = await create_mutual_contact_status(
        api_client,
        author_phone="+237699400710",
        author_username="expired_reaction_author",
        viewer_phone="+237699400711",
        viewer_username="expired_reaction_viewer",
    )

    status_update = await db_session.scalar(
        select(StatusUpdate).where(
            StatusUpdate.id == uuid.UUID(status_id)
        )
    )

    assert status_update is not None

    now = datetime.now(UTC)
    status_update.created_at = now - timedelta(hours=25)
    status_update.expires_at = now - timedelta(hours=1)

    await db_session.flush()

    response = await api_client.put(
        f"/api/v1/statuses/{status_id}/reaction",
        json={"emoji": "❤️"},
    )

    assert response.status_code == 404


async def test_deleted_status_cannot_receive_reaction(
    api_client,
    db_session,
):
    status_id, _ = await create_mutual_contact_status(
        api_client,
        author_phone="+237699400712",
        author_username="deleted_reaction_author",
        viewer_phone="+237699400713",
        viewer_username="deleted_reaction_viewer",
    )

    status_update = await db_session.scalar(
        select(StatusUpdate).where(
            StatusUpdate.id == uuid.UUID(status_id)
        )
    )

    assert status_update is not None

    status_update.deleted_at = datetime.now(UTC)
    await db_session.flush()

    response = await api_client.put(
        f"/api/v1/statuses/{status_id}/reaction",
        json={"emoji": "🔥"},
    )

    assert response.status_code == 404


async def test_excluded_mutual_contact_cannot_react_to_status(
    api_client,
):
    author_phone = "+237699400714"
    viewer_phone = "+237699400715"

    await register_and_login(
        api_client,
        author_phone,
        "excluded_reaction_author",
    )

    viewer = await register_user(
        api_client,
        viewer_phone,
        "excluded_reaction_viewer",
    )

    # Establish a mutual contact relationship.
    await add_contact(api_client, viewer_phone)

    await login_user(api_client, viewer_phone)
    await add_contact(api_client, author_phone)

    # Author excludes the viewer from this status.
    await login_user(api_client, author_phone)

    create_response = await api_client.post(
        "/api/v1/statuses",
        json={
            "media_type": "text",
            "content": "Not shared with this contact.",
            "audience_mode": "contacts_except",
            "audience_user_ids": [viewer["id"]],
        },
    )

    assert create_response.status_code == 201

    status_id = create_response.json()["id"]

    await login_user(api_client, viewer_phone)

    response = await api_client.put(
        f"/api/v1/statuses/{status_id}/reaction",
        json={"emoji": "❤️"},
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "emoji",
    [
        "",
        "   ",
        "a" * 33,
    ],
)
async def test_invalid_reaction_emoji_is_rejected(
    api_client,
    emoji,
):
    status_id, _ = await create_mutual_contact_status(
        api_client,
        author_phone="+237699400716",
        author_username="invalid_emoji_author",
        viewer_phone="+237699400717",
        viewer_username="invalid_emoji_viewer",
    )

    response = await api_client.put(
        f"/api/v1/statuses/{status_id}/reaction",
        json={"emoji": emoji},
    )

    assert response.status_code == 422


async def test_user_cannot_remove_another_users_reaction(
    api_client,
    db_session,
):
    status_id, viewer = await create_mutual_contact_status(
        api_client,
        author_phone="+237699400718",
        author_username="reaction_owner_author",
        viewer_phone="+237699400719",
        viewer_username="reaction_owner_viewer",
    )

    create_response = await api_client.put(
        f"/api/v1/statuses/{status_id}/reaction",
        json={"emoji": "😂"},
    )

    assert create_response.status_code == 200

    # The status owner cannot delete the viewer's reaction.
    await login_user(api_client, "+237699400718")

    delete_response = await api_client.delete(
        f"/api/v1/statuses/{status_id}/reaction"
    )

    assert delete_response.status_code == 404

    result = await db_session.execute(
        select(StatusReaction).where(
            StatusReaction.status_id == uuid.UUID(status_id),
            StatusReaction.user_id == uuid.UUID(viewer["id"]),
        )
    )

    reaction = result.scalar_one_or_none()

    assert reaction is not None
    assert reaction.emoji == "😂"
    

async def test_reacting_to_status_notifies_status_owner(
    api_client,
    db_session,
    monkeypatch,
):
    status_id, viewer = await create_mutual_contact_status(
        api_client,
        author_phone="+237699400721",
        author_username="notify_reaction_author",
        viewer_phone="+237699400722",
        viewer_username="notify_reaction_viewer",
    )

    # Retrieve the actual owner of the status.
    result = await db_session.execute(
        select(StatusUpdate.user_id).where(
            StatusUpdate.id == uuid.UUID(status_id)
        )
    )
    owner_id = result.scalar_one()

    broadcast_mock = AsyncMock()

    monkeypatch.setattr(
        "app.api.statuses.broadcast_status_event",
        broadcast_mock,
    )

    response = await api_client.put(
        f"/api/v1/statuses/{status_id}/reaction",
        json={"emoji": "🔥"},
    )

    assert response.status_code == 200

    broadcast_mock.assert_awaited_once()

    kwargs = broadcast_mock.await_args.kwargs
    payload = kwargs["payload"]

    assert kwargs["recipient_id"] == owner_id
    assert payload["event"] == "status.reaction"
    assert payload["status_id"] == status_id
    assert payload["reaction"]["emoji"] == "🔥"
    assert payload["reaction"]["user_id"] == viewer["id"]
    
async def test_status_reaction_is_not_broadcast_when_commit_fails(
    api_client,
    monkeypatch,
):
    status_id, _ = await create_mutual_contact_status(
        api_client,
        author_phone="+237699400731",
        author_username="failed_commit_author",
        viewer_phone="+237699400732",
        viewer_username="failed_commit_viewer",
    )

    broadcast_mock = AsyncMock()

    async def fail_commit(self):
        raise RuntimeError("Database commit failed")

    from sqlalchemy.ext.asyncio import AsyncSession

    monkeypatch.setattr(AsyncSession, "commit", fail_commit)
    monkeypatch.setattr(
        "app.api.statuses.broadcast_status_event",
        broadcast_mock,
    )

    with pytest.raises(
        RuntimeError,
        match="Database commit failed",
    ):
        await api_client.put(
            f"/api/v1/statuses/{status_id}/reaction",
            json={"emoji": "🔥"},
        )

    broadcast_mock.assert_not_awaited()