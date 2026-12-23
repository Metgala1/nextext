
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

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
