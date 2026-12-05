import uuid
from datetime import UTC, datetime

from sqlalchemy import select

from app.models.message import Message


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


async def register_and_login(api_client, phone_number: str, username: str):
    user = await register_user(api_client, phone_number, username)
    await login_user(api_client, phone_number)
    return user

async def test_user_can_send_message(api_client, db_session):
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
    
async def test_former_member_cannot_send_message(api_client):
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

    # 3. Alice tries to send a message after leaving.
    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Can I still send this?"},
    )

    assert response.status_code == 404
    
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
    alice, first_conversation_id = await create_message_conversation(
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
