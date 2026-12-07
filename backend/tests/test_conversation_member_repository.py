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