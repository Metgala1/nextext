
from sqlalchemy import func, select

from app.models.conversation_member import ConversationMember
from app.models.user import User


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