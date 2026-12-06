
from uuid import UUID

from sqlalchemy import func, select, update

from app.models.conversation_member import ConversationMember
from app.models.user import User
from app.repositories.conversation_repository import ConversationRepository


async def register_user(
    api_client,
    phone_number: str,
    username: str,
):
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

    return register_response.json()


async def login_user(api_client, phone_number: str):
    otp_response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={
            "phone_number": phone_number,
            "purpose": "login",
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

    login_response = await api_client.post(
        "/api/v1/auth/login",
        json={
            "verification_id": otp_data["verification_id"],
        },
    )
    assert login_response.status_code == 200


async def register_and_login(
    api_client,
    phone_number: str,
    username: str,
):
    user = await register_user(
        api_client,
        phone_number,
        username,
    )

    await login_user(api_client, phone_number)

    return user


async def test_create_direct_conversation(api_client, db_session):
    # 1. Register and authenticate the conversation owner.
    requester = await register_and_login(
        api_client,
        "+237699200001",
        "conversation_owner",
    )

    # 2. Register the recipient.
    contact_user = await register_user(
        api_client,
        "+237699200002",
        "conversation_contact",
    )

    # 3. Add the recipient as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200002"},
    )

    assert contact_response.status_code == 201

    # 4. Create the direct conversation.
    response = await api_client.post(
        "/api/v1/conversations/direct",
        json={
            "contact_user_id": contact_user["id"],
        },
    )

    assert response.status_code == 200

    data = response.json()

    # 5. Verify the conversation response.
    assert data["type"] == "direct"
    assert data["is_new"] is True
    assert data["id"] is not None

    assert len(data["participants"]) == 2

    participant_ids = {
        participant["id"]
        for participant in data["participants"]
    }

    assert participant_ids == {
        requester["id"],
        contact_user["id"],
    }

    # 6. Verify both memberships were persisted.
    membership_count = await db_session.scalar(
        select(func.count())
        .select_from(ConversationMember)
        .where(
            ConversationMember.conversation_id == data["id"]
        )
    )

    assert membership_count == 2



async def test_existing_direct_conversation_is_reused(
    api_client,
    db_session,
):
    # 1. Register and authenticate the requester.
    await register_and_login(
        api_client,
        "+237699200003",
        "reuse_owner",
    )

    # 2. Register the recipient.
    contact_user = await register_user(
        api_client,
        "+237699200004",
        "reuse_contact",
    )

    # 3. Add the recipient as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200004"},
    )

    assert contact_response.status_code == 201

    payload = {
        "contact_user_id": contact_user["id"],
    }

    # 4. Create the first conversation.
    first_response = await api_client.post(
        "/api/v1/conversations/direct",
        json=payload,
    )

    assert first_response.status_code == 200
    assert first_response.json()["is_new"] is True

    first_conversation_id = first_response.json()["id"]

    # 5. Request the same conversation again.
    second_response = await api_client.post(
        "/api/v1/conversations/direct",
        json=payload,
    )

    assert second_response.status_code == 200

    second_data = second_response.json()

    # 6. Verify the existing conversation was reused.
    assert second_data["id"] == first_conversation_id
    assert second_data["is_new"] is False

    # 7. Verify no duplicate memberships were created.
    membership_count = await db_session.scalar(
        select(func.count())
        .select_from(ConversationMember)
        .where(
            ConversationMember.conversation_id
            == first_conversation_id
        )
    )

    assert membership_count == 2


async def test_reverse_direction_reuses_existing_direct_conversation(
    api_client,
):
    # 1. Register Alice and authenticate her.
    alice = await register_and_login(
        api_client,
        "+237699200012",
        "reverse_alice",
    )

    # 2. Register Bob.
    bob = await register_user(
        api_client,
        "+237699200013",
        "reverse_bob",
    )

    # 3. Alice adds Bob as a contact.
    response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200013"},
    )

    assert response.status_code == 201

    # 4. Alice creates a direct conversation with Bob.
    first_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )

    assert first_response.status_code == 200
    assert first_response.json()["is_new"] is True

    original_conversation_id = first_response.json()["id"]

    # 5. Bob logs in and adds Alice as a contact.
    await login_user(
        api_client,
        "+237699200013",
    )

    response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200012"},
    )

    assert response.status_code == 201

    # 6. Bob requests a conversation with Alice.
    reverse_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": alice["id"]},
    )

    assert reverse_response.status_code == 200

    reverse_data = reverse_response.json()

    # 7. Verify the original conversation was reused.
    assert reverse_data["id"] == original_conversation_id
    assert reverse_data["is_new"] is False


