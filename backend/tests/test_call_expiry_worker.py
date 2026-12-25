
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services import call_expiry_worker


@pytest.fixture
def worker_dependencies(monkeypatch):
    db = AsyncMock()

    session_context = MagicMock()
    session_context.__aenter__ = AsyncMock(return_value=db)
    session_context.__aexit__ = AsyncMock(return_value=None)

    session_factory = MagicMock(return_value=session_context)

    expire_calls = AsyncMock(return_value=[])
    
    expire_group_invites = AsyncMock(return_value=[])

    monkeypatch.setattr(
        call_expiry_worker,
        "AsyncSessionLocal",
        session_factory,
    )
    monkeypatch.setattr(
        call_expiry_worker.CallService,
        "expire_missed_calls",
        expire_calls,
    )
    
    monkeypatch.setattr(
    call_expiry_worker.GroupCallService,
    "expire_group_invites",
    expire_group_invites,
    )

    return SimpleNamespace(
    db=db,
    expire_calls=expire_calls,
    expire_group_invites=expire_group_invites,
    session_factory=session_factory,
    )


@pytest.mark.asyncio
async def test_worker_expires_calls_and_commits(
    worker_dependencies,
):
    deps = worker_dependencies

    await call_expiry_worker.expire_missed_calls_once()

    deps.expire_calls.assert_awaited_once_with(
        deps.db,
        timeout_seconds=30,
        batch_size=50,
    )
    deps.expire_group_invites.assert_awaited_once_with(
    deps.db,
    timeout_seconds=30,
    batch_size=50,
    )
    deps.db.commit.assert_awaited_once()
    deps.db.rollback.assert_not_awaited()


@pytest.mark.asyncio
async def test_worker_rolls_back_when_expiry_fails(
    worker_dependencies,
):
    deps = worker_dependencies

    deps.expire_calls.side_effect = RuntimeError(
        "Database failure"
    )

    with pytest.raises(RuntimeError, match="Database failure"):
        await call_expiry_worker.expire_missed_calls_once()

    deps.db.rollback.assert_awaited_once()
    deps.db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_worker_notifies_both_participants_after_commit(
    worker_dependencies,
    monkeypatch,
):
    deps = worker_dependencies

    caller_id = "caller-id"
    recipient_id = "recipient-id"

    call = SimpleNamespace(
        id="call-id",
        conversation_id="conversation-id",
        initiator_id=caller_id,
        call_type="audio",
        status="missed",
        started_at=None,
        ended_at=None,
    )

    deps.expire_calls.return_value = [
        (call, [recipient_id])
    ]

    events = []

    original_commit = deps.db.commit

    async def tracked_commit():
        events.append("commit")
        await original_commit()

    send_mock = AsyncMock(
        side_effect=lambda **kwargs: events.append(
            f"notify:{kwargs['user_id']}"
        )
    )

    monkeypatch.setattr(deps.db, "commit", tracked_commit)
    monkeypatch.setattr(
        call_expiry_worker.manager,
        "is_connected",
        MagicMock(return_value=True),
    )
    monkeypatch.setattr(
        call_expiry_worker.manager,
        "send_personal_message",
        send_mock,
    )

    await call_expiry_worker.expire_missed_calls_once()

    assert events[0] == "commit"
    assert set(events[1:]) == {
        f"notify:{caller_id}",
        f"notify:{recipient_id}",
    }
    assert send_mock.await_count == 2


@pytest.mark.asyncio
async def test_worker_skips_disconnected_participants(
    worker_dependencies,
    monkeypatch,
):
    deps = worker_dependencies

    call = SimpleNamespace(
        id="call-id",
        conversation_id="conversation-id",
        initiator_id="caller-id",
        call_type="video",
        status="missed",
        started_at=None,
        ended_at=None,
    )

    deps.expire_calls.return_value = [
        (call, ["recipient-id"])
    ]

    send_mock = AsyncMock()

    monkeypatch.setattr(
        call_expiry_worker.manager,
        "is_connected",
        MagicMock(return_value=False),
    )
    monkeypatch.setattr(
        call_expiry_worker.manager,
        "send_personal_message",
        send_mock,
    )

    await call_expiry_worker.expire_missed_calls_once()

    send_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_worker_continues_if_notification_fails(
    worker_dependencies,
    monkeypatch,
):
    deps = worker_dependencies

    call = SimpleNamespace(
        id="call-id",
        conversation_id="conversation-id",
        initiator_id="caller-id",
        call_type="audio",
        status="missed",
        started_at=None,
        ended_at=None,
    )

    deps.expire_calls.return_value = [
        (call, ["recipient-id"])
    ]

    send_mock = AsyncMock(
        side_effect=[
            RuntimeError("Socket disconnected"),
            None,
        ]
    )

    monkeypatch.setattr(
        call_expiry_worker.manager,
        "is_connected",
        MagicMock(return_value=True),
    )
    monkeypatch.setattr(
        call_expiry_worker.manager,
        "send_personal_message",
        send_mock,
    )

    await call_expiry_worker.expire_missed_calls_once()

    assert send_mock.await_count == 2

