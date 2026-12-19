import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

from sqlalchemy import select

import app.api.messages as messages_api
from app.models.conversation import Conversation
from app.models.conversation_member import ConversationMember
from app.models.message import Message
from app.models.message_receipt import MessageReceipt

from app.models.attachment import Attachment
from app.models.message_attachment import MessageAttachment
from app.models.user import User



async def create_test_attachment(
    db_session,
    *,
    owner_id: uuid.UUID,
    status: str = "ready",
    file_name: str = "photo.jpg",
) -> Attachment:
    attachment = Attachment(
        uploaded_by_user_id=owner_id,
        storage_provider="supabase",
        bucket="nextext-media",
        storage_key=f"test/{uuid.uuid4()}.jpg",
        file_name=file_name,
        mime_type="image/jpeg",
        media_type="image",
        size_bytes=1024,
        status=status,
    )

    db_session.add(attachment)
    await db_session.flush()

    return attachment

async def register_user(api_client, phone_number: str, username: str):
    otp_response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={"phone_number": phone_number, "purpose": "registration"},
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

    return register_response.json()


async def login_user(api_client, phone_number: str):
    otp_response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={"phone_number": phone_number, "purpose": "login"},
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

    login_response = await api_client.post(
        "/api/v1/auth/login",
        json={"verification_id": otp_data["verification_id"]},
    )
    assert login_response.status_code == 200


async def create_test_attachment(
    db_session,
    *,
    owner_id: uuid.UUID,
    status: str = "ready",
    file_name: str = "photo.jpg",
) -> Attachment:
    attachment = Attachment(
        uploaded_by_user_id=owner_id,
        storage_provider="supabase",
        bucket="nextext-media",
        storage_key=f"test/{uuid.uuid4()}.jpg",
        file_name=file_name,
        mime_type="image/jpeg",
        media_type="image",
        size_bytes=1024,
        status=status,
    )

    db_session.add(attachment)
    await db_session.flush()

    return attachment


async def create_test_direct_conversation(
    api_client,
    db_session,
    *,
    alice_phone: str,
    bob_phone: str,
    alice_username: str,
    bob_username: str,
):
    alice_data = await register_and_login(
        api_client,
        alice_phone,
        alice_username,
    )

    bob_data = await register_user(
        api_client,
        bob_phone,
        bob_username,
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": bob_phone},
    )
    assert contact_response.status_code == 201

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob_data["id"]},
    )
    assert conversation_response.status_code == 200

    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )
    bob = await db_session.get(
        User,
        uuid.UUID(bob_data["id"]),
    )

    assert alice is not None
    assert bob is not None

    return (
        alice,
        bob,
        conversation_response.json()["id"],
    )


async def register_and_login(api_client, phone_number: str, username: str):
    user = await register_user(api_client, phone_number, username)
    await login_user(api_client, phone_number)
    return user

async def test_user_can_send_message(api_client, db_session, monkeypatch):
    broadcast_mock = AsyncMock()

    monkeypatch.setattr(
        messages_api,
        "broadcast_conversation_event",
        broadcast_mock,
    )
    alice = await register_and_login(
        api_client,
        "+237699300001",
        "message_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300002",
        "message_bob",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300002"},
    )

    assert contact_response.status_code == 201

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )

    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Hey Bob! How are you?"},
    )

    assert response.status_code == 201

    message_data = response.json()

    assert message_data["id"] is not None
    assert message_data["conversation_id"] == conversation_id
    assert message_data["sender_id"] == alice["id"]
    assert message_data["content"] == "Hey Bob! How are you?"
    assert message_data["created_at"] is not None
    assert message_data["updated_at"] is not None
    assert message_data["deleted_at"] is None

    saved_message = await db_session.scalar(
        select(Message).where(
            Message.id == uuid.UUID(message_data["id"])
        )
    )

    assert saved_message is not None
    assert saved_message.content == "Hey Bob! How are you?"
    assert str(saved_message.sender_id) == alice["id"]
    
    broadcast_mock.assert_awaited_once()

    broadcast_kwargs = broadcast_mock.await_args.kwargs

    assert broadcast_kwargs["conversation_id"] == uuid.UUID(conversation_id)
    assert broadcast_kwargs["exclude_user_id"] == uuid.UUID(alice["id"])

    payload = broadcast_kwargs["payload"]

    assert payload["event"] == "message.created"
    assert payload["conversation_id"] == conversation_id
    assert payload["message"]["id"] == message_data["id"]
    assert payload["message"]["content"] == "Hey Bob! How are you?"


async def test_blocked_user_cannot_send_message(
    api_client,
    db_session,
    monkeypatch,
):
    broadcast_mock = AsyncMock()

    monkeypatch.setattr(
        messages_api,
        "broadcast_conversation_event",
        broadcast_mock,
    )

    # Alice registers and becomes authenticated.
    alice = await register_and_login(
        api_client,
        "+237699300011",
        "blocked_alice",
    )

    # Bob registers.
    bob = await register_user(
        api_client,
        "+237699300012",
        "blocked_bob",
    )

    # Alice adds Bob as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300012"},
    )
    assert contact_response.status_code == 201

    # Alice creates their direct conversation.
    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    # Alice blocks Bob.
    block_response = await api_client.post(
        "/api/v1/blocks",
        json={"blocked_user_id": bob["id"]},
    )
    assert block_response.status_code == 201

    # Bob logs in and attempts to send a message.
    await login_user(api_client, "+237699300012")

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Hey Alice!"},
    )

    assert response.status_code == 403
    assert "blocked" in response.json()["detail"].lower()

    # The rejected message must not be broadcast.
    broadcast_mock.assert_not_awaited()

    # No message should have been persisted.
    saved_message = await db_session.scalar(
        select(Message).where(
            Message.conversation_id == uuid.UUID(conversation_id),
        )
    )

    assert saved_message is None


async def test_message_succeeds_when_broadcast_fails(
    api_client,
    db_session,
    monkeypatch,
):
    alice = await register_and_login(
        api_client,
        "+237699300011",
        "message_failure_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300012",
        "message_failure_bob",
    )

    await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300012"},
    )

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )

    conversation_id = conversation_response.json()["id"]

    broadcast_mock = AsyncMock(
        side_effect=RuntimeError("WebSocket unavailable")
    )

    monkeypatch.setattr(
        messages_api,
        "broadcast_conversation_event",
        broadcast_mock,
    )

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "This message must survive."},
    )

    assert response.status_code == 201
    broadcast_mock.assert_awaited_once()

    message_id = uuid.UUID(response.json()["id"])

    saved_message = await db_session.scalar(
        select(Message).where(Message.id == message_id)
    )

    assert saved_message is not None
    assert saved_message.content == "This message must survive."
    assert str(saved_message.sender_id) == alice["id"]

async def test_unauthenticated_user_cannot_send_message(api_client):
    response = await api_client.post(
        f"/api/v1/conversations/{uuid.uuid4()}/messages",
        json={"content": "I should not be able to send this."},
    )

    assert response.status_code == 401
    
async def test_non_member_cannot_send_message(api_client):
    # 1. Alice creates a conversation with Bob.
    
    await register_and_login(
        api_client,
        "+237699300011",
        "message_alice2",
    )

    bob = await register_user(
        api_client,
        "+237699300012",
        "message_bob2",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300012"},
    )

    assert contact_response.status_code == 201

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )

    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    # 2. Charlie registers and logs in.
    await register_and_login(
        api_client,
        "+237699300013",
        "message_charlie",
    )

    # 3. Charlie tries to send a message to Alice and Bob's conversation.
    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "I am not a member of this conversation."},
    )

    assert response.status_code == 404
    
async def test_former_member_can_send_message_and_rejoin_conversation(
    api_client,
):
    # 1. Alice creates a conversation with Bob.
    await register_and_login(
        api_client,
        "+237699300021",
        "message_alice3",
    )

    bob = await register_user(
        api_client,
        "+237699300022",
        "message_bob3",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300022"},
    )

    assert contact_response.status_code == 201

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )

    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    # 2. Alice deletes the conversation from her account.
    delete_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}"
    )

    assert delete_response.status_code == 204

    # 3. Alice sends a new message after leaving.
    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "I'm back!"},
    )

    # Sending should succeed and restore both direct memberships.
    assert response.status_code == 201
    assert response.json()["content"] == "I'm back!"
    
async def test_message_with_only_whitespace_is_rejected(
    api_client,
    db_session,
):
    # 1. Authenticate Alice.
    await register_and_login(
        api_client,
        "+237699300031",
        "message_alice4",
    )

    # 2. Register Bob.
    bob = await register_user(
        api_client,
        "+237699300032",
        "message_bob4",
    )

    # 3. Alice adds Bob as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300032"},
    )

    assert contact_response.status_code == 201

    # 4. Create their conversation.
    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )

    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    # 5. Try sending whitespace instead of a real message.
    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "     "},
    )

    assert response.status_code == 422

    # 6. Confirm no message was saved.
    saved_message = await db_session.scalar(
        select(Message).where(
            Message.conversation_id == uuid.UUID(conversation_id)
        )
    )

    assert saved_message is None
    
async def create_message_conversation(
    api_client,
    *,
    alice_phone: str,
    bob_phone: str,
    alice_username: str,
    bob_username: str,
):
    alice = await register_and_login(
        api_client,
        alice_phone,
        alice_username,
    )

    bob = await register_user(
        api_client,
        bob_phone,
        bob_username,
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": bob_phone},
    )
    assert contact_response.status_code == 201

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    return alice, conversation_response.json()["id"]


async def test_user_can_send_reply_to_message(api_client):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300401",
        bob_phone="+237699300402",
        alice_username="reply_api_alice",
        bob_username="reply_api_bob",
    )

    # Alice sends the original message.
    original_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Are you coming to the meeting?"},
    )

    assert original_response.status_code == 201
    original_message = original_response.json()

    # Alice replies to the original message.
    reply_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={
            "content": "Yes, I'll be there.",
            "reply_to_message_id": original_message["id"],
        },
    )

    assert reply_response.status_code == 201

    reply = reply_response.json()

    # Verify the reply references the original message.
    assert reply["reply_to_message_id"] == original_message["id"]

    # Verify the original message preview is included.
    assert reply["reply_to_message"] is not None
    assert reply["reply_to_message"]["id"] == original_message["id"]
    assert (
        reply["reply_to_message"]["content"]
        == "Are you coming to the meeting?"
    )
    assert reply["reply_to_message"]["deleted_at"] is None