async def test_user_cannot_start_conversation_with_themselves(
    api_client,
):
    user = await register_and_login(
        api_client,
        "+237699200005",
        "self_chat_user",
    )

    response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": user["id"]},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "You cannot start a conversation with yourself."
    )

async def test_user_cannot_message_non_contact(api_client):
    await register_and_login(
        api_client,
        "+237699200006",
        "noncontact_owner",
    )

    stranger = await register_user(
        api_client,
        "+237699200007",
        "noncontact_stranger",
    )

    response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": stranger["id"]},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "You must add this user as a contact before messaging them."
    )
    
async def test_user_cannot_message_inactive_contact(
    api_client,
    db_session,
):
    await register_and_login(
        api_client,
        "+237699200008",
        "inactive_owner",
    )

    inactive_contact = await register_user(
        api_client,
        "+237699200009",
        "inactive_contact",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200009"},
    )

    assert contact_response.status_code == 201

    contact_user = await db_session.get(
        User,
        inactive_contact["id"],
    )

    contact_user.is_active = False
    await db_session.flush()

    response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": inactive_contact["id"]},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "This contact's account is unavailable."
    )
    
    async def test_user_cannot_message_nonexistent_user(api_client):
        await register_and_login(
            api_client,
            "+237699200010",
            "missing_user_owner",
        )

        nonexistent_user_id = "00000000-0000-0000-0000-000000000001"

        response = await api_client.post(
            "/api/v1/conversations/direct",
            json={"contact_user_id": nonexistent_user_id},
        )

        assert response.status_code == 404
        assert response.json()["detail"] == (
            "You must add this user as a contact before messaging them."
        )

async def test_user_cannot_message_nonexistent_user(api_client):
    await register_and_login(
        api_client,
        "+237699200010",
        "missing_user_owner",
    )

    nonexistent_user_id = "00000000-0000-0000-0000-000000000001"

    response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": nonexistent_user_id},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "You must add this user as a contact before messaging them."
    )

async def test_create_direct_conversation_requires_authentication(
    api_client,
):
    response = await api_client.post(
        "/api/v1/conversations/direct",
        json={
            "contact_user_id": (
                "00000000-0000-0000-0000-000000000001"
            )
        },
    )

    assert response.status_code == 401


async def test_create_direct_conversation_rejects_invalid_uuid(
    api_client,
):
    # Authenticate so we isolate request-body validation.
    await register_and_login(
        api_client,
        "+237699200011",
        "invalid_uuid_owner",
    )

    response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": "this-is-not-a-uuid"},
    )

    assert response.status_code == 422
    
async def test_get_conversations_returns_empty_list(
    api_client,
):
    await register_and_login(
        api_client,
        "+237699200020",
        "empty_inbox_user",
    )

    response = await api_client.get(
        "/api/v1/conversations",
    )

    assert response.status_code == 200
    assert response.json() == []

async def test_both_participants_can_see_direct_conversation(
    api_client,
):
    # 1. Register Alice and authenticate her.
    alice = await register_and_login(
        api_client,
        "+237699200021",
        "inbox_alice",
    )

    # 2. Register Bob.
    bob = await register_user(
        api_client,
        "+237699200022",
        "inbox_bob",
    )

    # 3. Alice adds Bob as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200022"},
    )

    assert contact_response.status_code == 201

    # 4. Alice creates a direct conversation with Bob.
    create_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )

    assert create_response.status_code == 200

    conversation_id = create_response.json()["id"]

    # 5. Alice retrieves her conversations.
    alice_response = await api_client.get(
        "/api/v1/conversations",
    )

    assert alice_response.status_code == 200

    alice_conversations = alice_response.json()

    assert len(alice_conversations) == 1
    assert alice_conversations[0]["id"] == conversation_id

    # 6. Bob logs in and retrieves his conversations.
    await login_user(
        api_client,
        "+237699200022",
    )

    bob_response = await api_client.get(
        "/api/v1/conversations",
    )

    assert bob_response.status_code == 200

    bob_conversations = bob_response.json()

    # 7. Verify Bob sees the same conversation.
    assert len(bob_conversations) == 1
    assert bob_conversations[0]["id"] == conversation_id

    # 8. Verify both participants are included.
    participant_ids = {
        participant["id"]
        for participant in bob_conversations[0]["participants"]
    }

    assert participant_ids == {
        alice["id"],
        bob["id"],
    }
    
