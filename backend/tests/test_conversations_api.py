from datetime import timedelta
from uuid import UUID

from sqlalchemy import func, select, update

from app.models.conversation_member import ConversationMember
from app.models.user import User
from app.repositories.conversation_repository import ConversationRepository

from app.models.message import Message
from app.models.conversation import Conversation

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


async def test_conversation_mute_is_persisted_per_participant(
    api_client,
    db_session,
):
    # Alice creates a direct conversation with Bob.
    alice = await register_and_login(
        api_client,
        "+237699200051",
        "mute_api_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200052",
        "mute_api_bob",
    )

    response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200052"},
    )
    assert response.status_code == 201

    response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert response.status_code == 200

    conversation_id = response.json()["id"]

    # Alice mutes the conversation.
    response = await api_client.patch(
        f"/api/v1/conversations/{conversation_id}/mute",
        json={"is_muted": True},
    )

    assert response.status_code == 200
    assert response.json()["is_muted"] is True

    # Alice's conversation list and details reflect the change.
    response = await api_client.get("/api/v1/conversations")
    assert response.status_code == 200
    assert response.json()[0]["is_muted"] is True

    response = await api_client.get(
        f"/api/v1/conversations/{conversation_id}",
    )
    assert response.status_code == 200
    assert response.json()["is_muted"] is True

    # Bob logs in. His preference must remain unmuted.
    await login_user(api_client, "+237699200052")

    response = await api_client.get("/api/v1/conversations")
    assert response.status_code == 200
    assert response.json()[0]["is_muted"] is False

    # Bob can independently mute the same conversation.
    response = await api_client.patch(
        f"/api/v1/conversations/{conversation_id}/mute",
        json={"is_muted": True},
    )

    assert response.status_code == 200
    assert response.json()["is_muted"] is True

    # Verify both independent preferences in the database.
    memberships = await db_session.execute(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conversation_id,
        )
    )

    mute_states = {
        str(member.user_id): member.is_muted
        for member in memberships.scalars().all()
    }

    assert mute_states[alice["id"]] is True
    assert mute_states[bob["id"]] is True

async def test_non_member_cannot_mute_conversation(api_client):
    # Alice creates a conversation with Bob.
    await register_and_login(
        api_client,
        "+237699200061",
        "mute_private_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200062",
        "mute_private_bob",
    )

    response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200062"},
    )
    assert response.status_code == 201

    response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert response.status_code == 200

    conversation_id = response.json()["id"]

    # Charlie is not a participant.
    await register_user(
        api_client,
        "+237699200063",
        "mute_private_charlie",
    )

    await login_user(api_client, "+237699200063")

    response = await api_client.patch(
        f"/api/v1/conversations/{conversation_id}/mute",
        json={"is_muted": True},
    )

    assert response.status_code == 404
    

async def test_clearing_conversation_only_clears_requesting_users_history(
    api_client,
    db_session,
):
    # 1. Alice registers and logs in.
    await register_and_login(
        api_client,
        "+237699200050",
        "clear_alice",
    )

    # 2. Bob registers.
    bob = await register_user(
        api_client,
        "+237699200051",
        "clear_bob",
    )

    # 3. Alice adds Bob as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200051"},
    )

    assert contact_response.status_code == 201

    # 4. Alice creates a direct conversation with Bob.
    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )

    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    # 5. Alice sends a message.
    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "This message should disappear for Alice."},
    )

    assert message_response.status_code == 201

    message_id = message_response.json()["id"]

    # 6. Verify the message exists in the database.
    saved_message = await db_session.scalar(
        select(Message).where(
            Message.id == UUID(message_id)
        )
    )

    assert saved_message is not None

    # 7. Bob logs in and verifies he can see the message.
    await login_user(api_client, "+237699200051")

    bob_history = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages"
    )

    assert bob_history.status_code == 200

    assert [
        message["id"]
        for message in bob_history.json()["messages"]
    ] == [message_id]

    # 8. Alice logs in and clears the conversation.
    await login_user(api_client, "+237699200050")

    clear_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/clear"
    )

    assert clear_response.status_code == 204

    # 9. Alice should no longer see the old message.
    alice_history = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages"
    )

    assert alice_history.status_code == 200
    assert alice_history.json()["messages"] == []
    
    # Alice's conversation list must reflect the cleared history.
    alice_conversations = await api_client.get(
        "/api/v1/conversations",
    )

    assert alice_conversations.status_code == 200

    alice_conversation = next(
        conversation
        for conversation in alice_conversations.json()
        if conversation["id"] == conversation_id
    )

    assert alice_conversation["last_message"] is None
    assert alice_conversation["unread_count"] == 0

    # 10. Bob's history must remain unchanged.
    await login_user(api_client, "+237699200051")

    bob_history_after_clear = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages"
    )

    assert bob_history_after_clear.status_code == 200

    assert [
        message["id"]
        for message in bob_history_after_clear.json()["messages"]
    ] == [message_id]

    # 11. The original message must still exist in the database.
    saved_message_after_clear = await db_session.scalar(
        select(Message).where(
            Message.id == UUID(message_id)
        )
    )

    assert saved_message_after_clear is not None
    assert saved_message_after_clear.deleted_at is None
    
    # Bob sends a new message after Alice cleared the conversation.
    new_message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "This is a new message after clearing."},
    )

    assert new_message_response.status_code == 201

    new_message_id = new_message_response.json()["id"]

    # Alice should see the new message, but not the old one.
    await login_user(api_client, "+237699200050")

    alice_new_history = await api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages",
    )

    assert alice_new_history.status_code == 200

    alice_message_ids = [
        message["id"]
        for message in alice_new_history.json()["messages"]
    ]

    assert alice_message_ids == [new_message_id]
    
