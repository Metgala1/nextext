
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

async def create_test_group_call_context(db_session):
    alice = await UserRepository.create(
        db_session,
        username=f"group_call_alice_{uuid.uuid4().hex[:8]}",
        phone_number=f"+237{uuid.uuid4().int % 10**9:09d}",
    )

    bob = await UserRepository.create(
        db_session,
        username=f"group_call_bob_{uuid.uuid4().hex[:8]}",
        phone_number=f"+237{uuid.uuid4().int % 10**9:09d}",
    )

    charlie = await UserRepository.create(
        db_session,
        username=f"group_call_charlie_{uuid.uuid4().hex[:8]}",
        phone_number=f"+237{uuid.uuid4().int % 10**9:09d}",
    )

    conversation = await ConversationRepository.create_group(
        db_session,
        created_by_id=alice.id,
        title="Group Call Test",
        description=None,
    )

    db_session.add_all([
        ConversationMember(
            conversation_id=conversation.id,
            user_id=alice.id,
            role="admin",
        ),
        ConversationMember(
            conversation_id=conversation.id,
            user_id=bob.id,
        ),
        ConversationMember(
            conversation_id=conversation.id,
            user_id=charlie.id,
        ),
    ])

    await db_session.flush()

    return alice, bob, charlie, conversation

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


@pytest.mark.asyncio
async def test_create_group_call_starts_immediately(db_session):
    alice, bob, charlie, conversation = (
        await create_test_group_call_context(db_session)
    )

    call = await CallRepository.create_group_call(
        db_session,
        conversation_id=conversation.id,
        initiator_id=alice.id,
        invited_user_ids=[bob.id, charlie.id],
        call_type="audio",
    )

    assert call.conversation_id == conversation.id
    assert call.initiator_id == alice.id
    assert call.call_type == "audio"
    assert call.status == "ongoing"
    assert call.started_at is not None
    assert call.ended_at is None


@pytest.mark.asyncio
async def test_create_group_call_marks_initiator_as_joined(db_session):
    alice, bob, charlie, conversation = (
        await create_test_group_call_context(db_session)
    )

    call = await CallRepository.create_group_call(
        db_session,
        conversation_id=conversation.id,
        initiator_id=alice.id,
        invited_user_ids=[bob.id, charlie.id],
        call_type="video",
    )

    result = await db_session.execute(
        select(CallParticipant).where(
            CallParticipant.call_id == call.id,
            CallParticipant.user_id == alice.id,
        )
    )

    initiator = result.scalar_one()

    assert initiator.status == "joined"
    assert initiator.joined_at is not None
    assert initiator.left_at is None


@pytest.mark.asyncio
async def test_create_group_call_marks_invitees_as_ringing(db_session):
    alice, bob, charlie, conversation = (
        await create_test_group_call_context(db_session)
    )

    call = await CallRepository.create_group_call(
        db_session,
        conversation_id=conversation.id,
        initiator_id=alice.id,
        invited_user_ids=[bob.id, charlie.id],
        call_type="audio",
    )

    result = await db_session.execute(
        select(CallParticipant).where(
            CallParticipant.call_id == call.id,
        )
    )

    participants = {
        participant.user_id: participant
        for participant in result.scalars().all()
    }

    assert participants[bob.id].status == "ringing"
    assert participants[bob.id].joined_at is None

    assert participants[charlie.id].status == "ringing"
    assert participants[charlie.id].joined_at is None


@pytest.mark.asyncio
async def test_create_group_call_removes_duplicate_invitees_and_initiator(
    db_session,
):
    alice, bob, charlie, conversation = (
        await create_test_group_call_context(db_session)
    )

    call = await CallRepository.create_group_call(
        db_session,
        conversation_id=conversation.id,
        initiator_id=alice.id,
        invited_user_ids=[
            alice.id,
            bob.id,
            bob.id,
            charlie.id,
            charlie.id,
        ],
        call_type="audio",
    )

    result = await db_session.execute(
        select(CallParticipant).where(
            CallParticipant.call_id == call.id,
        )
    )

    participants = result.scalars().all()

    assert len(participants) == 3
    assert {participant.user_id for participant in participants} == {
        alice.id,
        bob.id,
        charlie.id,
    }