async def test_participant_can_get_conversation_details(api_client):
    # 1. Register Alice and authenticate her.
    alice = await register_and_login(
        api_client,
        "+237699200030",
        "details_alice",
    )

    # 2. Register Bob.
    bob = await register_user(
        api_client,
        "+237699200031",
        "details_bob",
    )

    # 3. Alice adds Bob as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200031"},
    )

    assert contact_response.status_code == 201

    # 4. Alice creates a direct conversation with Bob.
    create_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )

    assert create_response.status_code == 200
    conversation_id = create_response.json()["id"]

    # 5. Retrieve the specific conversation.
    response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}",
    )

    assert response.status_code == 200

    data = response.json()

    # 6. Verify conversation details.
    assert data["id"] == conversation_id
    assert data["type"] == "direct"
    assert data["title"] is None

    # 7. Verify both participants are returned.
    participant_ids = {
        participant["id"]
        for participant in data["participants"]
    }

    assert participant_ids == {
        alice["id"],
        bob["id"],
    }

async def test_non_member_cannot_get_conversation_details(
    api_client,
):
    # 1. Register Alice and authenticate her.
    
    await register_and_login(
        api_client,
        "+237699200032",
        "private_alice",
    )

    # 2. Register Bob.
    bob = await register_user(
        api_client,
        "+237699200033",
        "private_bob",
    )

    # 3. Register Charlie.
    await register_user(
        api_client,
        "+237699200034",
        "private_charlie",
    )

    # 4. Alice adds Bob as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200033"},
    )

    assert contact_response.status_code == 201

    # 5. Alice creates a conversation with Bob.
    create_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )

    assert create_response.status_code == 200
    conversation_id = create_response.json()["id"]

    # 6. Charlie logs in.
    await login_user(
        api_client,
        "+237699200034",
    )

    # 7. Charlie attempts to access Alice and Bob's conversation.
    response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}",
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Conversation not found."
    
async def test_nonexistent_conversation_returns_404(api_client):
    await register_and_login(
        api_client,
        "+237699200035",
        "missing_conversation_user",
    )

    nonexistent_id = "00000000-0000-0000-0000-000000000099"

    response = await api_client.get(
        f"/api/v1/conversations/{nonexistent_id}",
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Conversation not found."
    

async def test_get_conversation_requires_authentication(api_client):
    conversation_id = "00000000-0000-0000-0000-000000000099"

    response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}",
    )

    assert response.status_code == 401
    
async def test_member_who_left_cannot_get_conversation_details(
    api_client,
    db_session,
):
    # 1. Register Alice and authenticate her.
    alice = await register_and_login(
        api_client,
        "+237699200036",
        "left_alice",
    )

    # 2. Register Bob.
    bob = await register_user(
        api_client,
        "+237699200037",
        "left_bob",
    )

    # 3. Alice adds Bob as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200037"},
    )

    assert contact_response.status_code == 201

    # 4. Alice creates a conversation with Bob.
    create_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )

    assert create_response.status_code == 200
    conversation_id = create_response.json()["id"]

    # 5. Mark Alice's membership as left.
    membership = await db_session.scalar(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conversation_id,
            ConversationMember.user_id == alice["id"],
        )
    )

    assert membership is not None

    membership.left_at = func.now()
    await db_session.flush()

    # 6. Alice attempts to retrieve the conversation.
    response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}",
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Conversation not found."
    


async def test_user_can_delete_conversation_for_themselves(
    api_client,
):
    # 1. Register Alice and authenticate her.
    await register_and_login(
        api_client,
        "+237699200038",
        "delete_alice",
    )

    # 2. Register Bob.
    bob = await register_user(
        api_client,
        "+237699200039",
        "delete_bob",
    )

    # 3. Alice adds Bob as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200039"},
    )

    assert contact_response.status_code == 201

    # 4. Alice creates a direct conversation with Bob.
    create_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )

    assert create_response.status_code == 200
    conversation_id = create_response.json()["id"]

    # 5. Alice deletes the conversation for herself.
    delete_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}",
    )

    assert delete_response.status_code == 204
    assert delete_response.content == b""

    # 6. Verify the conversation disappeared from Alice's inbox.
    alice_response = await api_client.get(
        "/api/v1/conversations",
    )

    assert alice_response.status_code == 200
    assert alice_response.json() == []

    # 7. Alice can no longer retrieve the conversation.
    alice_detail_response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}",
    )

    assert alice_detail_response.status_code == 404

    # 8. Bob logs in.
    await login_user(
        api_client,
        "+237699200039",
    )

    # 9. Verify Bob still has the conversation.
    bob_response = await api_client.get(
        "/api/v1/conversations",
    )

    assert bob_response.status_code == 200

    bob_conversations = bob_response.json()

    assert len(bob_conversations) == 1
    assert bob_conversations[0]["id"] == conversation_id