async def test_create_group_conversation(
    api_client,
    db_session,
):
    # 1. Register Alice and authenticate her.
    alice = await register_and_login(
        api_client,
        "+237699200100",
        "group_alice",
    )

    # 2. Register Bob and Charlie.
    bob = await register_user(
        api_client,
        "+237699200101",
        "group_bob",
    )

    charlie = await register_user(
        api_client,
        "+237699200102",
        "group_charlie",
    )

    # 3. Alice adds Bob and Charlie as contacts.
    for phone_number in (
        "+237699200101",
        "+237699200102",
    ):
        contact_response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone_number},
        )

        assert contact_response.status_code == 201

    # 4. Alice creates the group.
    response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "description": "Our development team",
            "participant_ids": [
                bob["id"],
                charlie["id"],
            ],
        },
    )

    assert response.status_code == 201

    data = response.json()

    # 5. Verify the group details.
    assert data["type"] == "group"
    assert data["title"] == "Engineering Team"
    assert data["description"] == "Our development team"
    assert data["created_by_id"] == alice["id"]

    # 6. Verify participant identities and roles.
    participants = {
        participant["id"]: participant["role"]
        for participant in data["participants"]
    }

    assert participants == {
        alice["id"]: "admin",
        bob["id"]: "member",
        charlie["id"]: "member",
    }

    # 7. Verify the group exists in the database.
    conversation = await db_session.get(
        Conversation,
        data["id"],
    )

    assert conversation is not None
    assert conversation.type == "group"

    # 8. Verify all three memberships were persisted.
    memberships = (
        await db_session.scalars(
            select(ConversationMember).where(
                ConversationMember.conversation_id == data["id"],
                ConversationMember.left_at.is_(None),
            )
        )
    ).all()

    assert len(memberships) == 3
    
async def test_create_group_rejects_non_contact(
    api_client,
    db_session,
):
    # 1. Register Alice and authenticate her.
    await register_and_login(
        api_client,
        "+237699200110",
        "group_noncontact_alice",
    )

    # 2. Register Bob, but do not add him as a contact.
    bob = await register_user(
        api_client,
        "+237699200111",
        "group_noncontact_bob",
    )

    # 3. Alice attempts to create a group with Bob.
    response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Unauthorized Group",
            "participant_ids": [bob["id"]],
        },
    )

    # 4. The service should reject the request.
    assert response.status_code == 400

    assert response.json()["detail"] == (
    "All group participants must be active contacts."
    )

    # 5. Verify no group was created.
    group_count = await db_session.scalar(
        select(func.count())
        .select_from(Conversation)
        .where(Conversation.type == "group")
    )

    assert group_count == 0

async def test_create_group_removes_duplicate_participants(
    api_client,
    db_session,
):
    alice = await register_and_login(
        api_client,
        "+237699200120",
        "group_duplicate_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200121",
        "group_duplicate_bob",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200121"},
    )

    assert contact_response.status_code == 201

    response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Duplicate Test",
            "participant_ids": [
                bob["id"],
                bob["id"],
            ],
        },
    )
    
    print("STATUS:", response.status_code)
    print("BODY:", response.json())

    assert response.status_code == 201

    participants = response.json()["participants"]

    participant_ids = [
        participant["id"]
        for participant in participants
    ]
    print("STATUS:", response.status_code)
    print("BODY:", response.json())

    assert len(participant_ids) == 2
    assert len(set(participant_ids)) == 2
    assert alice["id"] in participant_ids
    assert bob["id"] in participant_ids

async def test_create_group_rejects_creator_as_participant(
    api_client,
    db_session,
):
    alice = await register_and_login(
        api_client,
        "+237699200130",
        "group_self_alice",
    )

    response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Self Inclusion Test",
            "participant_ids": [alice["id"]],
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "You cannot add yourself as a group participant."
    )

    group_count = await db_session.scalar(
        select(func.count())
        .select_from(Conversation)
        .where(
            Conversation.type == "group",
            Conversation.created_by_id == alice["id"],
        )
    )

    assert group_count == 0

