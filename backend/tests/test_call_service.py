
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

from datetime import UTC, datetime

from app.services.call_service import (
    CallNotFoundError,
)

import pytest

from app.repositories.call_repository import CallRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.user_block_repository import UserBlockRepository
from app.repositories.user_repository import UserRepository
from app.services.call_service import (
    CallNotAllowedError,
    CallService,
    CallUserUnavailableError,
)
from app.services.conversation_authorization_service import (
    ConversationAuthorizationService,
)


@pytest.fixture
def call_service_dependencies(monkeypatch):
    caller_id = uuid.uuid4()
    recipient_id = uuid.uuid4()
    conversation_id = uuid.uuid4()

    conversation = SimpleNamespace(
        id=conversation_id,
        type="direct",
        user_low_id=min(caller_id, recipient_id),
        user_high_id=max(caller_id, recipient_id),
    )

    caller = SimpleNamespace(
        id=caller_id,
        is_active=True,
    )
    recipient = SimpleNamespace(
        id=recipient_id,
        is_active=True,
    )

    authorization_mock = AsyncMock()
    conversation_mock = AsyncMock(return_value=conversation)
    users_mock = AsyncMock(side_effect=[caller, recipient])

    locked_users_mock = AsyncMock(
        return_value=[caller, recipient]
    )

    block_mock = AsyncMock(return_value=False)

    created_call = SimpleNamespace(
        id=uuid.uuid4(),
        status="ringing",
    )
    create_mock = AsyncMock(return_value=created_call)

    monkeypatch.setattr(
        ConversationAuthorizationService,
        "require_active_membership",
        authorization_mock,
    )
    monkeypatch.setattr(
        ConversationRepository,
        "get_by_id",
        conversation_mock,
    )
    monkeypatch.setattr(
        UserRepository,
        "get_by_id",
        users_mock,
    )
    monkeypatch.setattr(
        UserRepository,
        "get_many_by_ids_for_update",
        locked_users_mock,
    )
    monkeypatch.setattr(
        UserBlockRepository,
        "exists_between_users",
        block_mock,
    )
    monkeypatch.setattr(
        CallRepository,
        "create",
        create_mock,
    )

    return SimpleNamespace(
        caller_id=caller_id,
        recipient_id=recipient_id,
        conversation_id=conversation_id,
        conversation=conversation,
        caller=caller,
        recipient=recipient,
        authorization=authorization_mock,
        conversation_lookup=conversation_mock,
        users=users_mock,
        locked_users=locked_users_mock,
        block=block_mock,
        create=create_mock,
        created_call=created_call,
    )


@pytest.mark.asyncio
async def test_create_call_succeeds_for_active_direct_members(
    db_session,
    call_service_dependencies,
):
    deps = call_service_dependencies

    result = await CallService.create_call(
        db_session,
        conversation_id=deps.conversation_id,
        caller_id=deps.caller_id,
        call_type="audio",
    )

    call, recipient_id = result

    assert call is deps.created_call
    assert recipient_id == deps.recipient_id

    deps.locked_users.assert_awaited_once_with(
        db_session,
        [deps.caller_id, deps.recipient_id],
    )

    deps.create.assert_awaited_once_with(
        db_session,
        conversation_id=deps.conversation_id,
        initiator_id=deps.caller_id,
        recipient_id=deps.recipient_id,
        call_type="audio",
    )


@pytest.mark.asyncio
async def test_create_call_rejects_group_conversation(
    db_session,
    call_service_dependencies,
):
    deps = call_service_dependencies
    deps.conversation.type = "group"

    with pytest.raises(CallNotAllowedError):
        await CallService.create_call(
            db_session,
            conversation_id=deps.conversation_id,
            caller_id=deps.caller_id,
            call_type="audio",
        )

    deps.create.assert_not_awaited()
    deps.locked_users.assert_not_awaited()


@pytest.mark.asyncio
async def test_create_call_rejects_inactive_caller(
    db_session,
    call_service_dependencies,
):
    deps = call_service_dependencies
    deps.caller.is_active = False

    with pytest.raises(CallUserUnavailableError):
        await CallService.create_call(
            db_session,
            conversation_id=deps.conversation_id,
            caller_id=deps.caller_id,
            call_type="audio",
        )

    deps.create.assert_not_awaited()
    deps.locked_users.assert_not_awaited()


@pytest.mark.asyncio
async def test_create_call_rejects_inactive_recipient(
    db_session,
    call_service_dependencies,
):
    deps = call_service_dependencies
    deps.recipient.is_active = False

    with pytest.raises(CallUserUnavailableError):
        await CallService.create_call(
            db_session,
            conversation_id=deps.conversation_id,
            caller_id=deps.caller_id,
            call_type="video",
        )

    deps.create.assert_not_awaited()
    deps.locked_users.assert_not_awaited()


@pytest.mark.asyncio
async def test_create_call_rejects_blocked_participants(
    db_session,
    call_service_dependencies,
):
    deps = call_service_dependencies
    deps.block.return_value = True

    with pytest.raises(CallNotAllowedError):
        await CallService.create_call(
            db_session,
            conversation_id=deps.conversation_id,
            caller_id=deps.caller_id,
            call_type="audio",
        )

    deps.create.assert_not_awaited()
    deps.locked_users.assert_not_awaited()