async def test_user_cannot_reply_to_message_in_another_conversation(
    api_client,
):
    _alice, first_conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300411",
        bob_phone="+237699300412",
        alice_username="cross_reply_api_alice",
        bob_username="cross_reply_api_bob",
    )

    # Create a second conversation between Alice and Charlie.
    charlie = await register_user(
        api_client,
        "+237699300413",
        "cross_reply_api_charlie",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300413"},
    )
    assert contact_response.status_code == 201

    second_conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": charlie["id"]},
    )
    assert second_conversation_response.status_code == 200

    second_conversation_id = second_conversation_response.json()["id"]

    # Create the original message in Alice and Bob's conversation.
    original_response = await api_client.post(
        f"/api/v1/conversations/{first_conversation_id}/messages",
        json={"content": "This belongs to the first conversation."},
    )
    assert original_response.status_code == 201

    original_message_id = original_response.json()["id"]

    # Try replying to it from Alice and Charlie's conversation.
    reply_response = await api_client.post(
        f"/api/v1/conversations/{second_conversation_id}/messages",
        json={
            "content": "Trying to reply across conversations.",
            "reply_to_message_id": original_message_id,
        },
    )

    assert reply_response.status_code == 404


async def test_user_cannot_reply_to_deleted_message(api_client):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300421",
        bob_phone="+237699300422",
        alice_username="deleted_reply_api_alice",
        bob_username="deleted_reply_api_bob",
    )

    # Alice sends the original message.
    original_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "This message will be deleted."},
    )
    assert original_response.status_code == 201

    original_message_id = original_response.json()["id"]

    # Alice deletes the original message.
    delete_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/messages/{original_message_id}"
    )
    assert delete_response.status_code == 204

    # Alice attempts to reply to the deleted message.
    reply_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={
            "content": "Trying to reply to a deleted message.",
            "reply_to_message_id": original_message_id,
        },
    )

    assert reply_response.status_code == 404


async def test_reply_preview_hides_deleted_original_content(api_client):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300431",
        bob_phone="+237699300432",
        alice_username="redacted_reply_api_alice",
        bob_username="redacted_reply_api_bob",
    )

    # Alice sends the original message.
    original_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "This content must eventually be hidden."},
    )
    assert original_response.status_code == 201

    original_message_id = original_response.json()["id"]

    # Alice replies to the original message.
    reply_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={
            "content": "This reply should remain visible.",
            "reply_to_message_id": original_message_id,
        },
    )
    assert reply_response.status_code == 201

    reply_id = reply_response.json()["id"]

    # Alice deletes the original message.
    delete_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/messages/{original_message_id}"
    )
    assert delete_response.status_code == 204

    # Retrieve conversation history.
    history_response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages"
    )
    assert history_response.status_code == 200

    messages = history_response.json()["messages"]

    # The deleted original should not appear as a regular message.
    assert all(message["id"] != original_message_id for message in messages)

    # The reply should remain visible.
    stored_reply = next(
        message for message in messages if message["id"] == reply_id
    )

    assert stored_reply["content"] == "This reply should remain visible."

    # Its nested original-message preview must be redacted.
    assert stored_reply["reply_to_message"] is not None
    assert stored_reply["reply_to_message"]["id"] == original_message_id
    assert stored_reply["reply_to_message"]["deleted_at"] is not None
    assert stored_reply["reply_to_message"]["content"] is None


async def test_user_can_retrieve_message_history(
    api_client,
    db_session,
):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300101",
        bob_phone="+237699300102",
        alice_username="history_api_alice",
        bob_username="history_api_bob",
    )

    sent_messages = []

    for number in range(1, 4):
        response = await api_client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            json={"content": f"Message {number}"},
        )
        assert response.status_code == 201
        sent_messages.append(response.json())

        # Give each message a distinct timestamp for deterministic ordering.
        message = await db_session.get(
            Message,
            uuid.UUID(response.json()["id"]),
        )
        assert message is not None

        message.created_at = datetime(
            2026, 12, 5, 10, 30, number, tzinfo=UTC
        )
        await db_session.flush()
    
        # Alice reacts to the first message.
    reaction_response = await api_client.put(
        (
            f"/api/v1/conversations/{conversation_id}"
            f"/messages/{sent_messages[0]['id']}/reaction"
        ),
        json={"emoji": "❤️"},
    )

    assert reaction_response.status_code == 200

    response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages"
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data["messages"]) == 3
    assert [
        message["content"] for message in data["messages"]
    ] == [
        "Message 1",
        "Message 2",
        "Message 3",
    ]

    assert data["has_more"] is False
    assert data["next_cursor"] is None
    
        # First message includes its reaction.
    assert len(data["messages"][0]["reactions"]) == 1
    assert data["messages"][0]["reactions"][0]["emoji"] == "❤️"

    # Other messages have no reactions.
    assert data["messages"][1]["reactions"] == []
    assert data["messages"][2]["reactions"] == []


async def test_message_history_pagination(
    api_client,
    db_session,
):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300111",
        bob_phone="+237699300112",
        alice_username="history_page_alice",
        bob_username="history_page_bob",
    )

    created_messages = []

    for number in range(1, 6):
        response = await api_client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            json={"content": f"Message {number}"},
        )
        assert response.status_code == 201

        message_data = response.json()
        created_messages.append(message_data)

        message = await db_session.get(
            Message,
            uuid.UUID(message_data["id"]),
        )
        assert message is not None

        message.created_at = datetime(
            2026, 12, 5, 10, 30, number, tzinfo=UTC
        )
        await db_session.flush()

    # First page: newest two messages.
    first_response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages",
        params={"limit": 2},
    )

    assert first_response.status_code == 200

    first_page = first_response.json()

    assert [
        message["id"] for message in first_page["messages"]
    ] == [
        created_messages[3]["id"],
        created_messages[4]["id"],
    ]

    assert first_page["has_more"] is True
    assert first_page["next_cursor"] is not None

    # Second page: next two older messages.
    second_response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages",
        params={
            "limit": 2,
            "cursor": first_page["next_cursor"],
        },
    )

    assert second_response.status_code == 200

    second_page = second_response.json()

    assert [
        message["id"] for message in second_page["messages"]
    ] == [
        created_messages[1]["id"],
        created_messages[2]["id"],
    ]

    assert second_page["has_more"] is True
    assert second_page["next_cursor"] is not None

    # Third page: final remaining message.
    third_response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages",
        params={
            "limit": 2,
            "cursor": second_page["next_cursor"],
        },
    )

    assert third_response.status_code == 200

    third_page = third_response.json()

    assert [
        message["id"] for message in third_page["messages"]
    ] == [
        created_messages[0]["id"],
    ]

    assert third_page["has_more"] is False
    assert third_page["next_cursor"] is None


async def test_unauthenticated_user_cannot_retrieve_message_history(
    api_client,
):
    response = await api_client.get(
        f"/api/v1/conversations/{uuid.uuid4()}/messages"
    )

    assert response.status_code == 401


async def test_non_member_cannot_retrieve_message_history(
    api_client,
):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300121",
        bob_phone="+237699300122",
        alice_username="history_nonmember_alice",
        bob_username="history_nonmember_bob",
    )

    # Charlie logs in and attempts to access their conversation.
    await register_and_login(
        api_client,
        "+237699300123",
        "history_nonmember_charlie",
    )

    response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages"
    )

    assert response.status_code == 404


async def test_former_member_cannot_retrieve_message_history(
    api_client,
):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300131",
        bob_phone="+237699300132",
        alice_username="history_former_alice",
        bob_username="history_former_bob",
    )

    # Alice leaves the conversation.
    delete_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}"
    )

    assert delete_response.status_code == 204

    # Alice tries to retrieve its messages.
    response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages"
    )

    assert response.status_code == 404


async def test_invalid_message_history_cursor_is_rejected(
    api_client,
):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300141",
        bob_phone="+237699300142",
        alice_username="history_cursor_alice",
        bob_username="history_cursor_bob",
    )

    response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages",
        params={"cursor": "not-a-valid-cursor"},
    )

    assert response.status_code == 400


async def test_invalid_message_history_limit_is_rejected(
    api_client,
):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300151",
        bob_phone="+237699300152",
        alice_username="history_limit_alice",
        bob_username="history_limit_bob",
    )

    # Limit cannot be zero.
    zero_response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages",
        params={"limit": 0},
    )

    assert zero_response.status_code == 422

    # Limit cannot exceed 100.
    excessive_response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages",
        params={"limit": 101},
    )

    assert excessive_response.status_code == 422


async def test_user_can_edit_own_message(api_client, db_session):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300201",
        bob_phone="+237699300202",
        alice_username="edit_alice",
        bob_username="edit_bob",
    )

    # Alice sends the original message.
    send_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Original message"},
    )
    assert send_response.status_code == 201

    message_id = send_response.json()["id"]

    # Alice edits her message.
    edit_response = await api_client.patch(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}",
        json={"content": "Corrected message"},
    )

    assert edit_response.status_code == 200

    edited_message = edit_response.json()

    assert edited_message["id"] == message_id
    assert edited_message["content"] == "Corrected message"
    assert edited_message["updated_at"] is not None

    # Confirm the change was persisted.
    saved_message = await db_session.get(
        Message,
        uuid.UUID(message_id),
    )

    assert saved_message is not None
    assert saved_message.content == "Corrected message"


async def test_user_cannot_edit_another_users_message(api_client):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300211",
        bob_phone="+237699300212",
        alice_username="edit_owner_alice",
        bob_username="edit_owner_bob",
    )

    send_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Alice's original message"},
    )
    assert send_response.status_code == 201

    message_id = send_response.json()["id"]

    # Switch authentication to Bob.
    await login_user(api_client, "+237699300212")

    response = await api_client.patch(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}",
        json={"content": "Bob is trying to change this"},
    )

    assert response.status_code == 403