async def test_create_group_rejects_empty_participant_list(api_client):
    await register_and_login(
        api_client,
        "+237699200140",
        "group_empty_alice",
    )

    response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Empty Group",
            "participant_ids": [],
        },
    )

    assert response.status_code == 422
    

async def test_create_group_rejects_whitespace_only_title(api_client):
    await register_and_login(
        api_client,
        "+237699200150",
        "group_whitespace_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200151",
        "group_whitespace_bob",
    )

    response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "     ",
            "participant_ids": [bob["id"]],
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Group title cannot be empty."
    )

async def test_create_group_rejects_title_over_40_characters(api_client):
    await register_and_login(
        api_client,
        "+237699200160",
        "group_long_title_alice",
    )

    response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "A" * 41,
            "participant_ids": [
                "00000000-0000-0000-0000-000000000001"
            ],
        },
    )

    assert response.status_code == 422

async def test_create_group_rejects_title_over_40_characters(
    api_client,
):
    await register_and_login(
        api_client,
        "+237699200160",
        "group_long_title_alice",
    )

    response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "A" * 41,
            "participant_ids": [
                "00000000-0000-0000-0000-000000000001"
            ],
        },
    )

    assert response.status_code == 422

async def test_create_group_accepts_40_character_title(
    api_client,
):
    await register_and_login(
        api_client,
        "+237699200170",
        "group_max_title_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200171",
        "group_max_title_bob",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200171"},
    )

    assert contact_response.status_code == 201

    title = "A" * 40

    response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": title,
            "participant_ids": [bob["id"]],
        },
    )

    assert response.status_code == 201
    assert response.json()["title"] == title
    
async def test_create_group_rejects_description_over_120_characters(
    api_client,
):
    await register_and_login(
        api_client,
        "+237699200180",
        "group_long_description_alice",
    )

    response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Valid Group",
            "description": "A" * 121,
            "participant_ids": [
                "00000000-0000-0000-0000-000000000001"
            ],
        },
    )

    assert response.status_code == 422

async def test_create_group_accepts_120_character_description(
    api_client,
):
    await register_and_login(
        api_client,
        "+237699200190",
        "group_max_description_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200191",
        "group_max_description_bob",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200191"},
    )

    assert contact_response.status_code == 201

    description = "A" * 120

    response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Valid Group",
            "description": description,
            "participant_ids": [bob["id"]],
        },
    )

    assert response.status_code == 201
    assert response.json()["description"] == description

async def test_create_group_normalizes_whitespace_description(
    api_client,
):
    await register_and_login(
        api_client,
        "+237699200200",
        "group_blank_desc_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200201",
        "group_blank_desc_bob",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200201"},
    )

    assert contact_response.status_code == 201

    response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "description": "     ",
            "participant_ids": [bob["id"]],
        },
    )

    assert response.status_code == 201
    assert response.json()["description"] is None

async def test_create_group_without_description(api_client):
    await register_and_login(
        api_client,
        "+237699200210",
        "group_no_desc_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200211",
        "group_no_desc_bob",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200211"},
    )

    assert contact_response.status_code == 201

    response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Backend Team",
            "participant_ids": [bob["id"]],
        },
    )

    assert response.status_code == 201
    assert response.json()["description"] is None

async def test_create_group_trims_title_whitespace(api_client):
    await register_and_login(
        api_client,
        "+237699200220",
        "group_trim_title_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200221",
        "group_trim_title_bob",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200221"},
    )

    assert contact_response.status_code == 201

    response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "   Engineering Team   ",
            "participant_ids": [bob["id"]],
        },
    )

    assert response.status_code == 201
    assert response.json()["title"] == "Engineering Team"
    

async def test_create_group_trims_description_whitespace(api_client):
    await register_and_login(
        api_client,
        "+237699200230",
        "group_trim_desc_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200231",
        "group_trim_desc_bob",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200231"},
    )
    assert contact_response.status_code == 201

    response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "description": "  Backend development  ",
            "participant_ids": [bob["id"]],
        },
    )

    assert response.status_code == 201
    assert response.json()["description"] == "Backend development"


async def test_create_group_rejects_missing_title(api_client):
    await register_and_login(
        api_client,
        "+237699200240",
        "group_missing_title_alice",
    )

    response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "participant_ids": [
                "00000000-0000-0000-0000-000000000001"
            ],
        },
    )

    assert response.status_code == 422


async def test_create_group_rejects_invalid_participant_uuid(api_client):
    await register_and_login(
        api_client,
        "+237699200250",
        "group_invalid_uuid_alice",
    )

    response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "participant_ids": ["not-a-valid-uuid"],
        },
    )

    assert response.status_code == 422
    
async def test_group_admin_can_update_title(api_client):
    alice = await register_and_login(
        api_client,
        "+237699200260",
        "edit_title_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200261",
        "edit_title_bob",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200261"},
    )
    assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Old Team Name",
            "description": "Engineering team",
            "participant_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = create_response.json()["id"]

    response = await api_client.patch(
        f"/api/v1/conversations/{conversation_id}",
        json={"title": "New Team Name"},
    )

    assert response.status_code == 200
    assert response.json()["title"] == "New Team Name"
    assert response.json()["description"] == "Engineering team"


