import uuid

from unittest.mock import AsyncMock

from sqlalchemy import select

import app.api.broadcast_lists as broadcasts_api
from app.models.broadcast_message import BroadcastMessage
from app.models.message import Message

from tests.helpers import login_user, register_and_login, register_user


async def add_contact(api_client, phone_number: str) -> None:
    response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": phone_number},
    )
    assert response.status_code == 201


async def test_broadcast_list_full_lifecycle(api_client):
    await register_and_login(
        api_client,
        "+237699300451",
        "broadcast_api_alice",
    )
    bob = await register_user(
        api_client,
        "+237699300452",
        "broadcast_api_bob",
    )
    carol = await register_user(
        api_client,
        "+237699300453",
        "broadcast_api_carol",
    )

    # Bob is Alice's contact. Carol is not yet.
    await add_contact(api_client, "+237699300452")

    # Create: the name is trimmed, and the non-contact is skipped.
    create_response = await api_client.post(
        "/api/v1/broadcasts",
        json={
            "name": "  Family  ",
            "recipient_ids": [bob["id"], carol["id"]],
        },
    )
    assert create_response.status_code == 201

    created = create_response.json()
    list_id = created["broadcast_list"]["id"]

    assert created["broadcast_list"]["name"] == "Family"
    assert created["added_user_ids"] == [bob["id"]]
    assert created["skipped_user_ids"] == [carol["id"]]

    # The list appears in Alice's lists.
    lists_response = await api_client.get("/api/v1/broadcasts")
    assert lists_response.status_code == 200
    assert [item["id"] for item in lists_response.json()] == [list_id]

    # Detail shows the recipients.
    detail_response = await api_client.get(
        f"/api/v1/broadcasts/{list_id}"
    )
    assert detail_response.status_code == 200
    assert detail_response.json()["recipient_ids"] == [bob["id"]]

    # Rename.
    rename_response = await api_client.patch(
        f"/api/v1/broadcasts/{list_id}",
        json={"name": "Close family"},
    )
    assert rename_response.status_code == 200
    assert rename_response.json()["name"] == "Close family"

    # Carol becomes a contact, so she can now be added.
    await add_contact(api_client, "+237699300453")

    add_response = await api_client.post(
        f"/api/v1/broadcasts/{list_id}/recipients",
        json={"recipient_ids": [bob["id"], carol["id"]]},
    )
    assert add_response.status_code == 200
    assert add_response.json()["added_user_ids"] == [carol["id"]]
    assert add_response.json()["skipped_user_ids"] == [bob["id"]]

    # Remove Bob.
    remove_response = await api_client.post(
        f"/api/v1/broadcasts/{list_id}/recipients/remove",
        json={"recipient_ids": [bob["id"]]},
    )
    assert remove_response.status_code == 200
    assert remove_response.json()["removed_user_ids"] == [bob["id"]]

    detail_response = await api_client.get(
        f"/api/v1/broadcasts/{list_id}"
    )
    assert detail_response.json()["recipient_ids"] == [carol["id"]]

    # Delete.
    delete_response = await api_client.delete(
        f"/api/v1/broadcasts/{list_id}"
    )
    assert delete_response.status_code == 204

    missing_response = await api_client.get(
        f"/api/v1/broadcasts/{list_id}"
    )
    assert missing_response.status_code == 404

    lists_response = await api_client.get("/api/v1/broadcasts")
    assert lists_response.json() == []