@pytest.mark.asyncio
async def test_worker_notifies_group_invitee_after_commit(
    worker_dependencies,
    monkeypatch,
):
    deps = worker_dependencies

    participant = SimpleNamespace(
        call_id="group-call-id",
        user_id="invitee-id",
    )
    deps.expire_group_invites.return_value = [participant]

    events = []
    original_commit = deps.db.commit

    async def tracked_commit():
        events.append("commit")
        await original_commit()

    async def tracked_send(**kwargs):
        events.append(("notification", kwargs))

    monkeypatch.setattr(deps.db, "commit", tracked_commit)
    monkeypatch.setattr(
        call_expiry_worker.manager,
        "is_connected",
        MagicMock(return_value=True),
    )
    send_mock = AsyncMock(side_effect=tracked_send)
    monkeypatch.setattr(
        call_expiry_worker.manager,
        "send_personal_message",
        send_mock,
    )

    await call_expiry_worker.expire_missed_calls_once()

    assert events[0] == "commit"
    assert events[1] == (
        "notification",
        {
            "message": {
                "event": "group_call.invitation_missed",
                "call_id": "group-call-id",
            },
            "user_id": "invitee-id",
        },
    )
    send_mock.assert_awaited_once()
    
@pytest.mark.asyncio
async def test_worker_skips_disconnected_group_invitee(
    worker_dependencies,
    monkeypatch,
):
    deps = worker_dependencies

    deps.expire_group_invites.return_value = [
        SimpleNamespace(
            call_id="group-call-id",
            user_id="invitee-id",
        )
    ]

    send_mock = AsyncMock()

    monkeypatch.setattr(
        call_expiry_worker.manager,
        "is_connected",
        MagicMock(return_value=False),
    )
    monkeypatch.setattr(
        call_expiry_worker.manager,
        "send_personal_message",
        send_mock,
    )

    await call_expiry_worker.expire_missed_calls_once()

    send_mock.assert_not_awaited()

@pytest.mark.asyncio
async def test_worker_continues_after_group_notification_failure(
    worker_dependencies,
    monkeypatch,
):
    deps = worker_dependencies

    deps.expire_group_invites.return_value = [
        SimpleNamespace(
            call_id="group-call-id",
            user_id="first-invitee",
        ),
        SimpleNamespace(
            call_id="group-call-id",
            user_id="second-invitee",
        ),
    ]

    send_mock = AsyncMock(
        side_effect=[
            RuntimeError("Socket disconnected"),
            None,
        ]
    )

    monkeypatch.setattr(
        call_expiry_worker.manager,
        "is_connected",
        MagicMock(return_value=True),
    )
    monkeypatch.setattr(
        call_expiry_worker.manager,
        "send_personal_message",
        send_mock,
    )

    await call_expiry_worker.expire_missed_calls_once()

    assert send_mock.await_count == 2
    
@pytest.mark.asyncio
async def test_worker_notifies_all_expired_group_invitees(
    worker_dependencies,
    monkeypatch,
):
    deps = worker_dependencies

    deps.expire_group_invites.return_value = [
        SimpleNamespace(call_id="group-call-id", user_id="user-1"),
        SimpleNamespace(call_id="group-call-id", user_id="user-2"),
        SimpleNamespace(call_id="group-call-id", user_id="user-3"),
    ]

    monkeypatch.setattr(
        call_expiry_worker.manager,
        "is_connected",
        MagicMock(return_value=True),
    )
    send_mock = AsyncMock()
    monkeypatch.setattr(
        call_expiry_worker.manager,
        "send_personal_message",
        send_mock,
    )

    await call_expiry_worker.expire_missed_calls_once()

    assert send_mock.await_count == 3

    notified_users = {
        call.kwargs["user_id"]
        for call in send_mock.await_args_list
    }
    assert notified_users == {"user-1", "user-2", "user-3"}

@pytest.mark.asyncio
async def test_worker_rolls_back_when_group_invite_expiry_fails(
    worker_dependencies,
):
    deps = worker_dependencies

    deps.expire_group_invites.side_effect = RuntimeError(
        "Group invitation expiry failed"
    )

    with pytest.raises(
        RuntimeError,
        match="Group invitation expiry failed",
    ):
        await call_expiry_worker.expire_missed_calls_once()

    deps.db.rollback.assert_awaited_once()
    deps.db.commit.assert_not_awaited()