async def test_group_admin_can_update_description(api_client):
    await register_and_login(
        api_client,
        "+237699200270",
        "edit_desc_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200271",
        "edit_desc_bob",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200271"},
    )
    assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "description": "Old description",
            "participant_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = create_response.json()["id"]

    response = await api_client.patch(
        f"/api/v1/conversations/{conversation_id}",
        json={"description": "New description"},
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Engineering Team"
    assert response.json()["description"] == "New description"


async def test_group_admin_can_update_title_and_description(api_client):
    await register_and_login(
        api_client,
        "+237699200280",
        "edit_both_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200281",
        "edit_both_bob",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200281"},
    )
    assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Old Team",
            "description": "Old description",
            "participant_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = create_response.json()["id"]

    response = await api_client.patch(
        f"/api/v1/conversations/{conversation_id}",
        json={
            "title": "New Team",
            "description": "New description",
        },
    )

    assert response.status_code == 200
    assert response.json()["title"] == "New Team"
    assert response.json()["description"] == "New description"


async def test_group_member_cannot_edit_group(api_client):
    await register_and_login(
        api_client,
        "+237699200290",
        "edit_member_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200291",
        "edit_member_bob",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200291"},
    )
    assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "participant_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = create_response.json()["id"]

    await login_user(api_client, "+237699200291")

    response = await api_client.patch(
        f"/api/v1/conversations/{conversation_id}",
        json={"title": "Unauthorized Update"},
    )

    assert response.status_code == 403


async def test_non_member_cannot_edit_group(api_client):
    await register_and_login(
        api_client,
        "+237699200300",
        "edit_nonmember_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200301",
        "edit_nonmember_bob",
    )

    charlie = await register_user(
        api_client,
        "+237699200302",
        "edit_nonmember_charlie",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200301"},
    )
    assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "participant_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = create_response.json()["id"]

    await login_user(api_client, "+237699200302")

    response = await api_client.patch(
        f"/api/v1/conversations/{conversation_id}",
        json={"title": "Unauthorized Update"},
    )

    assert response.status_code == 403


async def test_group_member_can_leave_and_membership_is_cleared(
    api_client,
    db_session,
):
    await register_and_login(
        api_client,
        "+237699200310",
        "leave_member_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200311",
        "leave_member_bob",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200311"},
    )
    assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "participant_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = UUID(create_response.json()["id"])

    await login_user(api_client, "+237699200311")

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/leave",
    )

    assert response.status_code == 204

    result = await db_session.execute(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conversation_id,
            ConversationMember.user_id == UUID(bob["id"]),
        )
    )
    membership = result.scalar_one()

    assert membership.left_at is not None
    assert membership.cleared_at is not None
    assert membership.left_at == membership.cleared_at


async def test_non_member_cannot_leave_group(api_client, db_session):
    await register_and_login(
        api_client,
        "+237699200320",
        "leave_nonmember_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200321",
        "leave_nonmember_bob",
    )

    await register_user(
        api_client,
        "+237699200322",
        "leave_nonmember_charlie",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200321"},
    )
    assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "participant_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = UUID(create_response.json()["id"])

    await login_user(api_client, "+237699200322")

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/leave",
    )

    assert response.status_code == 403

    conversation = await db_session.get(Conversation, conversation_id)
    assert conversation is not None


async def test_last_active_member_leaving_deletes_group(
    api_client,
    db_session,
):
    await register_and_login(
        api_client,
        "+237699200330",
        "leave_last_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200331",
        "leave_last_bob",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200331"},
    )
    assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Temporary Team",
            "participant_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = UUID(create_response.json()["id"])

    # Bob leaves first, leaving Alice as the only active member.
    await login_user(api_client, "+237699200331")

    bob_leave_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/leave",
    )
    assert bob_leave_response.status_code == 204

    # Alice is now the final active participant.
    await login_user(api_client, "+237699200330")

    alice_leave_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/leave",
    )
    assert alice_leave_response.status_code == 204

    conversation = await db_session.get(Conversation, conversation_id)
    assert conversation is None


