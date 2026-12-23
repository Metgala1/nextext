
import uuid

import pytest
from sqlalchemy import select

from app.models.call_participant import CallParticipant
from app.models.conversation_member import ConversationMember
from app.repositories.call_repository import CallRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.user_repository import UserRepository


async def create_test_call_context(db_session):
    alice = await UserRepository.create(
        db_session,
        username=f"call_alice_{uuid.uuid4().hex[:8]}",
        phone_number=f"+237{uuid.uuid4().int % 10**9:09d}",
    )

    bob = await UserRepository.create(
        db_session,
        username=f"call_bob_{uuid.uuid4().hex[:8]}",
        phone_number=f"+237{uuid.uuid4().int % 10**9:09d}",
    )

    conversation = await ConversationRepository.create_direct(
        db_session,
        created_by_id=alice.id,
        user_low_id=min(alice.id, bob.id),
        user_high_id=max(alice.id, bob.id),
    )

    db_session.add_all([
        ConversationMember(
            conversation_id=conversation.id,
            user_id=alice.id,
        ),
        ConversationMember(
            conversation_id=conversation.id,
            user_id=bob.id,
        ),
    ])

    await db_session.flush()

    return alice, bob, conversation


@pytest.mark.asyncio
async def test_create_audio_call(db_session):
    alice, bob, conversation = await create_test_call_context(
        db_session
    )

    call = await CallRepository.create(
        db_session,
        conversation_id=conversation.id,
        initiator_id=alice.id,
        recipient_id=bob.id,
        call_type="audio",
    )

    assert call.call_type == "audio"
    assert call.status == "ringing"
    assert call.initiator_id == alice.id
    assert call.conversation_id == conversation.id


@pytest.mark.asyncio
async def test_create_video_call(db_session):
    alice, bob, conversation = await create_test_call_context(
        db_session
    )

    call = await CallRepository.create(
        db_session,
        conversation_id=conversation.id,
        initiator_id=alice.id,
        recipient_id=bob.id,
        call_type="video",
    )

    assert call.call_type == "video"
    assert call.status == "ringing"


@pytest.mark.asyncio
async def test_create_call_adds_exactly_two_participants(db_session):
    alice, bob, conversation = await create_test_call_context(
        db_session
    )

    call = await CallRepository.create(
        db_session,
        conversation_id=conversation.id,
        initiator_id=alice.id,
        recipient_id=bob.id,
        call_type="audio",
    )

    result = await db_session.execute(
        select(CallParticipant).where(
            CallParticipant.call_id == call.id
        )
    )

    participants = result.scalars().all()

    assert len(participants) == 2
    assert {participant.user_id for participant in participants} == {
        alice.id,
        bob.id,
    }


@pytest.mark.asyncio
async def test_create_call_sets_correct_participant_statuses(db_session):
    alice, bob, conversation = await create_test_call_context(
        db_session
    )

    call = await CallRepository.create(
        db_session,
        conversation_id=conversation.id,
        initiator_id=alice.id,
        recipient_id=bob.id,
        call_type="audio",
    )

    result = await db_session.execute(
        select(CallParticipant).where(
            CallParticipant.call_id == call.id
        )
    )

    participants = {
        participant.user_id: participant
        for participant in result.scalars().all()
    }

    assert participants[alice.id].status == "joined"
    assert participants[alice.id].joined_at is not None

    assert participants[bob.id].status == "ringing"
    assert participants[bob.id].joined_at is None


@pytest.mark.asyncio
async def test_new_ringing_call_has_no_start_or_end_timestamp(db_session):
    alice, bob, conversation = await create_test_call_context(
        db_session
    )

    call = await CallRepository.create(
        db_session,
        conversation_id=conversation.id,
        initiator_id=alice.id,
        recipient_id=bob.id,
        call_type="audio",
    )

    assert call.status == "ringing"
    assert call.started_at is None
    assert call.ended_at is None
