import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock

from app.models.attachment import Attachment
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
            "attachment_id": str(attachment.id),
            "audience_mode": "contacts",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["media_type"] == "image"
    assert data["download_url"] == expected_url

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
            "attachment_id": str(attachment.id),
            "audience_mode": "contacts",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["media_type"] == "video"
    assert data["download_url"] == expected_url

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