async def test_leaving_admin_promotes_oldest_active_member(
    api_client,
    db_session,
):
    await register_and_login(
        api_client,
        "+237699200340",
        "leave_admin_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200341",
        "leave_admin_bob",
    )

    charlie = await register_user(
        api_client,
        "+237699200342",
        "leave_admin_charlie",
    )

    for phone_number in ["+237699200341", "+237699200342"]:
        contact_response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone_number},
        )
        assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Admin Succession Team",
            "participant_ids": [bob["id"], charlie["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = UUID(create_response.json()["id"])
    
    # Explicitly establish Bob as the oldest group member.
    await db_session.execute(
        update(ConversationMember)
        .where(
            ConversationMember.conversation_id == conversation_id,
            ConversationMember.user_id == UUID(bob["id"]),
        )
        .values(
            joined_at=func.now() - timedelta(minutes=2),
        )
    )

    # Charlie joined one minute after Bob.
    await db_session.execute(
        update(ConversationMember)
        .where(
            ConversationMember.conversation_id == conversation_id,
            ConversationMember.user_id == UUID(charlie["id"]),
        )
        .values(
            joined_at=func.now() - timedelta(minutes=1),
        )
    )

    await db_session.flush()

    # Alice is the only admin, so her departure must promote Bob.
    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/leave",
    )
    assert response.status_code == 204

    result = await db_session.execute(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conversation_id,
            ConversationMember.left_at.is_(None),
        )
    )
    memberships = result.scalars().all()

    roles = {
        str(membership.user_id): membership.role
        for membership in memberships
    }

    assert roles[str(UUID(bob["id"]))] == "admin"
    assert roles[str(UUID(charlie["id"]))] == "member"


async def test_leaving_admin_does_not_promote_member_when_another_admin_exists(
    api_client,
    db_session,
):
    await register_and_login(
        api_client,
        "+237699200350",
        "leave_two_admins_alice",
    )

    bob = await register_user(
        api_client,
        "+237699200351",
        "leave_two_admins_bob",
    )

    charlie = await register_user(
        api_client,
        "+237699200352",
        "leave_two_admins_charlie",
    )

    for phone_number in ["+237699200351", "+237699200352"]:
        contact_response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone_number},
        )
        assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Two Admins Team",
            "participant_ids": [bob["id"], charlie["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = UUID(create_response.json()["id"])

    # Alice promotes Bob, giving the group two admins.
    promote_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/members/{bob['id']}/admin",
    )
    assert promote_response.status_code == 204

    # Alice leaves. Bob should remain admin; Charlie should remain a member.
    leave_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/leave",
    )
    assert leave_response.status_code == 204

    result = await db_session.execute(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conversation_id,
            ConversationMember.left_at.is_(None),
        )
    )
    memberships = result.scalars().all()

    roles = {
        str(membership.user_id): membership.role
        for membership in memberships
    }

    assert roles[str(UUID(bob["id"]))] == "admin"
    assert roles[str(UUID(charlie["id"]))] == "member"
    

async def test_add_group_members_deduplicates_user_ids(
    api_client,
    db_session,
):
    await register_and_login(
        api_client, "+237699200390", "add_duplicate_alice"
    )

    bob = await register_user(
        api_client, "+237699200391", "add_duplicate_bob"
    )

    charlie = await register_user(
        api_client, "+237699200392", "add_duplicate_charlie"
    )

    for phone in ["+237699200391", "+237699200392"]:
        contact_response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone},
        )
        assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "participant_ids": [charlie["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = UUID(create_response.json()["id"])

    # Bob is a contact but is not yet a group member.
    # Submit his ID three times.
    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/members",
        json={
            "user_ids": [
                bob["id"],
                bob["id"],
                bob["id"],
            ]
        },
    )

    assert response.status_code == 200
    result = response.json()

    bob_id = str(UUID(bob["id"]))

    assert result["added_user_ids"] == [bob_id]
    assert result["restored_user_ids"] == []
    assert result["skipped_user_ids"] == []

    query = await db_session.execute(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conversation_id,
            ConversationMember.user_id == UUID(bob["id"]),
            ConversationMember.left_at.is_(None),
        )
    )

    memberships = query.scalars().all()

    assert len(memberships) == 1