async def test_unauthenticated_user_cannot_edit_message(api_client):
    response = await api_client.patch(
        f"/api/v1/conversations/{uuid.uuid4()}/messages/{uuid.uuid4()}",
        json={"content": "Unauthorized edit"},
    )

    assert response.status_code == 401


async def test_non_member_cannot_edit_message(api_client):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300221",
        bob_phone="+237699300222",
        alice_username="edit_nonmember_alice",
        bob_username="edit_nonmember_bob",
    )

    send_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Private conversation message"},
    )
    assert send_response.status_code == 201

    message_id = send_response.json()["id"]

    # Charlie registers and logs in.
    await register_and_login(
        api_client,
        "+237699300223",
        "edit_nonmember_charlie",
    )

    response = await api_client.patch(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}",
        json={"content": "Unauthorized edit"},
    )

    assert response.status_code == 404


async def test_former_member_cannot_edit_message(api_client):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300231",
        bob_phone="+237699300232",
        alice_username="edit_former_alice",
        bob_username="edit_former_bob",
    )

    send_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Message before leaving"},
    )
    assert send_response.status_code == 201

    message_id = send_response.json()["id"]

    # Alice leaves the conversation.
    delete_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}"
    )
    assert delete_response.status_code == 204

    response = await api_client.patch(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}",
        json={"content": "Trying to edit after leaving"},
    )

    assert response.status_code == 404


async def test_deleted_message_cannot_be_edited(
    api_client,
    db_session,
):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300241",
        bob_phone="+237699300242",
        alice_username="edit_deleted_alice",
        bob_username="edit_deleted_bob",
    )

    send_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Message to be deleted"},
    )
    assert send_response.status_code == 201

    message_id = send_response.json()["id"]

    # Simulate a previously deleted message.
    message = await db_session.get(
        Message,
        uuid.UUID(message_id),
    )
    assert message is not None

    message.deleted_at = datetime.now(UTC)
    await db_session.flush()

    response = await api_client.patch(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}",
        json={"content": "Trying to edit a deleted message"},
    )

    assert response.status_code == 404


async def test_message_cannot_be_edited_through_wrong_conversation(
    api_client,
):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300251",
        bob_phone="+237699300252",
        alice_username="edit_wrong_alice",
        bob_username="edit_wrong_bob",
    )

    send_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Original message"},
    )
    assert send_response.status_code == 201

    message_id = send_response.json()["id"]

    response = await api_client.patch(
        f"/api/v1/conversations/{uuid.uuid4()}/messages/{message_id}",
        json={"content": "Wrong conversation edit"},
    )

    assert response.status_code == 404


async def test_nonexistent_message_cannot_be_edited(api_client):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300261",
        bob_phone="+237699300262",
        alice_username="edit_missing_alice",
        bob_username="edit_missing_bob",
    )

    response = await api_client.patch(
        f"/api/v1/conversations/{conversation_id}/messages/{uuid.uuid4()}",
        json={"content": "This message does not exist"},
    )

    assert response.status_code == 404


async def test_empty_message_edit_is_rejected(api_client):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300271",
        bob_phone="+237699300272",
        alice_username="edit_empty_alice",
        bob_username="edit_empty_bob",
    )

    send_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Original message"},
    )
    assert send_response.status_code == 201

    message_id = send_response.json()["id"]

    response = await api_client.patch(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}",
        json={"content": "     "},
    )

    assert response.status_code == 422


async def test_user_can_delete_own_message(api_client, db_session):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300301",
        bob_phone="+237699300302",
        alice_username="delete_api_alice",
        bob_username="delete_api_bob",
    )

    send_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Message to delete"},
    )

    assert send_response.status_code == 201
    message_id = send_response.json()["id"]

    delete_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}"
    )

    assert delete_response.status_code == 204

    stored_message = await db_session.get(
        Message,
        uuid.UUID(message_id),
    )

    assert stored_message is not None
    assert stored_message.deleted_at is not None


async def test_unauthenticated_user_cannot_delete_message(api_client):
    response = await api_client.delete(
        f"/api/v1/conversations/{uuid.uuid4()}/messages/{uuid.uuid4()}"
    )

    assert response.status_code == 401


async def test_nonexistent_message_cannot_be_deleted(api_client):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300311",
        bob_phone="+237699300312",
        alice_username="missing_delete_alice",
        bob_username="missing_delete_bob",
    )

    response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/messages/{uuid.uuid4()}"
    )

    assert response.status_code == 404


async def test_message_cannot_be_deleted_through_wrong_conversation(
    api_client,
):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300321",
        bob_phone="+237699300322",
        alice_username="wrong_delete_alice",
        bob_username="wrong_delete_bob",
    )

    send_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Original conversation"},
    )

    message_id = send_response.json()["id"]

    response = await api_client.delete(
        f"/api/v1/conversations/{uuid.uuid4()}/messages/{message_id}"
    )

    assert response.status_code == 404


async def test_deleted_message_cannot_be_deleted_again(api_client):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300331",
        bob_phone="+237699300332",
        alice_username="double_delete_api_alice",
        bob_username="double_delete_api_bob",
    )

    send_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Delete me once"},
    )

    message_id = send_response.json()["id"]

    first_delete = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}"
    )

    assert first_delete.status_code == 204

    second_delete = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}"
    )

    assert second_delete.status_code == 404

async def test_user_can_forward_message_to_contact(api_client, db_session):
    alice = await register_and_login(
        api_client,
        "+237699300201",
        "forward_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300202",
        "forward_bob",
    )

    carol = await register_user(
        api_client,
        "+237699300203",
        "forward_carol",
    )

    # Alice adds Bob and Carol to her contacts.
    for phone_number in ["+237699300202", "+237699300203"]:
        response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone_number},
        )
        assert response.status_code == 201

    # Alice creates a direct conversation with Bob.
    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    source_conversation_id = conversation_response.json()["id"]

    # Alice sends the original message.
    original_response = await api_client.post(
        f"/api/v1/conversations/{source_conversation_id}/messages",
        json={"content": "This is an important update."},
    )
    assert original_response.status_code == 201

    original_message = original_response.json()

    # Alice forwards the message to Carol.
    forward_response = await api_client.post(
        (
            f"/api/v1/conversations/{source_conversation_id}"
            f"/messages/{original_message['id']}/forward"
        ),
        json={"destination_user_id": carol["id"]},
    )

    assert forward_response.status_code == 201

    forwarded_message = forward_response.json()

    # The forwarded message is an independent copy.
    assert forwarded_message["id"] != original_message["id"]
    assert forwarded_message["conversation_id"] != source_conversation_id
    assert forwarded_message["sender_id"] == alice["id"]
    assert forwarded_message["content"] == original_message["content"]
    assert forwarded_message["is_forwarded"] is True

    # The original message remains unchanged.
    saved_original = await db_session.get(
        Message,
        uuid.UUID(original_message["id"]),
    )

    assert saved_original is not None
    assert saved_original.is_forwarded is False
    assert saved_original.content == "This is an important update."

    # The forwarded copy is persisted independently.
    saved_forwarded = await db_session.get(
        Message,
        uuid.UUID(forwarded_message["id"]),
    )

    assert saved_forwarded is not None
    assert saved_forwarded.is_forwarded is True
    assert saved_forwarded.conversation_id != saved_original.conversation_id
    
        # The forwarded message has its own receipt for Carol.
    forwarded_receipt = await db_session.scalar(
        select(MessageReceipt).where(
            MessageReceipt.message_id
            == uuid.UUID(forwarded_message["id"]),
            MessageReceipt.user_id == uuid.UUID(carol["id"]),
        )
    )

    assert forwarded_receipt is not None
    assert forwarded_receipt.delivered_at is None
    assert forwarded_receipt.read_at is None

    # The original message still has its separate receipt for Bob.
    original_receipt = await db_session.scalar(
        select(MessageReceipt).where(
            MessageReceipt.message_id
            == uuid.UUID(original_message["id"]),
            MessageReceipt.user_id == uuid.UUID(bob["id"]),
        )
    )

    assert original_receipt is not None
    assert original_receipt.message_id == saved_original.id
    
async def test_forwarding_reuses_existing_direct_conversation(api_client):
    alice = await register_and_login(
        api_client,
        "+237699300301",
        "reuse_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300302",
        "reuse_bob",
    )

    carol = await register_user(
        api_client,
        "+237699300303",
        "reuse_carol",
    )

    # Alice adds Bob and Carol to her contacts.
    for phone_number in ["+237699300302", "+237699300303"]:
        response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone_number},
        )
        assert response.status_code == 201

    # Create Alice-Bob source conversation.
    source_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert source_response.status_code == 200

    source_conversation_id = source_response.json()["id"]

    # Create Alice-Carol destination conversation beforehand.
    destination_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": carol["id"]},
    )
    assert destination_response.status_code == 200

    existing_destination_id = destination_response.json()["id"]

    # Send original message to Bob.
    original_response = await api_client.post(
        f"/api/v1/conversations/{source_conversation_id}/messages",
        json={"content": "This message should reach Carol too."},
    )
    assert original_response.status_code == 201

    original_message = original_response.json()

    # Forward the message to Carol.
    forward_response = await api_client.post(
        (
            f"/api/v1/conversations/{source_conversation_id}"
            f"/messages/{original_message['id']}/forward"
        ),
        json={"destination_user_id": carol["id"]},
    )

    assert forward_response.status_code == 201

    forwarded_message = forward_response.json()

    # Forwarding must reuse the existing conversation.
    assert forwarded_message["conversation_id"] == existing_destination_id

    # The forwarded message is still a separate message.
    assert forwarded_message["id"] != original_message["id"]
    assert forwarded_message["sender_id"] == alice["id"]
    assert forwarded_message["content"] == original_message["content"]
    assert forwarded_message["is_forwarded"] is True

async def test_user_cannot_forward_message_to_non_contact(api_client):
    await register_and_login(
        api_client,
        "+237699300401",
        "restricted_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300402",
        "restricted_bob",
    )

    carol = await register_user(
        api_client,
        "+237699300403",
        "restricted_carol",
    )

    # Alice adds Bob, but NOT Carol, to her contacts.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300402"},
    )
    assert contact_response.status_code == 201

    # Alice creates a conversation with Bob.
    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    # Alice sends Bob a message.
    original_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "A private message."},
    )
    assert original_response.status_code == 201

    original_message = original_response.json()

    # Alice attempts to forward it to Carol, who isn't her contact.
    forward_response = await api_client.post(
        (
            f"/api/v1/conversations/{conversation_id}"
            f"/messages/{original_message['id']}/forward"
        ),
        json={"destination_user_id": carol["id"]},
    )

    assert forward_response.status_code == 403
    
