
import asyncio
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from sqlalchemy import delete, select

from app.models.call import Call
from app.models.call_participant import CallParticipant
from app.models.conversation import Conversation
from app.models.conversation_member import ConversationMember
from app.models.user import User
from app.repositories.call_repository import CallRepository
from app.services.call_service import (
    CallAlreadyActiveError,
    CallService,
)
from tests.conftest import TestSessionLocal


@pytest.fixture
async def concurrency_data():
    """Create committed test records visible to independent sessions."""

    users = [
        User(
            username=f"concurrency_{uuid.uuid4().hex[:12]}",
            phone_number=f"+237{uuid.uuid4().int % 10**9:09d}",
            is_active=True,
        )
        for _ in range(6)
    ]

    async with TestSessionLocal() as db:
        db.add_all(users)
        await db.flush()

        alice, bob, charlie, david, eve, frank = users

        pairs = [
            (alice, bob),
            (charlie, bob),
            (david, alice),
            (eve, frank),
        ]

        conversations = [
            Conversation(
                type="direct",
                created_by_id=caller.id,
                user_low_id=min(caller.id, recipient.id),
                user_high_id=max(caller.id, recipient.id),
            )
            for caller, recipient in pairs
        ]

        db.add_all(conversations)
        await db.flush()

        memberships = [
            ConversationMember(
                conversation_id=conversation.id,
                user_id=user.id,
                role="member",
            )
            for conversation, pair in zip(conversations, pairs, strict=True)
            for user in pair
        ]

        db.add_all(memberships)
        await db.commit()

        data = SimpleNamespace(
            alice=alice.id,
            bob=bob.id,
            charlie=charlie.id,
            david=david.id,
            eve=eve.id,
            frank=frank.id,
            alice_bob=conversations[0].id,
            charlie_bob=conversations[1].id,
            david_alice=conversations[2].id,
            eve_frank=conversations[3].id,
        )

    try:
        yield data
    finally:
        async with TestSessionLocal() as db:
            conversation_ids = [
                data.alice_bob,
                data.charlie_bob,
                data.david_alice,
                data.eve_frank,
            ]

            user_ids = [
                data.alice,
                data.bob,
                data.charlie,
                data.david,
                data.eve,
                data.frank,
            ]

            call_ids = select(Call.id).where(
                Call.conversation_id.in_(conversation_ids)
            )

            await db.execute(
                delete(CallParticipant).where(
                    CallParticipant.call_id.in_(call_ids)
                )
            )

            await db.execute(
                delete(Call).where(
                    Call.conversation_id.in_(conversation_ids)
                )
            )

            await db.execute(
                delete(ConversationMember).where(
                    ConversationMember.conversation_id.in_(
                        conversation_ids
                    )
                )
            )

            await db.execute(
                delete(Conversation).where(
                    Conversation.id.in_(conversation_ids)
                )
            )

            await db.execute(
                delete(User).where(User.id.in_(user_ids))
            )

            await db.commit()


async def attempt_call(
    conversation_id,
    caller_id,
    call_type="audio",
):
    """Create a call using an independent test database session."""

    async with TestSessionLocal() as db:
        try:
            call, recipient_id = await CallService.create_call(
                db,
                conversation_id=conversation_id,
                caller_id=caller_id,
                call_type=call_type,
            )

            await db.commit()

            return {
                "success": True,
                "call_id": call.id,
                "recipient_id": recipient_id,
            }

        except CallAlreadyActiveError:
            await db.rollback()
            return {"success": False, "reason": "already_active"}

        except Exception:
            await db.rollback()
            raise


@pytest.mark.asyncio
async def test_concurrent_calls_cannot_use_same_recipient(
    concurrency_data,
):
    data = concurrency_data

    results = await asyncio.gather(
        attempt_call(data.alice_bob, data.alice),
        attempt_call(data.charlie_bob, data.charlie),
    )

    assert sum(result["success"] for result in results) == 1
    assert sum(not result["success"] for result in results) == 1


@pytest.mark.asyncio
async def test_concurrent_calls_cannot_use_same_caller(
    concurrency_data,
):
    data = concurrency_data

    results = await asyncio.gather(
        attempt_call(data.alice_bob, data.alice),
        attempt_call(data.david_alice, data.david),
    )

    assert sum(result["success"] for result in results) == 1
    assert sum(not result["success"] for result in results) == 1


@pytest.mark.asyncio
async def test_concurrent_calls_between_same_users_allow_only_one(
    concurrency_data,
):
    data = concurrency_data

    results = await asyncio.gather(
        attempt_call(data.alice_bob, data.alice),
        attempt_call(data.alice_bob, data.bob),
    )

    assert sum(result["success"] for result in results) == 1
    assert sum(not result["success"] for result in results) == 1


@pytest.mark.asyncio
async def test_unrelated_users_can_create_calls_concurrently(
    concurrency_data,
):
    data = concurrency_data

    results = await asyncio.gather(
        attempt_call(data.alice_bob, data.alice),
        attempt_call(data.eve_frank, data.eve),
    )

    assert all(result["success"] for result in results)


@pytest.mark.asyncio
async def test_new_call_allowed_after_previous_call_ends(
    concurrency_data,
):
    data = concurrency_data

    first = await attempt_call(
        data.alice_bob,
        data.alice,
    )

    assert first["success"]

    async with TestSessionLocal() as db:
        call = await CallRepository.get_by_id(
            db,
            first["call_id"],
        )

        participants = await CallRepository.get_participants(
            db,
            first["call_id"],
        )

        now = datetime.now(UTC)

        call.status = "ended"
        call.started_at = now
        call.ended_at = now

        for participant in participants:
            participant.status = "left"
            participant.joined_at = now
            participant.left_at = now

        await db.commit()

    second = await attempt_call(
        data.alice_bob,
        data.alice,
    )

    assert second["success"]