async def test_other_users_cannot_access_someone_elses_broadcast_list(
    api_client,
):
    await register_and_login(
        api_client,
        "+237699300454",
        "broadcast_api_owner",
    )
    bob = await register_user(
        api_client,
        "+237699300455",
        "broadcast_api_intruder",
    )

    await add_contact(api_client, "+237699300455")

    create_response = await api_client.post(
        "/api/v1/broadcasts",
        json={"name": "Private", "recipient_ids": [bob["id"]]},
    )
    assert create_response.status_code == 201

    list_id = create_response.json()["broadcast_list"]["id"]

    # Bob logs in. Every operation on Alice's list is a 404.
    await login_user(api_client, "+237699300455")

    assert (
        await api_client.get(f"/api/v1/broadcasts/{list_id}")
    ).status_code == 404

    assert (
        await api_client.patch(
            f"/api/v1/broadcasts/{list_id}",
            json={"name": "Hacked"},
        )
    ).status_code == 404

    assert (
        await api_client.post(
            f"/api/v1/broadcasts/{list_id}/recipients",
            json={"recipient_ids": [bob["id"]]},
        )
    ).status_code == 404

    assert (
        await api_client.post(
            f"/api/v1/broadcasts/{list_id}/recipients/remove",
            json={"recipient_ids": [bob["id"]]},
        )
    ).status_code == 404

    assert (
        await api_client.delete(f"/api/v1/broadcasts/{list_id}")
    ).status_code == 404

    # A random id gives the same answer, so ids cannot be probed.
    assert (
        await api_client.get(f"/api/v1/broadcasts/{uuid.uuid4()}")
    ).status_code == 404

    # Bob sees none of Alice's lists.
    bob_lists = await api_client.get("/api/v1/broadcasts")
    assert bob_lists.status_code == 200
    assert bob_lists.json() == []

    # Alice's list is untouched.
    await login_user(api_client, "+237699300454")

    detail = await api_client.get(f"/api/v1/broadcasts/{list_id}")
    assert detail.status_code == 200
    assert detail.json()["name"] == "Private"
    assert detail.json()["recipient_ids"] == [bob["id"]]


async def test_broadcast_list_validation_errors(api_client):
    await register_and_login(
        api_client,
        "+237699300456",
        "broadcast_api_validation",
    )

    # An empty name and a whitespace-only name are both rejected.
    for bad_name in ("", "   "):
        response = await api_client.post(
            "/api/v1/broadcasts",
            json={"name": bad_name, "recipient_ids": []},
        )
        assert response.status_code == 422

    # Nothing was created.
    lists_response = await api_client.get("/api/v1/broadcasts")
    assert lists_response.json() == []

    # A list can be created with no recipients.
    create_response = await api_client.post(
        "/api/v1/broadcasts",
        json={"name": "Empty for now"},
    )
    assert create_response.status_code == 201
    assert create_response.json()["added_user_ids"] == []

    list_id = create_response.json()["broadcast_list"]["id"]

    # Adding or removing with an empty recipient list is rejected.
    for path in ("recipients", "recipients/remove"):
        response = await api_client.post(
            f"/api/v1/broadcasts/{list_id}/{path}",
            json={"recipient_ids": []},
        )
        assert response.status_code == 422

    # Renaming to a whitespace-only name is rejected.
    rename_response = await api_client.patch(
        f"/api/v1/broadcasts/{list_id}",
        json={"name": "   "},
    )
    assert rename_response.status_code == 422