async def test_user_cannot_forward_deleted_message(api_client):
    await register_and_login(
        api_client,
        "+237699300501",
        "deleted_forward_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300502",
        "deleted_forward_bob",
    )

    carol = await register_user(
        api_client,
        "+237699300503",
        "deleted_forward_carol",
    )

    # Alice adds Bob and Carol to her contacts.
    for phone_number in ["+237699300502", "+237699300503"]:
        response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone_number},
        )
        assert response.status_code == 201

    # Create the source conversation with Bob.
    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    # Alice sends a message.
    original_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "This message will be deleted."},
    )
    assert original_response.status_code == 201

    original_message = original_response.json()

    # Alice deletes her message.
    delete_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}"
        f"/messages/{original_message['id']}"
    )
    assert delete_response.status_code == 204

    # Alice attempts to forward the deleted message to Carol.
    forward_response = await api_client.post(
        (
            f"/api/v1/conversations/{conversation_id}"
            f"/messages/{original_message['id']}/forward"
        ),
        json={"destination_user_id": carol["id"]},
    )

    assert forward_response.status_code == 404
    
async def test_user_cannot_forward_message_from_inaccessible_conversation(
    api_client,
):
    await register_and_login(
        api_client,
        "+237699300601",
        "inaccessible_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300602",
        "inaccessible_bob",
    )

    carol = await register_user(
        api_client,
        "+237699300603",
        "inaccessible_carol",
    )

    # Switch to Bob's account.
    await login_user(api_client, "+237699300602")

    # Bob adds Carol as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300603"},
    )
    assert contact_response.status_code == 201

    # Bob creates a conversation with Carol.
    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": carol["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    # Bob sends a message in that conversation.
    original_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "This conversation is private."},
    )
    assert original_response.status_code == 201

    original_message = original_response.json()

    # Switch back to Alice, who isn't a member of this conversation.
    await login_user(api_client, "+237699300601")

    forward_response = await api_client.post(
        (
            f"/api/v1/conversations/{conversation_id}"
            f"/messages/{original_message['id']}/forward"
        ),
        json={"destination_user_id": bob["id"]},
    )

    assert forward_response.status_code == 404

async def test_forwarding_restores_destination_memberships(
    api_client,
    db_session,
):
    alice = await register_and_login(
        api_client,
        "+237699300701",
        "restore_forward_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300702",
        "restore_forward_bob",
    )

    carol = await register_user(
        api_client,
        "+237699300703",
        "restore_forward_carol",
    )

    # Alice adds Bob and Carol to her contacts.
    for phone_number in ["+237699300702", "+237699300703"]:
        response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone_number},
        )
        assert response.status_code == 201

    # Create Alice-Bob source conversation.
    source_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert source_response.status_code == 200

    source_conversation_id = source_response.json()["id"]

    # Create Alice-Carol destination conversation.
    destination_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": carol["id"]},
    )
    assert destination_response.status_code == 200

    destination_conversation_id = destination_response.json()["id"]

    # Alice deletes the destination conversation for herself.
    delete_response = await api_client.delete(
        f"/api/v1/conversations/{destination_conversation_id}",
    )
    assert delete_response.status_code == 204

    # Alice sends Bob a message.
    original_response = await api_client.post(
        f"/api/v1/conversations/{source_conversation_id}/messages",
        json={"content": "Please forward this to Carol."},
    )
    assert original_response.status_code == 201

    original_message = original_response.json()

    # Alice forwards the message to Carol.
    forward_response = await api_client.post(
        (
            f"/api/v1/conversations/{source_conversation_id}"
            f"/messages/{original_message['id']}/forward"
        ),
        json={"destination_user_id": carol["id"]},
    )

    assert forward_response.status_code == 201

    forwarded_message = forward_response.json()

    # The existing destination conversation must be reused.
    assert forwarded_message["conversation_id"] == destination_conversation_id
    assert forwarded_message["is_forwarded"] is True

    # Verify Alice's and Carol's memberships are both active again.
    alice_membership = await db_session.scalar(
        select(ConversationMember).where(
            ConversationMember.conversation_id
            == uuid.UUID(destination_conversation_id),
            ConversationMember.user_id == uuid.UUID(alice["id"]),
        )
    )

    carol_membership = await db_session.scalar(
        select(ConversationMember).where(
            ConversationMember.conversation_id
            == uuid.UUID(destination_conversation_id),
            ConversationMember.user_id == uuid.UUID(carol["id"]),
        )
    )

    assert alice_membership is not None
    assert alice_membership.left_at is None

    assert carol_membership is not None
    assert carol_membership.left_at is None


async def test_user_can_star_and_unstar_message(api_client):
    await register_and_login(
        api_client,
        "+237699300101",
        "star_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300102",
        "star_bob",
    )

    # Alice adds Bob as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300102"},
    )
    assert contact_response.status_code == 201

    # Alice opens a direct conversation with Bob.
    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    # Alice sends a message.
    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "This is an important message."},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    # Alice stars the message.
    star_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/star",
    )
    assert star_response.status_code == 201

    starred_data = star_response.json()

    assert starred_data["starred_at"] is not None
    assert starred_data["message"]["id"] == message_id
    assert starred_data["message"]["content"] == "This is an important message."

    # Starring the same message again must not create a duplicate.
    duplicate_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/star",
    )
    assert duplicate_response.status_code == 201
    assert duplicate_response.json()["message"]["id"] == message_id

    # Retrieve Alice's starred messages.
    list_response = await api_client.get("/api/v1/messages/starred")

    assert list_response.status_code == 200

    starred_messages = list_response.json()

    assert len(starred_messages) == 1
    assert starred_messages[0]["message"]["id"] == message_id

    # Alice unstars the message.
    unstar_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/star",
    )
    assert unstar_response.status_code == 204

    # The message should no longer appear in her starred list.
    updated_list_response = await api_client.get("/api/v1/messages/starred")

    assert updated_list_response.status_code == 200
    assert updated_list_response.json() == []


async def test_non_member_cannot_star_message(api_client):
    await register_and_login(
        api_client,
        "+237699300111",
        "star_owner",
    )

    bob = await register_user(
        api_client,
        "+237699300112",
        "star_contact",
    )

    await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300112"},
    )

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Private conversation message."},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    # Register and authenticate a user outside this conversation.
    await register_user(
        api_client,
        "+237699300113",
        "star_stranger",
    )
    await login_user(api_client, "+237699300113")

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/star",
    )

    assert response.status_code == 404


async def test_starred_messages_are_private_to_each_user(api_client):
    await register_and_login(
        api_client,
        "+237699300121",
        "private_star_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300122",
        "private_star_bob",
    )

    await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300122"},
    )

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Each person controls their own stars."},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    # Alice stars the message.
    alice_star_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/star",
    )
    assert alice_star_response.status_code == 201

    # Switch to Bob's account.
    await login_user(api_client, "+237699300122")

    # Alice's star must not appear in Bob's list.
    bob_list_response = await api_client.get("/api/v1/messages/starred")

    assert bob_list_response.status_code == 200
    assert bob_list_response.json() == []

    # Bob can independently star the same message.
    bob_star_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/star",
    )
    assert bob_star_response.status_code == 201

    bob_list_response = await api_client.get("/api/v1/messages/starred")

    assert bob_list_response.status_code == 200
    assert len(bob_list_response.json()) == 1
    assert bob_list_response.json()[0]["message"]["id"] == message_id


async def test_deleted_message_disappears_from_starred_messages(api_client):
    await register_and_login(
        api_client,
        "+237699300131",
        "deleted_star_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300132",
        "deleted_star_bob",
    )

    await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300132"},
    )

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "This message will be deleted."},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    # Star the message.
    star_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/star",
    )
    assert star_response.status_code == 201

    # Confirm it appears in the starred list.
    list_response = await api_client.get("/api/v1/messages/starred")
    assert len(list_response.json()) == 1

    # Delete the original message.
    delete_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}",
    )
    assert delete_response.status_code == 204

    # The deleted message must disappear from starred messages.
    updated_list_response = await api_client.get("/api/v1/messages/starred")

    assert updated_list_response.status_code == 200
    assert updated_list_response.json() == []

    # A deleted message cannot be starred again.
    re_star_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/star",
    )
    assert re_star_response.status_code == 404


async def test_leaving_conversation_hides_only_own_starred_messages(api_client):
    # Register Alice and authenticate her.
    await register_and_login(
        api_client,
        "+237699300141",
        "leave_star_alice",
    )

    # Register Bob.
    bob = await register_user(
        api_client,
        "+237699300142",
        "leave_star_bob",
    )

    # Alice adds Bob as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300142"},
    )
    assert contact_response.status_code == 201

    # Create their direct conversation.
    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    # Alice sends a message.
    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Our stars should remain personal."},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    # Alice stars the message.
    alice_star_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/star",
    )
    assert alice_star_response.status_code == 201

    # Bob logs in and independently stars the same message.
    await login_user(api_client, "+237699300142")

    bob_star_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/star",
    )
    assert bob_star_response.status_code == 201

    # Confirm Bob has one starred message.
    bob_list_response = await api_client.get("/api/v1/messages/starred")
    assert len(bob_list_response.json()) == 1

    # Alice logs back in and deletes the conversation for herself.
    await login_user(api_client, "+237699300141")

    delete_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}",
    )
    assert delete_response.status_code == 204

    # Alice's starred list should now be empty.
    alice_list_response = await api_client.get("/api/v1/messages/starred")

    assert alice_list_response.status_code == 200
    assert alice_list_response.json() == []

    # Bob's membership and starred message must remain intact.
    await login_user(api_client, "+237699300142")

    bob_list_response = await api_client.get("/api/v1/messages/starred")

    assert bob_list_response.status_code == 200
    assert len(bob_list_response.json()) == 1
    assert bob_list_response.json()[0]["message"]["id"] == message_id