@pytest.mark.asyncio
async def test_create_group_call_allows_no_invitees(db_session):
    alice, _, _, conversation = (
        await create_test_group_call_context(db_session)
    )

    call = await CallRepository.create_group_call(
        db_session,
        conversation_id=conversation.id,
        initiator_id=alice.id,
        invited_user_ids=[],
        call_type="audio",
    )

    result = await db_session.execute(
        select(CallParticipant).where(
            CallParticipant.call_id == call.id,
        )
    )

    participants = result.scalars().all()

    assert len(participants) == 1
    assert participants[0].user_id == alice.id
    assert participants[0].status == "joined"
    assert call.status == "ongoing"
    

@pytest.mark.asyncio
async def test_get_users_with_active_calls_returns_busy_members(
    db_session,
):
    alice, bob, charlie, conversation = (
        await create_test_group_call_context(db_session)
    )

    await CallRepository.create_group_call(
        db_session,
        conversation_id=conversation.id,
        initiator_id=alice.id,
        invited_user_ids=[bob.id, charlie.id],
        call_type="audio",
    )

    busy_user_ids = await CallRepository.get_users_with_active_calls(
        db_session,
        [alice.id, bob.id, charlie.id],
    )

    assert busy_user_ids == {alice.id, bob.id, charlie.id}
    

@pytest.mark.asyncio
async def test_get_users_with_active_calls_ignores_ended_calls(
    db_session,
):
    alice, bob, _, conversation = (
        await create_test_group_call_context(db_session)
    )

    call = await CallRepository.create_group_call(
        db_session,
        conversation_id=conversation.id,
        initiator_id=alice.id,
        invited_user_ids=[bob.id],
        call_type="audio",
    )

    call.status = "ended"
    await db_session.flush()

    busy_user_ids = await CallRepository.get_users_with_active_calls(
        db_session,
        [alice.id, bob.id],
    )

    assert busy_user_ids == set()
    
@pytest.mark.asyncio
async def test_get_users_with_active_calls_ignores_inactive_participants(
    db_session,
):
    alice, bob, charlie, conversation = (
        await create_test_group_call_context(db_session)
    )

    await CallRepository.create_group_call(
        db_session,
        conversation_id=conversation.id,
        initiator_id=alice.id,
        invited_user_ids=[bob.id, charlie.id],
        call_type="audio",
    )

    participants = await CallRepository.get_participants(
        db_session,
        (
            await CallRepository.get_active_call_for_conversation(
                db_session,
                conversation.id,
            )
        ).id,
    )

    for participant in participants:
        if participant.user_id == bob.id:
            participant.status = "left"
        elif participant.user_id == charlie.id:
            participant.status = "missed"

    await db_session.flush()

    busy_user_ids = await CallRepository.get_users_with_active_calls(
        db_session,
        [alice.id, bob.id, charlie.id],
    )

    assert busy_user_ids == {alice.id}
    
@pytest.mark.asyncio
async def test_get_users_with_active_calls_returns_empty_set_for_empty_input(
    db_session,
):
    busy_user_ids = await CallRepository.get_users_with_active_calls(
        db_session,
        [],
    )

    assert busy_user_ids == set()
    
@pytest.mark.asyncio
async def test_get_active_call_for_conversation(
    db_session,
):
    alice, bob, _, conversation = (
        await create_test_group_call_context(db_session)
    )

    call = await CallRepository.create_group_call(
        db_session,
        conversation_id=conversation.id,
        initiator_id=alice.id,
        invited_user_ids=[bob.id],
        call_type="video",
    )

    active_call = await CallRepository.get_active_call_for_conversation(
        db_session,
        conversation.id,
    )

    assert active_call is not None
    assert active_call.id == call.id

    call.status = "ended"
    await db_session.flush()

    active_call = await CallRepository.get_active_call_for_conversation(
        db_session,
        conversation.id,
    )

    assert active_call is None