@pytest.fixture
def call_lifecycle_dependencies(monkeypatch):
    caller_id = uuid.uuid4()
    recipient_id = uuid.uuid4()
    outsider_id = uuid.uuid4()
    call_id = uuid.uuid4()

    now = datetime.now(UTC)

    call = SimpleNamespace(
        id=call_id,
        initiator_id=caller_id,
        status="ringing",
        started_at=None,
        ended_at=None,
    )

    caller = SimpleNamespace(
        user_id=caller_id,
        status="joined",
        joined_at=now,
        left_at=None,
    )

    recipient = SimpleNamespace(
        user_id=recipient_id,
        status="ringing",
        joined_at=None,
        left_at=None,
    )

    get_call_mock = AsyncMock(return_value=call)
    get_participants_mock = AsyncMock(
        return_value=[caller, recipient]
    )

    monkeypatch.setattr(
        CallRepository,
        "get_by_id_for_update",
        get_call_mock,
    )
    monkeypatch.setattr(
        CallRepository,
        "get_participants_for_update",
        get_participants_mock,
    )

    return SimpleNamespace(
        caller_id=caller_id,
        recipient_id=recipient_id,
        outsider_id=outsider_id,
        call=call,
        caller=caller,
        recipient=recipient,
        get_call=get_call_mock,
        get_participants=get_participants_mock,
    )


@pytest.mark.asyncio
async def test_recipient_can_accept_call(
    db_session,
    call_lifecycle_dependencies,
):
    deps = call_lifecycle_dependencies

    call, other_user_id = await CallService.accept_call(
        db_session,
        call_id=deps.call.id,
        user_id=deps.recipient_id,
    )

    assert call.status == "ongoing"
    assert call.started_at is not None

    assert deps.recipient.status == "joined"
    assert deps.recipient.joined_at is not None

    assert other_user_id == deps.caller_id


@pytest.mark.asyncio
async def test_recipient_can_reject_call(
    db_session,
    call_lifecycle_dependencies,
):
    deps = call_lifecycle_dependencies

    call, other_user_id = await CallService.reject_call(
        db_session,
        call_id=deps.call.id,
        user_id=deps.recipient_id,
    )

    assert call.status == "rejected"
    assert call.ended_at is None

    assert deps.recipient.status == "declined"
    assert deps.recipient.left_at is None

    assert deps.caller.status == "left"
    assert deps.caller.left_at is not None

    assert other_user_id == deps.caller_id


@pytest.mark.asyncio
async def test_caller_can_cancel_ringing_call(
    db_session,
    call_lifecycle_dependencies,
):
    deps = call_lifecycle_dependencies

    call, other_user_id = await CallService.cancel_call(
        db_session,
        call_id=deps.call.id,
        user_id=deps.caller_id,
    )

    assert call.status == "cancelled"
    assert call.ended_at is None

    assert deps.caller.status == "left"
    assert deps.caller.left_at is not None

    assert deps.recipient.status == "ringing"

    assert other_user_id == deps.recipient_id


@pytest.mark.asyncio
async def test_joined_participant_can_end_ongoing_call(
    db_session,
    call_lifecycle_dependencies,
):
    deps = call_lifecycle_dependencies

    now = datetime.now(UTC)

    deps.call.status = "ongoing"
    deps.call.started_at = now

    deps.recipient.status = "joined"
    deps.recipient.joined_at = now

    call, other_user_id = await CallService.end_call(
        db_session,
        call_id=deps.call.id,
        user_id=deps.caller_id,
    )

    assert call.status == "ended"
    assert call.ended_at is not None
    assert call.ended_at >= call.started_at

    assert deps.caller.status == "left"
    assert deps.caller.left_at is not None

    assert deps.recipient.status == "left"
    assert deps.recipient.left_at is not None

    assert other_user_id == deps.recipient_id


@pytest.mark.asyncio
async def test_non_participant_cannot_access_call(
    db_session,
    call_lifecycle_dependencies,
):
    deps = call_lifecycle_dependencies

    with pytest.raises(CallNotFoundError):
        await CallService.accept_call(
            db_session,
            call_id=deps.call.id,
            user_id=deps.outsider_id,
        )

    deps.get_call.assert_awaited_once_with(
        db_session,
        deps.call.id,
    )

@pytest.fixture
def missed_call_dependencies(monkeypatch):
    caller_id = uuid.uuid4()
    recipient_id = uuid.uuid4()

    now = datetime.now(UTC)

    call = SimpleNamespace(
        id=uuid.uuid4(),
        initiator_id=caller_id,
        status="ringing",
    )

    caller = SimpleNamespace(
        user_id=caller_id,
        status="joined",
        joined_at=now,
        left_at=None,
    )

    recipient = SimpleNamespace(
        user_id=recipient_id,
        status="ringing",
        joined_at=None,
        left_at=None,
    )

    expired_calls_mock = AsyncMock(return_value=[call])
    participants_mock = AsyncMock(
        return_value=[caller, recipient]
    )

    monkeypatch.setattr(
        CallRepository,
        "get_expired_ringing_calls",
        expired_calls_mock,
    )

    monkeypatch.setattr(
        CallRepository,
        "get_participants_for_update",
        participants_mock,
    )

    return SimpleNamespace(
        caller_id=caller_id,
        recipient_id=recipient_id,
        call=call,
        caller=caller,
        recipient=recipient,
        expired_calls=expired_calls_mock,
        participants=participants_mock,
    )
    