async def test_clearing_conversation_hides_older_starred_messages_for_that_member_only(
    api_client,
    db_session,
):
    alice_phone = "+237699300413"
    bob_phone = "+237699300414"

    alice = await register_and_login(
        api_client,
        alice_phone,
        "clear_star_alice",
    )

    bob = await register_user(
        api_client,
        bob_phone,
        "clear_star_bob",
    )

    alice_id = uuid.UUID(alice["id"])
    bob_id = uuid.UUID(bob["id"])

    group = Conversation(
        type="group",
        title="Clear Star Test",
        created_by_id=alice_id,
    )

    db_session.add(group)
    await db_session.flush()

    db_session.add_all([
        ConversationMember(
            conversation_id=group.id,
            user_id=alice_id,
            role="admin",
        ),
        ConversationMember(
            conversation_id=group.id,
            user_id=bob_id,
            role="member",
        ),
    ])

    await db_session.flush()

    conversation_id = str(group.id)

    # Alice sends a message and stars it.
    old_message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Old message both members star"},
    )
    assert old_message_response.status_code == 201

    old_message_id = old_message_response.json()["id"]

    alice_star_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{old_message_id}/star",
    )
    assert alice_star_response.status_code == 201

    # Bob stars the same message.
    await login_user(api_client, bob_phone)

    bob_star_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{old_message_id}/star",
    )
    assert bob_star_response.status_code == 201

    # Bob clears the conversation.
    clear_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/clear",
    )
    assert clear_response.status_code == 204

    # Bob's starred list no longer has the old message.
    bob_starred = await api_client.get("/api/v1/messages/starred")
    assert bob_starred.status_code == 200
    assert bob_starred.json() == []

    # Alice still has the old message starred.
    await login_user(api_client, alice_phone)

    alice_starred = await api_client.get("/api/v1/messages/starred")
    assert alice_starred.status_code == 200
    assert len(alice_starred.json()) == 1
    assert alice_starred.json()[0]["message"]["id"] == old_message_id

    # Alice sends a new message after Bob's clear.
    new_message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "New message after the clear"},
    )
    assert new_message_response.status_code == 201

    new_message_id = new_message_response.json()["id"]

    # Bob stars the new message, and it appears in his list.
    await login_user(api_client, bob_phone)

    new_star_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{new_message_id}/star",
    )
    assert new_star_response.status_code == 201

    bob_starred_after = await api_client.get("/api/v1/messages/starred")
    assert bob_starred_after.status_code == 200
    assert len(bob_starred_after.json()) == 1
    assert bob_starred_after.json()[0]["message"]["id"] == new_message_id

async def test_personal_pin_replaces_previous_pin(api_client):
    await register_and_login(
        api_client,
        "+237699300201",
        "pin_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300202",
        "pin_bob",
    )

    # Alice adds Bob as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300202"},
    )
    assert contact_response.status_code == 201

    # Alice opens a direct conversation with Bob.
    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    # Alice sends two messages.
    first_message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "This is my first pinned message."},
    )
    assert first_message_response.status_code == 201
    first_message_id = first_message_response.json()["id"]

    second_message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "This is my replacement pinned message."},
    )
    assert second_message_response.status_code == 201
    second_message_id = second_message_response.json()["id"]

    # Alice pins the first message.
    first_pin_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{first_message_id}/pin",
        json={"scope": "personal"},
    )
    assert first_pin_response.status_code == 201
    assert first_pin_response.json()["message"]["id"] == first_message_id

    # Alice pins the second message.
    second_pin_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{second_message_id}/pin",
        json={"scope": "personal"},
    )
    assert second_pin_response.status_code == 201
    assert second_pin_response.json()["message"]["id"] == second_message_id

    # Retrieve Alice's visible pins.
    pins_response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/pins",
    )

    assert pins_response.status_code == 200

    pins = pins_response.json()

    # Only the latest personal pin should remain.
    assert len(pins) == 1
    assert pins[0]["scope"] == "personal"
    assert pins[0]["message"]["id"] == second_message_id
    assert pins[0]["message"]["content"] == "This is my replacement pinned message."

async def test_personal_pins_are_private_to_each_user(api_client):
    alice_phone = "+237699300211"
    bob_phone = "+237699300212"

    await register_and_login(
        api_client,
        alice_phone,
        "pin_privacy_alice",
    )

    bob = await register_user(
        api_client,
        bob_phone,
        "pin_privacy_bob",
    )

    await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": bob_phone},
    )

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "This pin should be private."},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    # Alice pins the message privately.
    alice_pin_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/pin",
        json={"scope": "personal"},
    )
    assert alice_pin_response.status_code == 201

    # Switch to Bob.
    await login_user(api_client, bob_phone)

    # Bob must not see Alice's personal pin.
    bob_pins_response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/pins"
    )
    assert bob_pins_response.status_code == 200
    assert bob_pins_response.json() == []

    # Bob independently pins the same message.
    bob_pin_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/pin",
        json={"scope": "personal"},
    )
    assert bob_pin_response.status_code == 201

    # Bob sees his own pin.
    bob_pins_response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/pins"
    )
    assert len(bob_pins_response.json()) == 1
    assert bob_pins_response.json()[0]["message"]["id"] == message_id

    # Switch back to Alice.
    await login_user(api_client, alice_phone)

    # Alice still sees her own pin, independently of Bob's.
    alice_pins_response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/pins"
    )
    assert alice_pins_response.status_code == 200
    assert len(alice_pins_response.json()) == 1
    assert alice_pins_response.json()[0]["message"]["id"] == message_id

async def test_unpinning_personal_pin_does_not_affect_other_user(
    api_client,
):
    alice_phone = "+237699300221"
    bob_phone = "+237699300222"

    await register_and_login(
        api_client,
        alice_phone,
        "unpin_alice",
    )

    bob = await register_user(
        api_client,
        bob_phone,
        "unpin_bob",
    )

    await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": bob_phone},
    )

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "A message both users can pin."},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    # Alice pins the message.
    alice_pin = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/pin",
        json={"scope": "personal"},
    )
    assert alice_pin.status_code == 201

    # Bob independently pins the same message.
    await login_user(api_client, bob_phone)

    bob_pin = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/pin",
        json={"scope": "personal"},
    )
    assert bob_pin.status_code == 201

    # Alice unpins her personal pin.
    await login_user(api_client, alice_phone)

    unpin_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/pins/personal"
    )
    assert unpin_response.status_code == 204

    # Alice should now have no visible pins.
    alice_pins = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/pins"
    )
    assert alice_pins.status_code == 200
    assert alice_pins.json() == []

    # Bob's independent pin must remain intact.
    await login_user(api_client, bob_phone)

    bob_pins = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/pins"
    )
    assert bob_pins.status_code == 200
    assert len(bob_pins.json()) == 1
    assert bob_pins.json()[0]["message"]["id"] == message_id
    
async def test_deleted_message_disappears_from_pinned_messages(api_client):
    await register_and_login(
        api_client,
        "+237699300231",
        "deleted_pin_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300232",
        "deleted_pin_bob",
    )

    await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300232"},
    )

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "This message will be deleted."},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    pin_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/pin",
        json={"scope": "personal"},
    )
    assert pin_response.status_code == 201

    # Confirm the pin is visible before deletion.
    pins_before = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/pins"
    )
    assert len(pins_before.json()) == 1

    # Delete the underlying message.
    delete_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}"
    )
    assert delete_response.status_code == 204

    # The deleted message must disappear from pinned messages.
    pins_after = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/pins"
    )
    assert pins_after.status_code == 200
    assert pins_after.json() == []

async def test_non_member_cannot_pin_message(api_client):
    bob_phone = "+237699300242"

    await register_and_login(
        api_client,
        "+237699300241",
        "pin_owner",
    )

    bob = await register_user(
        api_client,
        bob_phone,
        "pin_member",
    )

    await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": bob_phone},
    )

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Only conversation members should access this."},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    # Register a third user who is not part of this conversation.
    charlie_phone = "+237699300243"
    await register_user(
        api_client,
        charlie_phone,
        "pin_non_member",
    )
    await login_user(api_client, charlie_phone)

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/pin",
        json={"scope": "personal"},
    )

    assert response.status_code == 404
    
async def test_direct_conversation_rejects_group_pin_scope(api_client):
    bob_phone = "+237699300252"

    await register_and_login(
        api_client,
        "+237699300251",
        "direct_pin_alice",
    )

    bob = await register_user(
        api_client,
        bob_phone,
        "direct_pin_bob",
    )

    await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": bob_phone},
    )

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Direct conversation message."},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/pin",
        json={"scope": "group"},
    )

    assert response.status_code == 400

async def test_group_member_personal_pin_is_private(
    api_client,
    db_session,
):
    alice_phone = "+237699300261"
    bob_phone = "+237699300262"

    # Alice will be the group admin.
    alice = await register_and_login(
        api_client,
        alice_phone,
        "group_pin_alice",
    )

    # Bob will be a regular group member.
    bob = await register_user(
        api_client,
        bob_phone,
        "group_pin_bob",
    )

    alice_id = uuid.UUID(alice["id"])
    bob_id = uuid.UUID(bob["id"])

    # Create a group conversation directly in the test database.
    group = Conversation(
        type="group",
        title="Pin Privacy Test",
        created_by_id=alice_id,
    )

    db_session.add(group)
    await db_session.flush()

    # Add Alice as admin and Bob as a regular member.
    db_session.add_all([
        ConversationMember(
            conversation_id=group.id,
            user_id=alice_id,
            role="admin",
        ),
        ConversationMember(
            conversation_id=group.id,
            user_id=bob_id,
            role="member",
        ),
    ])

    await db_session.flush()

    conversation_id = str(group.id)

    # Alice sends a message to the group.
    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "This is a group message."},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    # Switch to Bob.
    await login_user(api_client, bob_phone)

    # Bob creates a personal pin.
    pin_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/pin",
        json={"scope": "personal"},
    )
    assert pin_response.status_code == 201

    # Bob can see his personal pin.
    bob_pins = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/pins"
    )
    assert bob_pins.status_code == 200
    assert len(bob_pins.json()) == 1
    assert bob_pins.json()[0]["scope"] == "personal"

    # Switch back to Alice, the group admin.
    await login_user(api_client, alice_phone)

    # Alice must not see Bob's personal pin.
    alice_pins = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/pins"
    )
    assert alice_pins.status_code == 200
    assert alice_pins.json() == []

