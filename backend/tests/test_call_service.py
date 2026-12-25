
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.repositories.call_repository import CallRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.user_block_repository import UserBlockRepository
from app.repositories.user_repository import UserRepository
from app.services.call_service import (
    CallAlreadyActiveError,
    CallNotAllowedError,
    CallNotFoundError,
    CallService,
    CallStateError,
    CallUserUnavailableError,
)
from app.services.conversation_authorization_service import (
    ConversationAccessError,
    ConversationAuthorizationService,
)
from app.services.group_call_service import GroupCallService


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
    
@pytest.fixture
def group_call_service_dependencies(monkeypatch):
    caller_id = uuid.uuid4()
    bob_id = uuid.uuid4()
    charlie_id = uuid.uuid4()
    conversation_id = uuid.uuid4()

    conversation = SimpleNamespace(
        id=conversation_id,
        type="group",
    )

    caller = SimpleNamespace(id=caller_id, is_active=True)
    bob = SimpleNamespace(id=bob_id, is_active=True)
    charlie = SimpleNamespace(id=charlie_id, is_active=True)

    created_call = SimpleNamespace(
        id=uuid.uuid4(),
        conversation_id=conversation_id,
        status="ongoing",
    )

    authorization_mock = AsyncMock()

    conversation_lock_mock = AsyncMock(
        return_value=conversation
    )
    
    conversation_lookup_mock = AsyncMock(
        return_value=conversation
    )
    
    monkeypatch.setattr(
        ConversationRepository,
        "get_by_id",
        conversation_lookup_mock,
    )

    active_call_mock = AsyncMock(return_value=None)

    member_ids_mock = AsyncMock(
        return_value=[caller_id, bob_id, charlie_id]
    )

    locked_users_mock = AsyncMock(
        return_value=[caller, bob, charlie]
    )

    busy_users_mock = AsyncMock(return_value=set())

    create_group_call_mock = AsyncMock(
        return_value=created_call
    )

    get_call_mock = AsyncMock(
        return_value=created_call
    )

    get_call_for_update_mock = AsyncMock(
        return_value=created_call
    )

    now = datetime.now(UTC)

    bob_participant = SimpleNamespace(
        user_id=bob_id,
        status="ringing",
        joined_at=None,
        left_at=None,
    )

    participants_mock = AsyncMock(
        return_value=[bob_participant]
    )

    new_participant = SimpleNamespace(
        user_id=charlie_id,
        status="joined",
        joined_at=now,
        left_at=None,
    )

    create_participant_mock = AsyncMock(
        return_value=new_participant
    )

    monkeypatch.setattr(
        ConversationAuthorizationService,
        "require_active_membership",
        authorization_mock,
    )

    monkeypatch.setattr(
        ConversationRepository,
        "get_by_id_for_update",
        conversation_lock_mock,
    )

    monkeypatch.setattr(
        CallRepository,
        "get_active_call_for_conversation",
        active_call_mock,
    )

    monkeypatch.setattr(
        ConversationRepository,
        "get_active_member_ids",
        member_ids_mock,
    )

    monkeypatch.setattr(
        UserRepository,
        "get_many_by_ids_for_update",
        locked_users_mock,
    )

    monkeypatch.setattr(
        CallRepository,
        "get_users_with_active_calls",
        busy_users_mock,
    )

    monkeypatch.setattr(
        CallRepository,
        "create_group_call",
        create_group_call_mock,
    )

    monkeypatch.setattr(
        CallRepository,
        "get_by_id",
        get_call_mock,
    )

    monkeypatch.setattr(
        CallRepository,
        "get_by_id_for_update",
        get_call_for_update_mock,
    )

    monkeypatch.setattr(
        CallRepository,
        "get_participants_for_update",
        participants_mock,
    )

    monkeypatch.setattr(
        CallRepository,
        "create_participant",
        create_participant_mock,
    )

    return SimpleNamespace(
        caller_id=caller_id,
        bob_id=bob_id,
        charlie_id=charlie_id,
        conversation_id=conversation_id,
        conversation=conversation,
        caller=caller,
        bob=bob,
        charlie=charlie,
        authorization=authorization_mock,
        conversation_lock=conversation_lock_mock,
        active_call=active_call_mock,
        member_ids=member_ids_mock,
        locked_users=locked_users_mock,
        busy_users=busy_users_mock,
        create=create_group_call_mock,
        created_call=created_call,
        get_call=get_call_mock,
        get_call_for_update=get_call_for_update_mock,
        participants=participants_mock,
        bob_participant=bob_participant,
        create_participant=create_participant_mock,
        new_participant=new_participant,
        conversation_lookup=conversation_lookup_mock,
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
    
@pytest.mark.asyncio
async def test_create_group_call_succeeds_for_active_members(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    call, unavailable_ids = await GroupCallService.create_group_call(
        db_session,
        conversation_id=deps.conversation_id,
        caller_id=deps.caller_id,
        call_type="audio",
    )

    assert call is deps.created_call
    assert unavailable_ids == []

    deps.create.assert_awaited_once_with(
        db_session,
        conversation_id=deps.conversation_id,
        initiator_id=deps.caller_id,
        invited_user_ids=[deps.bob_id, deps.charlie_id],
        call_type="audio",
    )

@pytest.mark.asyncio
async def test_create_group_call_rejects_non_member(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    deps.authorization.side_effect = ConversationAccessError(
        "Conversation not found."
    )

    with pytest.raises(CallNotFoundError):
        await GroupCallService.create_group_call(
            db_session,
            conversation_id=deps.conversation_id,
            caller_id=deps.caller_id,
            call_type="audio",
        )

    deps.conversation_lock.assert_not_awaited()
    deps.create.assert_not_awaited()

@pytest.mark.asyncio
async def test_create_group_call_rejects_direct_conversation(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies
    deps.conversation.type = "direct"

    with pytest.raises(CallNotAllowedError):
        await GroupCallService.create_group_call(
            db_session,
            conversation_id=deps.conversation_id,
            caller_id=deps.caller_id,
            call_type="audio",
        )

    deps.member_ids.assert_not_awaited()
    deps.create.assert_not_awaited()
    
@pytest.mark.asyncio
async def test_create_group_call_rejects_existing_active_call(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies
    deps.active_call.return_value = SimpleNamespace(
        id=uuid.uuid4(),
        status="ongoing",
    )

    with pytest.raises(CallAlreadyActiveError):
        await GroupCallService.create_group_call(
            db_session,
            conversation_id=deps.conversation_id,
            caller_id=deps.caller_id,
            call_type="audio",
        )

    deps.member_ids.assert_not_awaited()
    deps.create.assert_not_awaited()
    
@pytest.mark.asyncio
async def test_create_group_call_skips_busy_members(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    deps.busy_users.return_value = {deps.bob_id}

    call, unavailable_ids = await GroupCallService.create_group_call(
        db_session,
        conversation_id=deps.conversation_id,
        caller_id=deps.caller_id,
        call_type="video",
    )

    assert call is deps.created_call
    assert unavailable_ids == [deps.bob_id]

    deps.create.assert_awaited_once_with(
        db_session,
        conversation_id=deps.conversation_id,
        initiator_id=deps.caller_id,
        invited_user_ids=[deps.charlie_id],
        call_type="video",
    )
    
@pytest.mark.asyncio
async def test_create_group_call_rejects_inactive_caller(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies
    deps.caller.is_active = False

    with pytest.raises(CallUserUnavailableError):
        await GroupCallService.create_group_call(
            db_session,
            conversation_id=deps.conversation_id,
            caller_id=deps.caller_id,
            call_type="audio",
        )

    deps.create.assert_not_awaited()
    
@pytest.mark.asyncio
async def test_create_group_call_rejects_busy_caller(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies
    deps.busy_users.return_value = {deps.caller_id}

    with pytest.raises(CallAlreadyActiveError):
        await GroupCallService.create_group_call(
            db_session,
            conversation_id=deps.conversation_id,
            caller_id=deps.caller_id,
            call_type="audio",
        )

    deps.create.assert_not_awaited()
    
@pytest.mark.asyncio
async def test_create_group_call_skips_inactive_members(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies
    deps.bob.is_active = False

    call, unavailable_ids = await GroupCallService.create_group_call(
        db_session,
        conversation_id=deps.conversation_id,
        caller_id=deps.caller_id,
        call_type="audio",
    )

    assert call is deps.created_call
    assert unavailable_ids == [deps.bob_id]

    deps.create.assert_awaited_once_with(
        db_session,
        conversation_id=deps.conversation_id,
        initiator_id=deps.caller_id,
        invited_user_ids=[deps.charlie_id],
        call_type="audio",
    )


@pytest.mark.asyncio
async def test_join_group_call_succeeds_for_invited_member(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    call, participant = await GroupCallService.join_group_call(
        db_session,
        call_id=deps.created_call.id,
        user_id=deps.bob_id,
    )

    assert call is deps.created_call
    assert participant is deps.bob_participant
    assert participant.status == "joined"
    assert participant.joined_at is not None
    assert participant.left_at is None

    deps.authorization.assert_awaited_once()
    deps.conversation_lock.assert_awaited_once_with(
        db_session,
        deps.conversation_id,
    )
    deps.get_call_for_update.assert_awaited_once_with(
        db_session,
        deps.created_call.id,
    )
    deps.locked_users.assert_awaited_once_with(
        db_session,
        [deps.bob_id],
    )
    deps.busy_users.assert_awaited_once_with(
        db_session,
        [deps.bob_id],
        exclude_call_id=deps.created_call.id,
    )


@pytest.mark.asyncio
async def test_join_group_call_creates_participant_for_uninvited_member(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    deps.participants.return_value = [
        deps.bob_participant,
    ]

    call, participant = await GroupCallService.join_group_call(
        db_session,
        call_id=deps.created_call.id,
        user_id=deps.charlie_id,
    )

    assert call is deps.created_call
    assert participant is deps.new_participant

    deps.create_participant.assert_awaited_once()

    args = deps.create_participant.await_args

    assert args.args == (db_session,)
    assert args.kwargs["call_id"] == deps.created_call.id
    assert args.kwargs["user_id"] == deps.charlie_id
    assert args.kwargs["status"] == "joined"
    assert isinstance(args.kwargs["joined_at"], datetime)
    assert args.kwargs["joined_at"].tzinfo is UTC


@pytest.mark.asyncio
async def test_join_group_call_reactivates_previous_participant(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    previous_joined_at = datetime.now(UTC)
    previous_left_at = datetime.now(UTC)

    deps.bob_participant.status = "left"
    deps.bob_participant.joined_at = previous_joined_at
    deps.bob_participant.left_at = previous_left_at

    call, participant = await GroupCallService.join_group_call(
        db_session,
        call_id=deps.created_call.id,
        user_id=deps.bob_id,
    )

    assert call is deps.created_call
    assert participant is deps.bob_participant
    assert participant.status == "joined"
    assert participant.joined_at > previous_joined_at
    assert participant.left_at is None

    deps.create_participant.assert_not_awaited()


@pytest.mark.asyncio
async def test_join_group_call_rejects_non_member(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    deps.authorization.side_effect = ConversationAccessError(
        "Conversation not found."
    )

    with pytest.raises(CallNotFoundError):
        await GroupCallService.join_group_call(
            db_session,
            call_id=deps.created_call.id,
            user_id=uuid.uuid4(),
        )

    deps.conversation_lock.assert_not_awaited()
    deps.get_call_for_update.assert_not_awaited()
    deps.locked_users.assert_not_awaited()


@pytest.mark.asyncio
async def test_join_group_call_rejects_ended_call(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    deps.created_call.status = "ended"

    with pytest.raises(CallStateError):
        await GroupCallService.join_group_call(
            db_session,
            call_id=deps.created_call.id,
            user_id=deps.bob_id,
        )

    deps.locked_users.assert_not_awaited()
    deps.participants.assert_not_awaited()
    deps.create_participant.assert_not_awaited()

@pytest.mark.asyncio
async def test_join_group_call_preserves_timestamp_for_already_joined_member(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    original_joined_at = datetime.now(UTC)

    deps.bob_participant.status = "joined"
    deps.bob_participant.joined_at = original_joined_at

    call, participant = await GroupCallService.join_group_call(
        db_session,
        call_id=deps.created_call.id,
        user_id=deps.bob_id,
    )

    assert call is deps.created_call
    assert participant is deps.bob_participant
    assert participant.status == "joined"
    assert participant.joined_at == original_joined_at
    assert participant.left_at is None

    deps.create_participant.assert_not_awaited()
    
@pytest.mark.asyncio
async def test_leave_group_call_continues_while_other_members_remain(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    deps.bob_participant.status = "joined"
    deps.bob_participant.joined_at = datetime.now(UTC)

    deps.new_participant.user_id = deps.charlie_id

    deps.participants.return_value = [
        deps.bob_participant,
        deps.new_participant,
    ]

    call, participant, call_ended = await GroupCallService.leave_group_call(
        db_session,
        call_id=deps.created_call.id,
        user_id=deps.bob_id,
    )

    assert call is deps.created_call
    assert participant is deps.bob_participant
    assert participant.status == "left"
    assert participant.left_at is not None
    assert call.status == "ongoing"
    assert call_ended is False


@pytest.mark.asyncio
async def test_leave_group_call_ends_when_last_member_leaves(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    deps.bob_participant.status = "joined"
    deps.bob_participant.joined_at = datetime.now(UTC)
    deps.participants.return_value = [deps.bob_participant]

    deps.created_call.ended_at = None

    call, participant, call_ended = await GroupCallService.leave_group_call(
        db_session,
        call_id=deps.created_call.id,
        user_id=deps.bob_id,
    )

    assert call is deps.created_call
    assert participant.status == "left"
    assert participant.left_at is not None
    assert call.status == "ended"
    assert call.ended_at is not None
    assert call_ended is True


@pytest.mark.asyncio
async def test_leave_group_call_rejects_nonparticipant(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    deps.bob_participant.status = "joined"
    deps.bob_participant.joined_at = datetime.now(UTC)
    deps.participants.return_value = [deps.bob_participant]

    with pytest.raises(CallStateError):
        await GroupCallService.leave_group_call(
            db_session,
            call_id=deps.created_call.id,
            user_id=deps.charlie_id,
        )

    assert deps.bob_participant.status == "joined"


@pytest.mark.asyncio
async def test_leave_group_call_rejects_member_who_has_not_joined(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    deps.bob_participant.status = "ringing"
    deps.participants.return_value = [deps.bob_participant]

    with pytest.raises(CallStateError):
        await GroupCallService.leave_group_call(
            db_session,
            call_id=deps.created_call.id,
            user_id=deps.bob_id,
        )

    assert deps.bob_participant.status == "ringing"
    assert deps.bob_participant.left_at is None


@pytest.mark.asyncio
async def test_leave_group_call_rejects_ended_call(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    deps.created_call.status = "ended"

    with pytest.raises(CallStateError):
        await GroupCallService.leave_group_call(
            db_session,
            call_id=deps.created_call.id,
            user_id=deps.bob_id,
        )

    deps.participants.assert_not_awaited()
    
@pytest.mark.asyncio
async def test_decline_group_call_succeeds(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    call, participant = await GroupCallService.decline_group_call(
        db_session,
        call_id=deps.created_call.id,
        user_id=deps.bob_id,
    )

    assert call is deps.created_call
    assert participant is deps.bob_participant
    assert participant.status == "declined"
    assert participant.joined_at is None
    assert participant.left_at is None
    
@pytest.mark.asyncio
async def test_decline_group_call_does_not_end_call(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    call, _ = await GroupCallService.decline_group_call(
        db_session,
        call_id=deps.created_call.id,
        user_id=deps.bob_id,
    )

    assert call.status == "ongoing"
    
@pytest.mark.asyncio
async def test_decline_group_call_rejects_nonparticipant(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    with pytest.raises(CallStateError):
        await GroupCallService.decline_group_call(
            db_session,
            call_id=deps.created_call.id,
            user_id=deps.charlie_id,
        )

    assert deps.bob_participant.status == "ringing"
    
@pytest.mark.asyncio
async def test_decline_group_call_rejects_joined_participant(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies
    deps.bob_participant.status = "joined"
    deps.bob_participant.joined_at = datetime.now(UTC)

    with pytest.raises(CallStateError):
        await GroupCallService.decline_group_call(
            db_session,
            call_id=deps.created_call.id,
            user_id=deps.bob_id,
        )

    assert deps.bob_participant.status == "joined"
    
@pytest.mark.asyncio
async def test_decline_group_call_rejects_ended_call(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies
    deps.created_call.status = "ended"

    with pytest.raises(CallStateError):
        await GroupCallService.decline_group_call(
            db_session,
            call_id=deps.created_call.id,
            user_id=deps.bob_id,
        )

    deps.participants.assert_not_awaited()

@pytest.mark.asyncio
async def test_expire_group_invites_marks_ringing_participants_missed(
    db_session,
    monkeypatch,
):
    participant = SimpleNamespace(status="ringing")
    get_expired = AsyncMock(return_value=[participant])

    monkeypatch.setattr(
        CallRepository,
        "get_expired_group_invites",
        get_expired,
    )

    result = await GroupCallService.expire_group_invites(db_session)

    assert result == [participant]
    assert participant.status == "missed"
    get_expired.assert_awaited_once_with(
        db_session,
        timeout_seconds=30,
        batch_size=50,
    )

@pytest.mark.asyncio
async def test_expire_group_invites_does_not_change_parent_call(
    db_session,
    monkeypatch,
):
    call = SimpleNamespace(status="ongoing")
    participant = SimpleNamespace(status="ringing")
    get_expired = AsyncMock(return_value=[participant])

    monkeypatch.setattr(
        CallRepository,
        "get_expired_group_invites",
        get_expired,
    )

    await GroupCallService.expire_group_invites(db_session)

    assert participant.status == "missed"
    assert call.status == "ongoing"

@pytest.mark.asyncio
async def test_expire_group_invites_returns_empty_list_when_none_expired(
    db_session,
    monkeypatch,
):
    get_expired = AsyncMock(return_value=[])

    monkeypatch.setattr(
        CallRepository,
        "get_expired_group_invites",
        get_expired,
    )

    result = await GroupCallService.expire_group_invites(db_session)

    assert result == []
    get_expired.assert_awaited_once()

@pytest.mark.asyncio
async def test_expire_group_invites_passes_custom_batch_settings(
    db_session,
    monkeypatch,
):
    get_expired = AsyncMock(return_value=[])

    monkeypatch.setattr(
        CallRepository,
        "get_expired_group_invites",
        get_expired,
    )

    await GroupCallService.expire_group_invites(
        db_session,
        timeout_seconds=60,
        batch_size=25,
    )

    get_expired.assert_awaited_once_with(
        db_session,
        timeout_seconds=60,
        batch_size=25,
    )


@pytest.mark.asyncio
async def test_expire_group_invites_flushes_when_participants_expire(
    db_session,
    monkeypatch,
):
    participant = SimpleNamespace(status="ringing")
    get_expired = AsyncMock(return_value=[participant])
    flush = AsyncMock()

    monkeypatch.setattr(
        CallRepository,
        "get_expired_group_invites",
        get_expired,
    )
    monkeypatch.setattr(db_session, "flush", flush)

    await GroupCallService.expire_group_invites(db_session)

    flush.assert_awaited_once()
    
@pytest.mark.asyncio
async def test_get_active_group_call_returns_ongoing_call(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies
    
    deps.active_call.return_value = deps.created_call

    result = await GroupCallService.get_active_group_call(
        db_session,
        conversation_id=deps.conversation_id,
        user_id=deps.caller_id,
    )

    assert result is deps.created_call

    deps.authorization.assert_awaited_once()
    deps.conversation_lookup.assert_awaited_once_with(
        db_session,
        deps.conversation_id,
    )
    deps.active_call.assert_awaited_once_with(
        db_session,
        deps.conversation_id,
    )
    
@pytest.mark.asyncio
async def test_get_active_group_call_returns_none_when_no_call_exists(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    deps.active_call.return_value = None

    result = await GroupCallService.get_active_group_call(
        db_session,
        conversation_id=deps.conversation_id,
        user_id=deps.caller_id,
    )

    assert result is None
    deps.active_call.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_active_group_call_rejects_non_member(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    deps.authorization.side_effect = ConversationAccessError(
        "Conversation not found."
    )

    with pytest.raises(CallNotFoundError):
        await GroupCallService.get_active_group_call(
            db_session,
            conversation_id=deps.conversation_id,
            user_id=uuid.uuid4(),
        )

    deps.conversation_lookup.assert_not_awaited()
    deps.active_call.assert_not_awaited()
    
@pytest.mark.asyncio
async def test_get_active_group_call_rejects_direct_conversation(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    deps.conversation.type = "direct"

    with pytest.raises(CallNotAllowedError):
        await GroupCallService.get_active_group_call(
            db_session,
            conversation_id=deps.conversation_id,
            user_id=deps.caller_id,
        )

    deps.active_call.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_active_group_call_rejects_missing_conversation(
    db_session,
    group_call_service_dependencies,
):
    deps = group_call_service_dependencies

    deps.conversation_lookup.return_value = None

    with pytest.raises(CallNotFoundError):
        await GroupCallService.get_active_group_call(
            db_session,
            conversation_id=deps.conversation_id,
            user_id=deps.caller_id,
        )

    deps.active_call.assert_not_awaited()