async def test_group_admin_can_add_contact(api_client, db_session):
    await register_and_login(
        api_client, "+237699200380", "add_contact_alice"
    )

    bob = await register_user(
        api_client, "+237699200381", "add_contact_bob"
    )
    charlie = await register_user(
        api_client, "+237699200382", "add_contact_charlie"
    )

    for phone in ["+237699200381", "+237699200382"]:
        contact_response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone},
        )
    assert contact_response.status_code == 201
    assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "participant_ids": [charlie["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = UUID(create_response.json()["id"])

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/members",
        json={"user_ids": [bob["id"]]},
    )

    assert response.status_code == 200
    result = response.json()

    assert result["added_user_ids"] == [str(UUID(bob["id"]))]
    assert result["restored_user_ids"] == []
    assert result["skipped_user_ids"] == []


async def test_regular_group_member_cannot_add_members(
    api_client,
):
    await register_and_login(
        api_client, "+237699200383", "add_member_alice"
    )

    bob = await register_user(
        api_client, "+237699200384", "add_member_bob"
    )
    charlie = await register_user(
        api_client, "+237699200385", "add_member_charlie"
    )
    dave = await register_user(
        api_client, "+237699200386", "add_member_dave"
    )

    for phone in ["+237699200384", "+237699200385"]:
        contact_response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone},
        )
        assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "participant_ids": [bob["id"], charlie["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = UUID(create_response.json()["id"])

    # Switch to Bob, who is a regular group member.
    await login_user(api_client, "+237699200384")

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/members",
        json={"user_ids": [dave["id"]]},
    )

    assert response.status_code == 403


async def test_add_group_members_skips_non_contacts(
    api_client,
):
    await register_and_login(
        api_client, "+237699200387", "skip_contact_alice"
    )

    bob = await register_user(
        api_client, "+237699200388", "skip_contact_bob"
    )
    charlie = await register_user(
        api_client, "+237699200389", "skip_contact_charlie"
    )
    dave = await register_user(
        api_client, "+237699200393", "skip_contact_dave"
    )

    for phone in ["+237699200388", "+237699200393"]:
        contact_response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone},
        )
    assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "participant_ids": [dave["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = UUID(create_response.json()["id"])

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/members",
        json={"user_ids": [bob["id"], charlie["id"]]},
    )

    assert response.status_code == 200
    result = response.json()

    assert result["added_user_ids"] == [str(UUID(bob["id"]))]
    assert result["restored_user_ids"] == []
    assert result["skipped_user_ids"] == [str(UUID(charlie["id"]))]


async def test_add_group_members_restores_departed_member(
    api_client,
    db_session,
):
    await register_and_login(
        api_client, "+237699200394", "restore_member_alice"
    )

    bob = await register_user(
        api_client, "+237699200395", "restore_member_bob"
    )
    charlie = await register_user(
        api_client, "+237699200396", "restore_member_charlie"
    )

    for phone in ["+237699200395", "+237699200396"]:
        contact_response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone},
        )
        assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "participant_ids": [bob["id"], charlie["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = UUID(create_response.json()["id"])
    bob_id = UUID(bob["id"])

    # Bob leaves the group.
    await login_user(api_client, "+237699200395")

    leave_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/leave"
    )
    assert leave_response.status_code == 204

    # Alice adds Bob again.
    await login_user(api_client, "+237699200394")

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/members",
        json={"user_ids": [str(bob_id)]},
    )

    assert response.status_code == 200
    result = response.json()

    assert result["added_user_ids"] == [str(bob_id)]
    assert result["restored_user_ids"] == [str(bob_id)]
    assert result["skipped_user_ids"] == []

    query = await db_session.execute(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conversation_id,
            ConversationMember.user_id == bob_id,
        )
    )
    membership = query.scalar_one()

    assert membership.left_at is None
    assert membership.role == "member"
    assert membership.cleared_at is not None


async def test_admin_cannot_remove_themselves(
    api_client,
    db_session,
):
    alice = await register_and_login(
        api_client, "+237699200410", "remove_self_alice"
    )

    # Create a group with a real contact.
    bob = await register_user(
        api_client, "+237699200411", "remove_self_bob"
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200411"},
    )
    assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "participant_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = UUID(create_response.json()["id"])

    # Resolve Alice's ID from the group response.
    alice_id = UUID(
        next(
            participant["id"]
            for participant in create_response.json()["participants"]
            if participant["role"] == "admin"
        )
    )

    response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/members/{alice_id}"
    )

    assert response.status_code == 403

    query = await db_session.execute(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conversation_id,
            ConversationMember.user_id == alice_id,
        )
    )
    membership = query.scalar_one()

    assert membership.left_at is None
    assert membership.role == "admin"


async def test_group_admin_can_remove_regular_member(
    api_client,
    db_session,
):
    await register_and_login(
        api_client, "+237699200400", "remove_admin_alice"
    )

    bob = await register_user(
        api_client, "+237699200401", "remove_admin_bob"
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200401"},
    )
    assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "participant_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = UUID(create_response.json()["id"])
    bob_id = UUID(bob["id"])

    response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/members/{bob_id}"
    )

    assert response.status_code == 204

    query = await db_session.execute(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conversation_id,
            ConversationMember.user_id == bob_id,
        )
    )
    membership = query.scalar_one()

    assert membership.left_at is not None
    assert membership.cleared_at is not None