async def test_group_admin_shared_pin_is_visible_to_members(
    api_client,
    db_session,
):
    alice_phone = "+237699300271"
    bob_phone = "+237699300272"

    alice = await register_and_login(
        api_client,
        alice_phone,
        "shared_pin_alice",
    )

    bob = await register_user(
        api_client,
        bob_phone,
        "shared_pin_bob",
    )

    alice_id = uuid.UUID(alice["id"])
    bob_id = uuid.UUID(bob["id"])

    group = Conversation(
        type="group",
        title="Shared Pin Test",
        created_by_id=alice_id,
    )

    db_session.add(group)
    await db_session.flush()

    db_session.add_all([
        ConversationMember(
            conversation_id=group.id,
            user_id=alice_id,
            role="admin",
        ),
        ConversationMember(
            conversation_id=group.id,
            user_id=bob_id,
            role="member",
        ),
    ])

    await db_session.flush()

    conversation_id = str(group.id)

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Important announcement for everyone."},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    # Admin creates a shared group pin.
    pin_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/pin",
        json={"scope": "group"},
    )
    assert pin_response.status_code == 201

    # Admin can see the shared pin.
    alice_pins = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/pins"
    )
    assert alice_pins.status_code == 200
    assert len(alice_pins.json()) == 1
    assert alice_pins.json()[0]["scope"] == "group"

    # Switch to the regular member.
    await login_user(api_client, bob_phone)

    # Bob can also see the shared pin.
    bob_pins = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/pins"
    )
    assert bob_pins.status_code == 200
    assert len(bob_pins.json()) == 1
    assert bob_pins.json()[0]["scope"] == "group"
    assert bob_pins.json()[0]["message"]["id"] == message_id
    

async def test_clearing_conversation_hides_older_pins_for_that_member_only(
    api_client,
    db_session,
):
    alice_phone = "+237699300411"
    bob_phone = "+237699300412"

    alice = await register_and_login(
        api_client,
        alice_phone,
        "clear_pin_alice",
    )

    bob = await register_user(
        api_client,
        bob_phone,
        "clear_pin_bob",
    )

    alice_id = uuid.UUID(alice["id"])
    bob_id = uuid.UUID(bob["id"])

    group = Conversation(
        type="group",
        title="Clear Pin Test",
        created_by_id=alice_id,
    )

    db_session.add(group)
    await db_session.flush()

    db_session.add_all([
        ConversationMember(
            conversation_id=group.id,
            user_id=alice_id,
            role="admin",
        ),
        ConversationMember(
            conversation_id=group.id,
            user_id=bob_id,
            role="member",
        ),
    ])

    await db_session.flush()

    conversation_id = str(group.id)

    # Alice sends a message and pins it for the whole group.
    old_message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Old announcement"},
    )
    assert old_message_response.status_code == 201

    old_message_id = old_message_response.json()["id"]

    old_pin_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{old_message_id}/pin",
        json={"scope": "group"},
    )
    assert old_pin_response.status_code == 201

    # Bob clears the conversation.
    await login_user(api_client, bob_phone)

    clear_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/clear",
    )
    assert clear_response.status_code == 204

    # Bob no longer sees the old pin.
    bob_pins = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/pins"
    )
    assert bob_pins.status_code == 200
    assert bob_pins.json() == []

    # Alice still sees the old pin.
    await login_user(api_client, alice_phone)

    alice_pins = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/pins"
    )
    assert alice_pins.status_code == 200
    assert len(alice_pins.json()) == 1
    assert alice_pins.json()[0]["message"]["id"] == old_message_id

    # Alice sends and pins a new message after Bob's clear.
    new_message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "New announcement"},
    )
    assert new_message_response.status_code == 201

    new_message_id = new_message_response.json()["id"]

    new_pin_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{new_message_id}/pin",
        json={"scope": "group"},
    )
    assert new_pin_response.status_code == 201

    # Bob sees the pin made after his clear.
    await login_user(api_client, bob_phone)

    bob_pins_after = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/pins"
    )
    assert bob_pins_after.status_code == 200
    assert len(bob_pins_after.json()) == 1
    assert bob_pins_after.json()[0]["message"]["id"] == new_message_id

async def test_regular_group_member_cannot_create_shared_pin(
    api_client,
    db_session,
):
    alice_phone = "+237699300281"
    bob_phone = "+237699300282"

    alice = await register_and_login(
        api_client,
        alice_phone,
        "shared_auth_alice",
    )

    bob = await register_user(
        api_client,
        bob_phone,
        "shared_auth_bob",
    )

    alice_id = uuid.UUID(alice["id"])
    bob_id = uuid.UUID(bob["id"])

    group = Conversation(
        type="group",
        title="Shared Pin Authorization",
        created_by_id=alice_id,
    )

    db_session.add(group)
    await db_session.flush()

    db_session.add_all([
        ConversationMember(
            conversation_id=group.id,
            user_id=alice_id,
            role="admin",
        ),
        ConversationMember(
            conversation_id=group.id,
            user_id=bob_id,
            role="member",
        ),
    ])

    await db_session.flush()

    conversation_id = str(group.id)

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Admin-only shared pin."},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    await login_user(api_client, bob_phone)

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/pin",
        json={"scope": "group"},
    )

    assert response.status_code == 403

async def test_any_group_admin_can_remove_shared_pin(
    api_client,
    db_session,
):
    alice_phone = "+237699300291"
    bob_phone = "+237699300292"
    charlie_phone = "+237699300293"

    alice = await register_and_login(
        api_client,
        alice_phone,
        "remove_pin_alice",
    )
    bob = await register_user(
        api_client,
        bob_phone,
        "remove_pin_bob",
    )
    charlie = await register_user(
        api_client,
        charlie_phone,
        "remove_pin_charlie",
    )

    alice_id = uuid.UUID(alice["id"])
    bob_id = uuid.UUID(bob["id"])
    charlie_id = uuid.UUID(charlie["id"])

    group = Conversation(
        type="group",
        title="Shared Pin Removal",
        created_by_id=alice_id,
    )

    db_session.add(group)
    await db_session.flush()

    db_session.add_all([
        ConversationMember(
            conversation_id=group.id,
            user_id=alice_id,
            role="admin",
        ),
        ConversationMember(
            conversation_id=group.id,
            user_id=bob_id,
            role="member",
        ),
        ConversationMember(
            conversation_id=group.id,
            user_id=charlie_id,
            role="admin",
        ),
    ])

    await db_session.flush()

    conversation_id = str(group.id)

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Shared announcement."},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    # Alice creates the shared pin.
    pin_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/pin",
        json={"scope": "group"},
    )
    assert pin_response.status_code == 201

    # Charlie, another admin, removes Alice's shared pin.
    await login_user(api_client, charlie_phone)

    unpin_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/pins/group"
    )
    assert unpin_response.status_code == 204

    # The shared pin should now be gone for everyone.
    await login_user(api_client, alice_phone)

    alice_pins = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/pins"
    )
    assert alice_pins.status_code == 200
    assert alice_pins.json() == []

    await login_user(api_client, bob_phone)

    bob_pins = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/pins"
    )
    assert bob_pins.status_code == 200
    assert bob_pins.json() == []

async def test_regular_group_member_cannot_remove_shared_pin(
    api_client,
    db_session,
):
    alice_phone = "+237699300301"
    bob_phone = "+237699300302"

    alice = await register_and_login(
        api_client,
        alice_phone,
        "remove_shared_alice",
    )

    bob = await register_user(
        api_client,
        bob_phone,
        "remove_shared_bob",
    )

    alice_id = uuid.UUID(alice["id"])
    bob_id = uuid.UUID(bob["id"])

    group = Conversation(
        type="group",
        title="Shared Pin Removal Authorization",
        created_by_id=alice_id,
    )

    db_session.add(group)
    await db_session.flush()

    db_session.add_all([
        ConversationMember(
            conversation_id=group.id,
            user_id=alice_id,
            role="admin",
        ),
        ConversationMember(
            conversation_id=group.id,
            user_id=bob_id,
            role="member",
        ),
    ])

    await db_session.flush()

    conversation_id = str(group.id)

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Admin-controlled shared pin."},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    # Alice creates the shared pin.
    pin_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/pin",
        json={"scope": "group"},
    )
    assert pin_response.status_code == 201

    # Bob attempts to remove it.
    await login_user(api_client, bob_phone)

    unpin_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/pins/group"
    )
    assert unpin_response.status_code == 403

    # The shared pin must still exist.
    bob_pins = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/pins"
    )
    assert bob_pins.status_code == 200
    assert len(bob_pins.json()) == 1
    assert bob_pins.json()[0]["scope"] == "group"
    
async def test_new_shared_group_pin_replaces_previous_pin(
    api_client,
    db_session,
):
    alice_phone = "+237699300311"
    bob_phone = "+237699300312"

    alice = await register_and_login(
        api_client,
        alice_phone,
        "replace_group_alice",
    )

    bob = await register_user(
        api_client,
        bob_phone,
        "replace_group_bob",
    )

    alice_id = uuid.UUID(alice["id"])
    bob_id = uuid.UUID(bob["id"])

    group = Conversation(
        type="group",
        title="Shared Pin Replacement",
        created_by_id=alice_id,
    )

    db_session.add(group)
    await db_session.flush()

    db_session.add_all([
        ConversationMember(
            conversation_id=group.id,
            user_id=alice_id,
            role="admin",
        ),
        ConversationMember(
            conversation_id=group.id,
            user_id=bob_id,
            role="member",
        ),
    ])

    await db_session.flush()

    conversation_id = str(group.id)

    # Create two messages.
    first_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "First announcement."},
    )
    assert first_response.status_code == 201

    second_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Updated announcement."},
    )
    assert second_response.status_code == 201

    first_message_id = first_response.json()["id"]
    second_message_id = second_response.json()["id"]

    # Admin pins the first message.
    first_pin = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{first_message_id}/pin",
        json={"scope": "group"},
    )
    assert first_pin.status_code == 201

    # Admin replaces it with the second message.
    second_pin = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages/{second_message_id}/pin",
        json={"scope": "group"},
    )
    assert second_pin.status_code == 201

    # Regular member sees only the replacement.
    await login_user(api_client, bob_phone)

    pins_response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/pins"
    )

    assert pins_response.status_code == 200

    pins = pins_response.json()

    assert len(pins) == 1
    assert pins[0]["scope"] == "group"
    assert pins[0]["message"]["id"] == second_message_id
    assert pins[0]["message"]["content"] == "Updated announcement."
    