@pytest.fixture
def missed_call_dependencies(monkeypatch):
    caller_id = uuid.uuid4()
    recipient_id = uuid.uuid4()

    now = datetime.now(UTC)

    call = SimpleNamespace(
        id=uuid.uuid4(),
        initiator_id=caller_id,
        status="ringing",
    )

    caller = SimpleNamespace(
        user_id=caller_id,
        status="joined",
        joined_at=now,
        left_at=None,
    )

    recipient = SimpleNamespace(
        user_id=recipient_id,
        status="ringing",
        joined_at=None,
        left_at=None,
    )

    expired_calls_mock = AsyncMock(return_value=[call])
    participants_mock = AsyncMock(
        return_value=[caller, recipient]
    )

    monkeypatch.setattr(
        CallRepository,
        "get_expired_ringing_calls",
        expired_calls_mock,
    )

    monkeypatch.setattr(
        CallRepository,
        "get_participants_for_update",
        participants_mock,
    )

    return SimpleNamespace(
        caller_id=caller_id,
        recipient_id=recipient_id,
        call=call,
        caller=caller,
        recipient=recipient,
        expired_calls=expired_calls_mock,
        participants=participants_mock,
    )
    
@pytest.mark.asyncio
async def test_expired_call_is_marked_as_missed(
    db_session,
    missed_call_dependencies,
):
    deps = missed_call_dependencies

    results = await CallService.expire_missed_calls(
        db_session,
        timeout_seconds=30,
    )

    assert deps.call.status == "missed"

    assert deps.caller.status == "left"
    assert deps.caller.left_at is not None

    assert deps.recipient.status == "missed"
    assert deps.recipient.left_at is None

    assert results == [
        (deps.call, [deps.recipient_id])
    ]


@pytest.mark.asyncio
async def test_expire_missed_calls_returns_empty_when_no_calls_expired(
    db_session,
    monkeypatch,
):
    expired_calls_mock = AsyncMock(return_value=[])

    participants_mock = AsyncMock()

    monkeypatch.setattr(
        CallRepository,
        "get_expired_ringing_calls",
        expired_calls_mock,
    )

    monkeypatch.setattr(
        CallRepository,
        "get_participants_for_update",
        participants_mock,
    )

    results = await CallService.expire_missed_calls(
        db_session,
        timeout_seconds=30,
    )

    assert results == []
    participants_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_expire_missed_calls_skips_invalid_participant_count(
    db_session,
    missed_call_dependencies,
):
    deps = missed_call_dependencies

    deps.participants.return_value = [deps.caller]

    results = await CallService.expire_missed_calls(
        db_session,
        timeout_seconds=30,
    )

    assert results == []
    assert deps.call.status == "ringing"
    assert deps.caller.status == "joined"
    assert deps.caller.left_at is None


@pytest.mark.asyncio
async def test_expire_missed_calls_skips_invalid_participant_states(
    db_session,
    missed_call_dependencies,
):
    deps = missed_call_dependencies

    deps.recipient.status = "joined"

    results = await CallService.expire_missed_calls(
        db_session,
        timeout_seconds=30,
    )

    assert results == []
    assert deps.call.status == "ringing"
    assert deps.caller.status == "joined"
    assert deps.caller.left_at is None
    assert deps.recipient.status == "joined"


@pytest.mark.asyncio
async def test_expire_missed_calls_processes_multiple_calls(
    db_session,
    missed_call_dependencies,
):
    deps = missed_call_dependencies

    second_call = SimpleNamespace(
        id=uuid.uuid4(),
        initiator_id=uuid.uuid4(),
        status="ringing",
    )

    second_caller = SimpleNamespace(
        user_id=second_call.initiator_id,
        status="joined",
        joined_at=datetime.now(UTC),
        left_at=None,
    )

    second_recipient_id = uuid.uuid4()

    second_recipient = SimpleNamespace(
        user_id=second_recipient_id,
        status="ringing",
        joined_at=None,
        left_at=None,
    )

    deps.expired_calls.return_value = [
        deps.call,
        second_call,
    ]

    deps.participants.side_effect = [
        [deps.caller, deps.recipient],
        [second_caller, second_recipient],
    ]

    results = await CallService.expire_missed_calls(
        db_session,
        timeout_seconds=30,
        batch_size=50,
    )

    assert len(results) == 2

    assert deps.call.status == "missed"
    assert second_call.status == "missed"

    assert deps.caller.status == "left"
    assert deps.recipient.status == "missed"

    assert second_caller.status == "left"
    assert second_recipient.status == "missed"

    assert results[1] == (
        second_call,
        [second_recipient_id],
    )