async def test_regular_group_member_cannot_remove_someone(
    api_client,
):
    await register_and_login(
        api_client, "+237699200402", "remove_member_alice"
    )

    bob = await register_user(
        api_client, "+237699200403", "remove_member_bob"
    )
    charlie = await register_user(
        api_client, "+237699200404", "remove_member_charlie"
    )

    for phone in ["+237699200403", "+237699200404"]:
        contact_response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone},
        )
        assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "participant_ids": [bob["id"], charlie["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = UUID(create_response.json()["id"])

    await login_user(api_client, "+237699200403")

    response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/members/{charlie['id']}"
    )

    assert response.status_code == 403


async def test_regular_admin_cannot_remove_another_admin(
    api_client,
):
    await register_and_login(
        api_client, "+237699200405", "remove_admin_owner"
    )

    bob = await register_user(
        api_client, "+237699200406", "remove_admin_promoted"
    )
    charlie = await register_user(
        api_client, "+237699200407", "remove_admin_target"
    )

    for phone in ["+237699200406", "+237699200407"]:
        contact_response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone},
        )
        assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "participant_ids": [bob["id"], charlie["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = UUID(create_response.json()["id"])

    for user_id in [bob["id"], charlie["id"]]:
        promote_response = await api_client.post(
            f"/api/v1/conversations/{conversation_id}/members/{user_id}/admin"
        )
        assert promote_response.status_code == 204

    await login_user(api_client, "+237699200406")

    response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/members/{charlie['id']}"
    )

    assert response.status_code == 403


async def test_original_creator_can_remove_another_admin(
    api_client,
    db_session,
):
    await register_and_login(
        api_client, "+237699200408", "remove_creator_alice"
    )

    bob = await register_user(
        api_client, "+237699200409", "remove_creator_bob"
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200409"},
    )
    assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "participant_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = UUID(create_response.json()["id"])
    bob_id = UUID(bob["id"])

    promote_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/members/{bob_id}/admin"
    )
    assert promote_response.status_code == 204

    response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/members/{bob_id}"
    )

    assert response.status_code == 204

    query = await db_session.execute(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conversation_id,
            ConversationMember.user_id == bob_id,
        )
    )
    membership = query.scalar_one()

    assert membership.left_at is not None
    assert membership.cleared_at is not None


async def test_group_admin_can_promote_regular_member(
    api_client,
    db_session,
):
    await register_and_login(
        api_client, "+237699200420", "promote_admin_alice"
    )

    bob = await register_user(
        api_client, "+237699200421", "promote_admin_bob"
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200421"},
    )
    assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "participant_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = UUID(create_response.json()["id"])
    bob_id = UUID(bob["id"])

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/members/{bob_id}/admin"
    )

    assert response.status_code == 204

    query = await db_session.execute(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conversation_id,
            ConversationMember.user_id == bob_id,
        )
    )
    membership = query.scalar_one()

    assert membership.role == "admin"


async def test_regular_group_member_cannot_promote_someone(
    api_client,
):
    await register_and_login(
        api_client, "+237699200422", "promote_member_alice"
    )

    bob = await register_user(
        api_client, "+237699200423", "promote_member_bob"
    )
    charlie = await register_user(
        api_client, "+237699200424", "promote_member_charlie"
    )

    for phone in ["+237699200423", "+237699200424"]:
        contact_response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone},
        )
        assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "participant_ids": [bob["id"], charlie["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = UUID(create_response.json()["id"])

    await login_user(api_client, "+237699200423")

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/members/{charlie['id']}/admin"
    )

    assert response.status_code == 403


async def test_admin_cannot_promote_another_admin(
    api_client,
):
    await register_and_login(
        api_client, "+237699200425", "promote_existing_alice"
    )

    bob = await register_user(
        api_client, "+237699200426", "promote_existing_bob"
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200426"},
    )
    assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "participant_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = UUID(create_response.json()["id"])
    bob_id = UUID(bob["id"])

    first_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/members/{bob_id}/admin"
    )
    assert first_response.status_code == 204

    second_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/members/{bob_id}/admin"
    )

    assert second_response.status_code == 403


async def test_admin_cannot_promote_non_member(
    api_client,
):
    await register_and_login(
        api_client, "+237699200427", "promote_nonmember_alice"
    )

    bob = await register_user(
        api_client, "+237699200428", "promote_nonmember_bob"
    )
    charlie = await register_user(
        api_client, "+237699200429", "promote_nonmember_charlie"
    )

    for phone in ["+237699200428", "+237699200429"]:
        contact_response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone},
        )
        assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "participant_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = UUID(create_response.json()["id"])

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/members/{charlie['id']}/admin"
    )

    assert response.status_code == 403


async def test_promotion_records_promoting_admin(
    api_client,
    db_session,
):
    await register_and_login(
        api_client, "+237699200430", "promotion_record_alice"
    )

    bob = await register_user(
        api_client, "+237699200431", "promotion_record_bob"
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200431"},
    )
    assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Engineering Team",
            "participant_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = UUID(create_response.json()["id"])
    bob_id = UUID(bob["id"])

    # The creator is the admin performing the promotion.
    creator_id = UUID(create_response.json()["created_by_id"])

    response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/members/{bob_id}/admin"
    )

    assert response.status_code == 204

    query = await db_session.execute(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conversation_id,
            ConversationMember.user_id == bob_id,
        )
    )
    membership = query.scalar_one()

    assert membership.role == "admin"
    assert membership.promoted_by_id == creator_id


async def test_group_creator_can_demote_an_admin(api_client, db_session):
    alice = await register_and_login(
        api_client, "+237699200432", "alice_demote_creator"
    )
    bob = await register_user(
        api_client, "+237699200433", "bob_demote_creator"
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200433"},
    )
    assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Creator demotion",
            "participant_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = create_response.json()["id"]

    promote_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/members/{bob['id']}/admin"
    )
    assert promote_response.status_code == 204

    demote_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/members/{bob['id']}/admin"
    )

    assert demote_response.status_code == 204