async def test_edit_message_broadcasts_updated_event(
    api_client, monkeypatch
):
    from unittest.mock import AsyncMock

    import app.api.messages as messages_api

    alice = await register_and_login(
        api_client, "+237699300051", "edit_alice"
    )
    bob = await register_user(
        api_client, "+237699300052", "edit_bob"
    )

    await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300052"},
    )

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Original message"},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    broadcast_mock = AsyncMock()
    monkeypatch.setattr(
        messages_api,
        "broadcast_conversation_event",
        broadcast_mock,
    )

    response = await api_client.patch(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}",
        json={"content": "Edited message"},
    )

    assert response.status_code == 200
    assert response.json()["content"] == "Edited message"

    broadcast_mock.assert_awaited_once()

    call = broadcast_mock.await_args
    assert call.kwargs["conversation_id"] == uuid.UUID(conversation_id)
    assert call.kwargs["exclude_user_id"] == uuid.UUID(alice["id"])
    assert call.kwargs["payload"]["event"] == "message.updated"
    assert call.kwargs["payload"]["message"]["id"] == message_id
    assert call.kwargs["payload"]["message"]["content"] == "Edited message"
    

async def test_delete_message_broadcasts_deleted_event(
    api_client, monkeypatch
):
    from unittest.mock import AsyncMock

    import app.api.messages as messages_api

    alice = await register_and_login(
        api_client, "+237699300061", "delete_alice"
    )
    bob = await register_user(
        api_client, "+237699300062", "delete_bob"
    )

    await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300062"},
    )

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Message to delete"},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    broadcast_mock = AsyncMock()
    monkeypatch.setattr(
        messages_api,
        "broadcast_conversation_event",
        broadcast_mock,
    )

    response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}"
    )

    assert response.status_code == 204
    assert response.content == b""

    broadcast_mock.assert_awaited_once()

    call = broadcast_mock.await_args
    assert call.kwargs["conversation_id"] == uuid.UUID(conversation_id)
    assert call.kwargs["exclude_user_id"] == uuid.UUID(alice["id"])
    assert call.kwargs["payload"]["event"] == "message.deleted"
    assert call.kwargs["payload"]["message_id"] == message_id


async def test_user_can_react_to_message(api_client, monkeypatch):
    # 1. Register Alice and log her in.
    alice = await register_and_login(
        api_client,
        "+237699300111",
        "reaction_api_alice",
    )

    # 2. Register Bob.
    bob = await register_user(
        api_client,
        "+237699300112",
        "reaction_api_bob",
    )

    # 3. Alice adds Bob as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300112"},
    )
    assert contact_response.status_code == 201

    # 4. Alice opens a direct conversation with Bob.
    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    # 5. Alice sends a message.
    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Testing API reactions"},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    # 6. Mock the WebSocket broadcast function.
    broadcast_mock = AsyncMock()

    monkeypatch.setattr(
        messages_api,
        "broadcast_conversation_event",
        broadcast_mock,
    )

    # 7. Alice reacts to the message.
    response = await api_client.put(
        (
            f"/api/v1/conversations/{conversation_id}"
            f"/messages/{message_id}/reaction"
        ),
        json={"emoji": "❤️"},
    )

    # 8. Verify the HTTP response.
    assert response.status_code == 200

    reactions = response.json()

    assert len(reactions) == 1
    assert reactions[0]["message_id"] == message_id
    assert reactions[0]["user_id"] == alice["id"]
    assert reactions[0]["emoji"] == "❤️"

    # 9. Verify the WebSocket event.
    broadcast_mock.assert_awaited_once()

    call = broadcast_mock.await_args

    assert call.kwargs["conversation_id"] == uuid.UUID(conversation_id)
    assert call.kwargs["exclude_user_id"] == uuid.UUID(alice["id"])
    assert call.kwargs["payload"]["event"] == "message.reaction.updated"
    assert call.kwargs["payload"]["message_id"] == message_id
    assert call.kwargs["payload"]["reactions"][0]["emoji"] == "❤️"


async def test_unauthenticated_user_cannot_react_to_message(api_client):
    await register_and_login(
        api_client,
        "+237699300113",
        "unauth_reaction_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300114",
        "unauth_reaction_bob",
    )

    await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300114"},
    )

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Authentication test"},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    # Remove Alice's authentication session.
    api_client.cookies.clear()

    response = await api_client.put(
        (
            f"/api/v1/conversations/{conversation_id}"
            f"/messages/{message_id}/reaction"
        ),
        json={"emoji": "❤️"},
    )

    assert response.status_code == 401


async def test_non_member_cannot_react_to_message(api_client):
    # Alice creates a conversation with Bob.
    await register_and_login(
        api_client,
        "+237699300115",
        "nonmember_reaction_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300116",
        "nonmember_reaction_bob",
    )

    await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300116"},
    )

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Private conversation"},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    # Charlie registers and logs in but isn't a conversation member.
    await register_and_login(
        api_client,
        "+237699300117",
        "nonmember_reaction_charlie",
    )

    response = await api_client.put(
        (
            f"/api/v1/conversations/{conversation_id}"
            f"/messages/{message_id}/reaction"
        ),
        json={"emoji": "😂"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Conversation not found."


async def test_deleted_message_cannot_be_reacted_to(
    api_client,
    db_session,
):
    await register_and_login(
        api_client,
        "+237699300118",
        "deleted_api_reaction_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300119",
        "deleted_api_reaction_bob",
    )

    await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300119"},
    )

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "This message will be deleted"},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    # Delete the message through the existing API.
    delete_response = await api_client.delete(
            f"/api/v1/conversations/{conversation_id}"
            f"/messages/{message_id}"
        
    )
    assert delete_response.status_code == 204

    # Attempt to react to the deleted message.
    response = await api_client.put(
        (
            f"/api/v1/conversations/{conversation_id}"
            f"/messages/{message_id}/reaction"
        ),
        json={"emoji": "❤️"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Message not found."


async def test_user_can_remove_reaction_through_api(api_client):
    await register_and_login(
        api_client,
        "+237699300120",
        "remove_api_reaction_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300121",
        "remove_api_reaction_bob",
    )

    await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300121"},
    )

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Testing reaction removal through HTTP"},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    reaction_url = (
        f"/api/v1/conversations/{conversation_id}"
        f"/messages/{message_id}/reaction"
    )

    # First request adds the reaction.
    first_response = await api_client.put(
        reaction_url,
        json={"emoji": "❤️"},
    )

    assert first_response.status_code == 200
    assert len(first_response.json()) == 1

    # Second request with the same emoji removes it.
    second_response = await api_client.put(
        reaction_url,
        json={"emoji": "❤️"},
    )

    assert second_response.status_code == 200
    assert second_response.json() == []


async def test_user_can_change_reaction_through_api(api_client):
    alice = await register_and_login(
        api_client,
        "+237699300122",
        "change_api_reaction_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300123",
        "change_api_reaction_bob",
    )

    await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300123"},
    )

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Testing emoji changes"},
    )
    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    reaction_url = (
        f"/api/v1/conversations/{conversation_id}"
        f"/messages/{message_id}/reaction"
    )

    # First request adds a heart.
    first_response = await api_client.put(
        reaction_url,
        json={"emoji": "❤️"},
    )
    assert first_response.status_code == 200

    # Second request changes it to a laughing emoji.
    second_response = await api_client.put(
        reaction_url,
        json={"emoji": "😂"},
    )

    assert second_response.status_code == 200

    reactions = second_response.json()

    assert len(reactions) == 1
    assert reactions[0]["user_id"] == alice["id"]
    assert reactions[0]["emoji"] == "😂"


async def test_reaction_emoji_must_be_valid(api_client):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300201",
        bob_phone="+237699300202",
        alice_username="validation_alice",
        bob_username="validation_bob",
    )

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Testing reaction validation"},
    )

    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    # An empty emoji should be rejected.
    empty_response = await api_client.put(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/reaction",
        json={"emoji": ""},
    )

    assert empty_response.status_code == 422

    # An emoji value longer than 32 characters should be rejected.
    oversized_response = await api_client.put(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/reaction",
        json={"emoji": "a" * 33},
    )

    assert oversized_response.status_code == 422