async def test_broadcast_message_api_delivers_to_each_recipient(
    api_client,
    db_session,
    monkeypatch,
):
    conversation_mock = AsyncMock()
    inbox_mock = AsyncMock()

    monkeypatch.setattr(
        broadcasts_api,
        "broadcast_conversation_event",
        conversation_mock,
    )
    monkeypatch.setattr(
        broadcasts_api,
        "broadcast_inbox_event",
        inbox_mock,
    )

    # Alice registers and becomes authenticated.
    alice = await register_and_login(
        api_client,
        "+237699300461",
        "broadcast_send_alice",
    )

    # Bob and Carol register.
    bob = await register_user(
        api_client,
        "+237699300462",
        "broadcast_send_bob",
    )
    carol = await register_user(
        api_client,
        "+237699300463",
        "broadcast_send_carol",
    )

    # Alice adds both users as contacts.
    await add_contact(api_client, "+237699300462")
    await add_contact(api_client, "+237699300463")

    # Alice creates a broadcast list containing Bob and Carol.
    create_response = await api_client.post(
        "/api/v1/broadcasts",
        json={
            "name": "Family",
            "recipient_ids": [bob["id"], carol["id"]],
        },
    )

    assert create_response.status_code == 201

    list_id = create_response.json()["broadcast_list"]["id"]

    # Alice sends a broadcast message.
    response = await api_client.post(
        f"/api/v1/broadcasts/{list_id}/messages",
        json={"content": "Hello everyone!"},
    )

    assert response.status_code == 201

    result = response.json()

    # Verify the API response.
    assert result["broadcast_list_id"] == list_id
    assert result["delivered_count"] == 2
    assert result["skipped_user_ids"] == []
    assert len(result["deliveries"]) == 2
    assert result["send_id"] is not None

    deliveries = result["deliveries"]

    recipient_ids = {
        delivery["recipient_id"] for delivery in deliveries
    }

    assert recipient_ids == {bob["id"], carol["id"]}

    # Each recipient gets a different private message.
    messages = [delivery["message"] for delivery in deliveries]

    assert len({message["id"] for message in messages}) == 2
    assert len({message["conversation_id"] for message in messages}) == 2

    for message in messages:
        assert message["sender_id"] == alice["id"]
        assert message["content"] == "Hello everyone!"

    # Verify that both messages were persisted.
    saved_messages = (
        await db_session.scalars(
            select(Message).where(
                Message.id.in_(
                    [uuid.UUID(message["id"]) for message in messages]
                )
            )
        )
    ).all()

    assert len(saved_messages) == 2

    # Verify that both deliveries belong to the same broadcast send.
    delivery_records = (
        await db_session.scalars(
            select(BroadcastMessage).where(
                BroadcastMessage.broadcast_list_id
                == uuid.UUID(list_id)
            )
        )
    ).all()

    assert len(delivery_records) == 2
    assert {
        str(record.send_id) for record in delivery_records
    } == {result["send_id"]}

    # Each recipient's conversation gets its own WebSocket events.
    assert conversation_mock.await_count == 2
    assert inbox_mock.await_count == 2

    for call in conversation_mock.await_args_list:
        kwargs = call.kwargs

        assert kwargs["exclude_user_id"] == uuid.UUID(alice["id"])
        assert kwargs["payload"]["event"] == "message.created"

    for call in inbox_mock.await_args_list:
        kwargs = call.kwargs

        assert kwargs["exclude_user_id"] == uuid.UUID(alice["id"])
        assert kwargs["payload"]["event"] == "inbox.message.created"


async def test_broadcast_api_skips_removed_contact_but_delivers_to_others(
    api_client,
    db_session,
    monkeypatch,
):
    conversation_mock = AsyncMock()
    inbox_mock = AsyncMock()

    monkeypatch.setattr(
        broadcasts_api,
        "broadcast_conversation_event",
        conversation_mock,
    )
    monkeypatch.setattr(
        broadcasts_api,
        "broadcast_inbox_event",
        inbox_mock,
    )

    # Alice registers and becomes authenticated.
    alice = await register_and_login(
        api_client,
        "+237699300471",
        "broadcast_partial_alice",
    )

    # Bob and Carol register.
    bob = await register_user(
        api_client,
        "+237699300472",
        "broadcast_partial_bob",
    )
    carol = await register_user(
        api_client,
        "+237699300473",
        "broadcast_partial_carol",
    )

    # Alice adds both recipients.
    await add_contact(api_client, "+237699300472")
    await add_contact(api_client, "+237699300473")

    # Alice creates a list containing both.
    create_response = await api_client.post(
        "/api/v1/broadcasts",
        json={
            "name": "Family",
            "recipient_ids": [bob["id"], carol["id"]],
        },
    )
    assert create_response.status_code == 201

    list_id = create_response.json()["broadcast_list"]["id"]

    # Retrieve Alice's contact records.
    contacts_response = await api_client.get("/api/v1/contacts")
    assert contacts_response.status_code == 200

    bob_contact = next(
        contact
        for contact in contacts_response.json()
        if contact["contact_user_id"] == bob["id"]
    )

    # Alice removes Bob as a contact.
    remove_response = await api_client.delete(
        f"/api/v1/contacts/{bob_contact['id']}"
    )
    assert remove_response.status_code == 204

    # Alice sends the broadcast.
    response = await api_client.post(
        f"/api/v1/broadcasts/{list_id}/messages",
        json={"content": "Hello family!"},
    )

    assert response.status_code == 201

    result = response.json()

    # Bob is skipped, but Carol still receives the message.
    assert result["delivered_count"] == 1
    assert result["skipped_user_ids"] == [bob["id"]]

    assert len(result["deliveries"]) == 1

    delivery = result["deliveries"][0]

    assert delivery["recipient_id"] == carol["id"]
    assert delivery["message"]["sender_id"] == alice["id"]
    assert delivery["message"]["content"] == "Hello family!"

    # Only one recipient gets WebSocket notifications.
    conversation_mock.assert_awaited_once()
    inbox_mock.assert_awaited_once()

    assert (
        conversation_mock.await_args.kwargs["exclude_user_id"]
        == uuid.UUID(alice["id"])
    )
    assert (
        inbox_mock.await_args.kwargs["exclude_user_id"]
        == uuid.UUID(alice["id"])
    )


