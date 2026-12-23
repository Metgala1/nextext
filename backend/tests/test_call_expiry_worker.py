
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

    return SimpleNamespace(
        db=db,
        expire_calls=expire_calls,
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
