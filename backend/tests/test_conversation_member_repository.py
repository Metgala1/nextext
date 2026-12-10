import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.models.conversation_member import ConversationMember
from app.repositories.conversation_member_repository import (
    ConversationMemberRepository,
)
from tests.helpers import register_and_login, register_user


async def test_advance_last_read_at(api_client, db_session):
    # Create Alice and Bob.
    await register_and_login(
        api_client,
        "+237699300421",
        "read_position_alice",
    )

    bob_data = await register_user(
        api_client,
        "+237699300422",
        "read_position_bob",
    )

    # Alice adds Bob as a contact.
    response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300422"},
    )
    assert response.status_code == 201

    # Create their direct conversation.
    response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob_data["id"]},
    )
    assert response.status_code == 200

    conversation_id = uuid.UUID(response.json()["id"])
    bob_id = uuid.UUID(bob_data["id"])

    # Retrieve Bob's membership.
    result = await db_session.execute(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conversation_id,
            ConversationMember.user_id == bob_id,
        )
    )

    membership = result.scalar_one()
    assert membership.last_read_at is None

    first_read_at = datetime.now(UTC)
    second_read_at = first_read_at + timedelta(minutes=1)

    # First read position.
    updated = await ConversationMemberRepository.advance_last_read_at(
        db_session,
        conversation_id=conversation_id,
        user_id=bob_id,
        read_at=first_read_at,
    )

    assert updated is not None
    assert updated.last_read_at == first_read_at

    # A newer read position should advance the cursor.
    updated = await ConversationMemberRepository.advance_last_read_at(
        db_session,
        conversation_id=conversation_id,
        user_id=bob_id,
        read_at=second_read_at,
    )

    assert updated is not None
    assert updated.last_read_at == second_read_at

    # An older timestamp must not move the cursor backwards.
    updated = await ConversationMemberRepository.advance_last_read_at(
        db_session,
        conversation_id=conversation_id,
        user_id=bob_id,
        read_at=first_read_at,
    )

    assert updated is not None
    assert updated.last_read_at == second_read_at

    # An inactive member must not advance their read position.
    await ConversationMemberRepository.mark_as_left(
        db_session,
        conversation_id,
        bob_id,
    )

    updated = await ConversationMemberRepository.advance_last_read_at(
        db_session,
        conversation_id=conversation_id,
        user_id=bob_id,
        read_at=second_read_at + timedelta(minutes=1),
    )

    assert updated is None
    
async def test_set_mute_status_is_per_user(api_client, db_session):
    # Create Alice and Bob.
    alice_data = await register_and_login(
        api_client,
        "+237699300431",
        "mute_alice",
    )

    bob_data = await register_user(
        api_client,
        "+237699300432",
        "mute_bob",
    )

    # Alice adds Bob as a contact.
    response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300432"},
    )
    assert response.status_code == 201

    # Create their direct conversation.
    response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob_data["id"]},
    )
    assert response.status_code == 200

    conversation_id = uuid.UUID(response.json()["id"])
    alice_id = uuid.UUID(alice_data["id"])
    bob_id = uuid.UUID(bob_data["id"])

    # Both memberships should start unmuted.
    alice_membership = await ConversationMemberRepository.get_membership(
        db_session, conversation_id, alice_id
    )
    bob_membership = await ConversationMemberRepository.get_membership(
        db_session, conversation_id, bob_id
    )

    assert alice_membership.is_muted is False
    assert bob_membership.is_muted is False

    # Alice mutes the conversation.
    updated = await ConversationMemberRepository.set_mute_status(
        db_session,
        conversation_id=conversation_id,
        user_id=alice_id,
        is_muted=True,
    )

    assert updated is not None
    assert updated.is_muted is True

    # Bob's mute preference must remain unchanged.
    await db_session.refresh(bob_membership)
    assert bob_membership.is_muted is False

    # Alice unmutes the conversation.
    updated = await ConversationMemberRepository.set_mute_status(
        db_session,
        conversation_id=conversation_id,
        user_id=alice_id,
        is_muted=False,
    )

    assert updated is not None
    assert updated.is_muted is False
    
async def test_cannot_mute_inactive_membership(api_client, db_session):
    await register_and_login(
        api_client,
        "+237699300441",
        "inactive_mute_alice",
    )

    bob_data = await register_user(
        api_client,
        "+237699300442",
        "inactive_mute_bob",
    )

    response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300442"},
    )
    assert response.status_code == 201

    response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob_data["id"]},
    )
    assert response.status_code == 200

    conversation_id = uuid.UUID(response.json()["id"])
    bob_id = uuid.UUID(bob_data["id"])

    await ConversationMemberRepository.mark_as_left(
        db_session,
        conversation_id,
        bob_id,
    )

    updated = await ConversationMemberRepository.set_mute_status(
        db_session,
        conversation_id=conversation_id,
        user_id=bob_id,
        is_muted=True,
    )

    assert updated is None
    