async def test_non_member_cannot_delete_conversation(api_client):
    # 1. Alice creates a conversation with Bob.
    await register_and_login(
        api_client,
        "+237699200040",
        "delete_test_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200041",
        "delete_test_bob",
    )

    await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200041"},
    )

    create_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )

    assert create_response.status_code == 200
    conversation_id = create_response.json()["id"]

    # 2. Charlie registers and logs in.
    await register_and_login(
        api_client,
        "+237699200042",
        "delete_test_charlie",
    )

    # 3. Charlie attempts to delete Alice and Bob's conversation.
    delete_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}",
    )

    assert delete_response.status_code == 404
    assert delete_response.json()["detail"] == "Conversation not found."


async def test_user_cannot_delete_nonexistent_conversation(api_client):
    await register_and_login(
        api_client,
        "+237699200043",
        "delete_missing_user",
    )

    nonexistent_id = "00000000-0000-0000-0000-000000000000"

    response = await api_client.delete(
        f"/api/v1/conversations/{nonexistent_id}",
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Conversation not found."



async def test_delete_conversation_requires_authentication(api_client):
    response = await api_client.delete(
        "/api/v1/conversations/00000000-0000-0000-0000-000000000000",
    )

    assert response.status_code == 401

async def test_user_can_reopen_deleted_direct_conversation(
    api_client,
    db_session,
):
    # 1. Register and authenticate Alice.
    await register_and_login(
        api_client,
        "+237699200044",
        "reopen_owner",
    )

    # 2. Register Bob.
    contact_user = await register_user(
        api_client,
        "+237699200045",
        "reopen_contact",
    )

    # 3. Alice adds Bob as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200045"},
    )

    assert contact_response.status_code == 201

    payload = {
        "contact_user_id": contact_user["id"],
    }

    # 4. Alice creates their direct conversation.
    create_response = await api_client.post(
        "/api/v1/conversations/direct",
        json=payload,
    )

    assert create_response.status_code == 200
    assert create_response.json()["is_new"] is True

    conversation_id = create_response.json()["id"]

    # 5. Alice deletes the conversation for herself.
    delete_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}"
    )

    assert delete_response.status_code == 204

    # 6. Alice starts the conversation again.
    reopen_response = await api_client.post(
        "/api/v1/conversations/direct",
        json=payload,
    )

    assert reopen_response.status_code == 200

    reopened_data = reopen_response.json()

    # 7. Verify the original conversation was reused.
    assert reopened_data["id"] == conversation_id
    assert reopened_data["is_new"] is False

    # 8. Verify Alice's membership was restored.
    alice_membership = await db_session.scalar(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conversation_id,
            ConversationMember.user_id
            != contact_user["id"],
        )
    )

    assert alice_membership is not None
    assert alice_membership.left_at is None

    # 9. Verify Bob's membership was not changed.
    bob_membership = await db_session.scalar(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conversation_id,
            ConversationMember.user_id == contact_user["id"],
        )
    )

    assert bob_membership is not None
    assert bob_membership.left_at is None

    # 10. Verify no duplicate memberships were created.
    membership_count = await db_session.scalar(
        select(func.count())
        .select_from(ConversationMember)
        .where(
            ConversationMember.conversation_id == conversation_id
        )
    )

    assert membership_count == 2




async def test_get_active_member_ids_excludes_inactive_members(
    api_client,
    db_session,
):
    # Create two users and authenticate the first.
    requester = await register_and_login(
        api_client,
        "+237699200091",
        "active_member_owner",
    )

    contact_user = await register_user(
        api_client,
        "+237699200092",
        "active_member_contact",
    )

    # Add the second user as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200092"},
    )
    assert contact_response.status_code == 201

    # Create their direct conversation.
    response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": contact_user["id"]},
    )
    assert response.status_code == 200

    conversation_id = UUID(response.json()["id"])
    requester_id = UUID(requester["id"])
    contact_user_id = UUID(contact_user["id"])

    # Initially, both users should be active members.
    active_member_ids = await ConversationRepository.get_active_member_ids(
        db_session,
        conversation_id,
    )

    assert set(active_member_ids) == {
        requester_id,
        contact_user_id,
    }

    # Deactivate the requester's membership.
    await db_session.execute(
        update(ConversationMember)
        .where(
            ConversationMember.conversation_id == conversation_id,
            ConversationMember.user_id == requester_id,
        )
        .values(left_at=func.now())
    )
    await db_session.flush()

    # The repository should now return only the remaining active member.
    active_member_ids = await ConversationRepository.get_active_member_ids(
        db_session,
        conversation_id,
    )

    assert active_member_ids == [contact_user_id]