async def test_reaction_succeeds_when_broadcast_fails(
    api_client,
    monkeypatch,
):
    _, conversation_id = await create_message_conversation(
        api_client,
        alice_phone="+237699300301",
        bob_phone="+237699300302",
        alice_username="broadcast_alice",
        bob_username="broadcast_bob",
    )

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Testing broadcast failure"},
    )

    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    monkeypatch.setattr(
        messages_api,
        "broadcast_conversation_event",
        AsyncMock(side_effect=RuntimeError("WebSocket unavailable")),
    )

    response = await api_client.put(
        f"/api/v1/conversations/{conversation_id}/messages/{message_id}/reaction",
        json={"emoji": "🔥"},
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["emoji"] == "🔥"
    


async def test_clearing_conversation_only_affects_current_user(
    api_client,
    db_session,
):
    alice_phone = "+237699300121"
    bob_phone = "+237699300122"

    # 1. Create a direct conversation. Alice is authenticated.
    alice, conversation_id = await create_message_conversation(
        api_client,
        alice_phone=alice_phone,
        bob_phone=bob_phone,
        alice_username="clear_alice",
        bob_username="clear_bob",
    )

    # 2. Alice sends a message before clearing.
    old_message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "This is an old message."},
    )

    assert old_message_response.status_code == 201

    old_message_id = uuid.UUID(old_message_response.json()["id"])

    # 3. Alice clears the conversation.
    clear_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/clear",
    )

    assert clear_response.status_code == 204
    assert clear_response.content == b""

    # 4. Retrieve Alice's membership and its clearing timestamp.
    membership = await db_session.scalar(
        select(ConversationMember).where(
            ConversationMember.conversation_id
            == uuid.UUID(conversation_id),
            ConversationMember.user_id == uuid.UUID(alice["id"]),
        )
    )

    assert membership is not None
    assert membership.cleared_at is not None

    cleared_at = membership.cleared_at

    # 5. Give the old message a timestamp before the clear boundary.
    # This makes the test deterministic despite PostgreSQL's
    # transaction-level now() behavior.
    old_message = await db_session.get(Message, old_message_id)

    assert old_message is not None

    old_message.created_at = cleared_at - timedelta(seconds=1)

    await db_session.flush()

    # 6. Alice should no longer see the old message.
    alice_history = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages",
    )

    assert alice_history.status_code == 200
    assert alice_history.json()["messages"] == []

    # 7. Bob logs in and should still see the old message.
    await login_user(api_client, bob_phone)

    bob_history = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages",
    )

    assert bob_history.status_code == 200

    assert [
        message["content"]
        for message in bob_history.json()["messages"]
    ] == ["This is an old message."]

    # 8. Bob sends a new message after Alice cleared the conversation.
    new_message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "This is a new message."},
    )

    assert new_message_response.status_code == 201

    new_message_id = uuid.UUID(new_message_response.json()["id"])

    # Give the new message a timestamp after Alice's clear boundary.
    new_message = await db_session.get(Message, new_message_id)

    assert new_message is not None

    new_message.created_at = cleared_at + timedelta(seconds=1)

    await db_session.flush()

    # 9. Alice logs back in.
    await login_user(api_client, alice_phone)

    # 10. Alice should see the new message, but not the old one.
    alice_history = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages",
    )

    assert alice_history.status_code == 200

    assert [
        message["content"]
        for message in alice_history.json()["messages"]
    ] == ["This is a new message."]


async def test_departed_group_member_cannot_send_or_retrieve_group_messages(
    api_client,
):
    await register_and_login(
        api_client,
        "+237699300401",
        "group_access_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300402",
        "group_access_bob",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300402"},
    )
    assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Group Access Test",
            "participant_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = create_response.json()["id"]

    # Bob leaves the group.
    await login_user(api_client, "+237699300402")

    leave_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/leave",
    )
    assert leave_response.status_code == 204

    # Bob cannot send messages after leaving.
    send_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "I'm still here!"},
    )
    assert send_response.status_code == 404

    # Bob cannot retrieve group history after leaving.
    history_response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages",
    )
    assert history_response.status_code == 404

async def test_new_group_member_starts_with_fresh_message_history(
    api_client,
):
    await register_and_login(
        api_client,
        "+237699300405",
        "new_member_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300406",
        "new_member_bob",
    )

    carol = await register_user(
        api_client,
        "+237699300407",
        "new_member_carol",
    )

    for phone_number in ("+237699300406", "+237699300407"):
        contact_response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone_number},
        )
        assert contact_response.status_code == 201

    # Alice creates the group with Bob only.
    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "New Member History Test",
            "participant_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = create_response.json()["id"]

    # Alice sends a message before Carol is in the group.
    before_join_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Message before Carol joined"},
    )
    assert before_join_response.status_code == 201

    # Alice adds Carol, who has never been a member.
    add_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/members",
        json={"user_ids": [carol["id"]]},
    )
    assert add_response.status_code == 200

    assert add_response.json()["added_user_ids"] == [carol["id"]]
    assert add_response.json()["restored_user_ids"] == []

    # Alice sends a message after Carol joined.
    after_join_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Message after Carol joined"},
    )
    assert after_join_response.status_code == 201

    # Carol sees only the message sent after she joined.
    await login_user(api_client, "+237699300407")

    carol_history = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages",
    )
    assert carol_history.status_code == 200

    assert [
        message["content"]
        for message in carol_history.json()["messages"]
    ] == ["Message after Carol joined"]

    # Bob, an existing member, still sees both messages.
    await login_user(api_client, "+237699300406")

    bob_history = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages",
    )
    assert bob_history.status_code == 200

    assert {
        message["content"]
        for message in bob_history.json()["messages"]
    } == {
        "Message before Carol joined",
        "Message after Carol joined",
    }
    

async def test_user_can_send_attachment_only_message(
    api_client,
    db_session,
):
    alice, _, conversation_id = await create_test_direct_conversation(
        api_client,
        db_session,
        alice_phone="+237699301001",
        bob_phone="+237699301002",
        alice_username="api_media_only_alice",
        bob_username="api_media_only_bob",
    )

    attachment = await create_test_attachment(
        db_session,
        owner_id=alice.id,
    )

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={
            "attachment_ids": [str(attachment.id)],
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["content"] is None
    assert len(data["attachments"]) == 1
    assert data["attachments"][0]["attachment_id"] == str(attachment.id)
    assert data["attachments"][0]["attachment"]["file_name"] == "photo.jpg"
    assert data["attachments"][0]["attachment"]["status"] == "ready"


async def test_user_can_send_text_with_multiple_attachments(
    api_client,
    db_session,
):
    alice, _, conversation_id = await create_test_direct_conversation(
        api_client,
        db_session,
        alice_phone="+237699301011",
        bob_phone="+237699301012",
        alice_username="api_media_multi_alice",
        bob_username="api_media_multi_bob",
    )

    first = await create_test_attachment(
        db_session,
        owner_id=alice.id,
        file_name="first.jpg",
    )
    second = await create_test_attachment(
        db_session,
        owner_id=alice.id,
        file_name="second.jpg",
    )

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={
            "content": "Here are my photos.",
            "attachment_ids": [
                str(first.id),
                str(second.id),
            ],
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["content"] == "Here are my photos."
    assert [
        item["attachment"]["file_name"]
        for item in data["attachments"]
    ] == ["first.jpg", "second.jpg"]

    assert [
        item["position"]
        for item in data["attachments"]
    ] == [0, 1]


async def test_user_cannot_send_another_users_attachment(
    api_client,
    db_session,
):
    alice, bob, conversation_id = await create_test_direct_conversation(
        api_client,
        db_session,
        alice_phone="+237699301021",
        bob_phone="+237699301022",
        alice_username="api_media_owner_alice",
        bob_username="api_media_owner_bob",
    )

    attachment = await create_test_attachment(
        db_session,
        owner_id=bob.id,
    )

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={
            "content": "Trying to use Bob's attachment.",
            "attachment_ids": [str(attachment.id)],
        },
    )

    assert response.status_code == 400

    saved_message = await db_session.scalar(
        select(Message).where(
            Message.conversation_id == uuid.UUID(conversation_id),
        )
    )
    assert saved_message is None


async def test_user_cannot_send_pending_attachment(
    api_client,
    db_session,
):
    alice, _, conversation_id = await create_test_direct_conversation(
        api_client,
        db_session,
        alice_phone="+237699301031",
        bob_phone="+237699301032",
        alice_username="api_media_pending_alice",
        bob_username="api_media_pending_bob",
    )

    attachment = await create_test_attachment(
        db_session,
        owner_id=alice.id,
        status="pending",
    )

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={
            "content": "This upload is not ready.",
            "attachment_ids": [str(attachment.id)],
        },
    )

    assert response.status_code == 400

    saved_message = await db_session.scalar(
        select(Message).where(
            Message.conversation_id == uuid.UUID(conversation_id),
        )
    )
    assert saved_message is None


async def test_message_history_returns_attachment_metadata(
    api_client,
    db_session,
):
    alice, _, conversation_id = await create_test_direct_conversation(
        api_client,
        db_session,
        alice_phone="+237699301041",
        bob_phone="+237699301042",
        alice_username="api_media_history_alice",
        bob_username="api_media_history_bob",
    )

    attachment = await create_test_attachment(
        db_session,
        owner_id=alice.id,
        file_name="history-photo.jpg",
    )

    send_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={
            "attachment_ids": [str(attachment.id)],
        },
    )

    assert send_response.status_code == 201

    history_response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages",
    )

    assert history_response.status_code == 200

    messages = history_response.json()["messages"]

    assert len(messages) == 1

    returned_message = messages[0]

    assert returned_message["id"] == send_response.json()["id"]
    assert len(returned_message["attachments"]) == 1
    assert (
        returned_message["attachments"][0]["attachment"]["file_name"]
        == "history-photo.jpg"
    )


async def test_forwarded_message_api_returns_attachment_metadata(
    api_client,
    db_session,
):
    alice = await register_and_login(
        api_client,
        "+237699300605",
        "forward_media_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300606",
        "forward_media_bob",
    )

    carol = await register_user(
        api_client,
        "+237699300607",
        "forward_media_carol",
    )

    for phone_number in ["+237699300606", "+237699300607"]:
        response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone_number},
        )
        assert response.status_code == 201

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    attachments = [
        await create_test_attachment(
            db_session,
            owner_id=uuid.UUID(alice["id"]),
            file_name="first.jpg",
        ),
        await create_test_attachment(
            db_session,
            owner_id=uuid.UUID(alice["id"]),
            file_name="second.jpg",
        ),
    ]

    attachment_ids = [str(item.id) for item in attachments]

    original_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={
            "content": "Check these photos.",
            "attachment_ids": attachment_ids,
        },
    )
    assert original_response.status_code == 201

    original = original_response.json()

    forward_response = await api_client.post(
        (
            f"/api/v1/conversations/{conversation_id}"
            f"/messages/{original['id']}/forward"
        ),
        json={"destination_user_id": carol["id"]},
    )

    assert forward_response.status_code == 201

    forwarded = forward_response.json()

    assert forwarded["is_forwarded"] is True
    assert forwarded["content"] == "Check these photos."
    assert len(forwarded["attachments"]) == 2

    assert [
        item["attachment_id"]
        for item in forwarded["attachments"]
    ] == attachment_ids

    assert [
        item["position"]
        for item in forwarded["attachments"]
    ] == [0, 1]

    assert [
        item["attachment"]["file_name"]
        for item in forwarded["attachments"]
    ] == ["first.jpg", "second.jpg"]

    assert all(
        item["attachment"]["status"] == "ready"
        for item in forwarded["attachments"]
    )