async def test_admin_can_demote_member_they_promoted(api_client, db_session):
    alice = await register_and_login(
        api_client, "+237699200434", "alice_personal_demote"
    )
    bob = await register_user(
        api_client, "+237699200435", "bob_personal_demote"
    )
    charlie = await register_user(
        api_client, "+237699200436", "charlie_personal_demote"
    )

    for phone_number in ["+237699200435", "+237699200436"]:
        contact_response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone_number},
        )
        assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Personal promoter",
            "participant_ids": [bob["id"], charlie["id"]],
        },
    )
    conversation_id = create_response.json()["id"]

# Alice promotes Bob to admin.
    promote_bob_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/members/{bob['id']}/admin"
    )
    assert promote_bob_response.status_code == 204

    # Bob is now an admin and can promote Charlie.
    await login_user(api_client, "+237699200435")

    promote_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/members/{charlie['id']}/admin"
    )
    assert promote_response.status_code == 204

    demote_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/members/{charlie['id']}/admin"
    )

    assert demote_response.status_code == 204


async def test_admin_cannot_demote_admin_they_did_not_promote(api_client):
    alice = await register_and_login(
        api_client, "+237699200437", "alice_unrelated_demote"
    )
    bob = await register_user(
        api_client, "+237699200438", "bob_unrelated_demote"
    )
    dave = await register_user(
        api_client, "+237699200439", "dave_unrelated_demote"
    )

    for phone_number in ["+237699200438", "+237699200439"]:
        contact_response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone_number},
        )
        assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Unrelated promoters",
            "participant_ids": [bob["id"], dave["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = create_response.json()["id"]

    for user_id in [bob["id"], dave["id"]]:
        promote_response = await api_client.post(
            f"/api/v1/conversations/{conversation_id}/members/{user_id}/admin"
        )
        assert promote_response.status_code == 204

    await login_user(api_client, "+237699200439")

    demote_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/members/{bob['id']}/admin"
    )

    assert demote_response.status_code == 403


async def test_former_admin_cannot_demote_admin_they_promoted(api_client):
    alice = await register_and_login(
        api_client, "+237699200440", "alice_former_promoter"
    )
    bob = await register_user(
        api_client, "+237699200441", "bob_former_promoter"
    )
    charlie = await register_user(
        api_client, "+237699200442", "charlie_former_promoter"
    )
    dave = await register_user(
        api_client, "+237699200443", "dave_former_promoter"
    )

    for phone_number in [
        "+237699200441",
        "+237699200442",
        "+237699200443",
    ]:
        contact_response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone_number},
        )
        assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Former promoter",
            "participant_ids": [bob["id"], charlie["id"], dave["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = create_response.json()["id"]

    # Alice promotes Bob and Dave.
    for user_id in [bob["id"], dave["id"]]:
        promote_response = await api_client.post(
            f"/api/v1/conversations/{conversation_id}/members/{user_id}/admin"
        )
        assert promote_response.status_code == 204

    # Bob promotes Charlie.
    await login_user(api_client, "+237699200441")

    promote_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/members/{charlie['id']}/admin"
    )
    assert promote_response.status_code == 204

    # Bob leaves. Dave remains an active admin.
    leave_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/leave"
    )
    assert leave_response.status_code == 204

    await login_user(api_client, "+237699200443")

    demote_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/members/{charlie['id']}/admin"
    )

    assert demote_response.status_code == 403


async def test_admin_cannot_demote_themselves(api_client):
    alice = await register_and_login(
        api_client, "+237699200444", "alice_self_demote"
    )
    bob = await register_user(
        api_client, "+237699200445", "bob_self_demote"
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200445"},
    )
    assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Self demotion",
            "participant_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = create_response.json()["id"]

    promote_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/members/{bob['id']}/admin"
    )
    assert promote_response.status_code == 204

    await login_user(api_client, "+237699200445")

    demote_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/members/{bob['id']}/admin"
    )

    assert demote_response.status_code == 403


async def test_demoting_admin_clears_promoted_by_id(api_client, db_session):
    alice = await register_and_login(
        api_client, "+237699200446", "alice_clear_promoter"
    )
    bob = await register_user(
        api_client, "+237699200447", "bob_clear_promoter"
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699200447"},
    )
    assert contact_response.status_code == 201

    create_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Clear promotion record",
            "participant_ids": [bob["id"]],
        },
    )
    assert create_response.status_code == 201

    conversation_id = create_response.json()["id"]

    promote_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/members/{bob['id']}/admin"
    )
    assert promote_response.status_code == 204

    demote_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}/members/{bob['id']}/admin"
    )
    assert demote_response.status_code == 204

    result = await db_session.execute(
        select(ConversationMember).where(
            ConversationMember.conversation_id == UUID(conversation_id),
            ConversationMember.user_id == UUID(bob["id"]),
        )
    )
    membership = result.scalar_one()

    assert membership.role == "member"
    assert membership.promoted_by_id is None