async def test_other_users_cannot_send_broadcast_messages(api_client):
    await register_and_login(
        api_client,
        "+237699300481",
        "broadcast_security_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300482",
        "broadcast_security_bob",
    )

    await add_contact(api_client, "+237699300482")

    create_response = await api_client.post(
        "/api/v1/broadcasts",
        json={
            "name": "Private",
            "recipient_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    list_id = create_response.json()["broadcast_list"]["id"]

    # Bob logs in and attempts to send using Alice's list.
    await login_user(api_client, "+237699300482")

    response = await api_client.post(
        f"/api/v1/broadcasts/{list_id}/messages",
        json={"content": "Unauthorized message"},
    )

    assert response.status_code == 404


async def test_cannot_send_broadcast_to_empty_list(api_client):
    await register_and_login(
        api_client,
        "+237699300483",
        "broadcast_empty_alice",
    )

    create_response = await api_client.post(
        "/api/v1/broadcasts",
        json={"name": "Empty list", "recipient_ids": []},
    )
    assert create_response.status_code == 201

    list_id = create_response.json()["broadcast_list"]["id"]

    response = await api_client.post(
        f"/api/v1/broadcasts/{list_id}/messages",
        json={"content": "Hello!"},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == (
        "Add at least one recipient before sending."
    )


async def test_broadcast_api_rejects_invalid_message_content(api_client):
    await register_and_login(
        api_client,
        "+237699300484",
        "broadcast_invalid_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300485",
        "broadcast_invalid_bob",
    )

    await add_contact(api_client, "+237699300485")

    create_response = await api_client.post(
        "/api/v1/broadcasts",
        json={
            "name": "Family",
            "recipient_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    list_id = create_response.json()["broadcast_list"]["id"]

    for content in ("", "   "):
        response = await api_client.post(
            f"/api/v1/broadcasts/{list_id}/messages",
            json={"content": content},
        )

        assert response.status_code == 422


async def test_broadcast_messages_remain_saved_when_websocket_notifications_fail(
    api_client,
    db_session,
    monkeypatch,
):
    conversation_mock = AsyncMock(
        side_effect=RuntimeError("Conversation WebSocket unavailable")
    )
    inbox_mock = AsyncMock(
        side_effect=RuntimeError("Inbox WebSocket unavailable")
    )

    monkeypatch.setattr(
        broadcasts_api,
        "broadcast_conversation_event",
        conversation_mock,
    )
    monkeypatch.setattr(
        broadcasts_api,
        "broadcast_inbox_event",
        inbox_mock,
    )

    alice = await register_and_login(
        api_client,
        "+237699300491",
        "broadcast_ws_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300492",
        "broadcast_ws_bob",
    )

    await add_contact(api_client, "+237699300492")

    create_response = await api_client.post(
        "/api/v1/broadcasts",
        json={
            "name": "Family",
            "recipient_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    list_id = create_response.json()["broadcast_list"]["id"]

    response = await api_client.post(
        f"/api/v1/broadcasts/{list_id}/messages",
        json={"content": "This message must be saved!"},
    )

    assert response.status_code == 201

    result = response.json()

    assert result["delivered_count"] == 1
    assert result["deliveries"][0]["message"]["content"] == (
        "This message must be saved!"
    )

    # Both WebSocket notifications were attempted.
    conversation_mock.assert_awaited_once()
    inbox_mock.assert_awaited_once()

    # The database message still exists despite notification failures.
    message_id = uuid.UUID(
        result["deliveries"][0]["message"]["id"]
    )

    saved_message = await db_session.scalar(
        select(Message).where(Message.id == message_id)
    )

    assert saved_message is not None
    assert saved_message.content == "This message must be saved!"
    assert saved_message.sender_id == uuid.UUID(alice["id"])
