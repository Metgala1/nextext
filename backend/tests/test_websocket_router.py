import asyncio
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import app.websockets.router as websocket_routes
from app.main import app
from app.websockets.connection_manager import manager


class FakeSessionContext:
    async def __aenter__(self):
        return object()

    async def __aexit__(self, exc_type, exc_value, traceback):
        return None


def test_rejects_untrusted_origin(monkeypatch):
    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        lambda: pytest.fail("Database should not be accessed"),
    )

    with (
        TestClient(app) as client,
        pytest.raises(WebSocketDisconnect) as exc_info,
        client.websocket_connect(
            "/api/v1/ws",
            headers={"origin": "http://malicious-site.com"},
        ),
    ):
        pass

    assert exc_info.value.code == 1008


def test_rejects_invalid_session(monkeypatch):
    async def fake_auth(websocket, db):
        return None

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes,
        "get_current_websocket_auth",
        fake_auth,
    )

    with (
        TestClient(app) as client,
        pytest.raises(WebSocketDisconnect) as exc_info,
        client.websocket_connect(
            "/api/v1/ws",
            headers={"origin": "http://localhost:3000"},
        ),
    ):
        pass

    assert exc_info.value.code == 1008


def test_connects_authenticated_user_and_cleans_up(monkeypatch):
    user = SimpleNamespace(id=uuid4())
    session = SimpleNamespace(id=uuid4())

    async def fake_auth(websocket, db):
        return user, session

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes,
        "get_current_websocket_auth",
        fake_auth,
    )

    with TestClient(app) as client:
        with client.websocket_connect(
            "/api/v1/ws",
            headers={"origin": "http://localhost:3000"},
        ):
            assert manager.is_connected(user.id)
            assert manager.active_sessions[user.id] == session.id

        assert not manager.is_connected(user.id)
        assert user.id not in manager.active_sessions


def test_closes_connection_when_session_becomes_invalid(monkeypatch):
    user = SimpleNamespace(id=uuid4())
    session = SimpleNamespace(id=uuid4())

    async def fake_auth(websocket, db):
        return user, session

    async def fake_session_validation(db, user_id, session_id):
        return False

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes,
        "get_current_websocket_auth",
        fake_auth,
    )
    monkeypatch.setattr(
        websocket_routes,
        "is_websocket_session_valid",
        fake_session_validation,
    )
    monkeypatch.setattr(
        websocket_routes,
        "SESSION_VALIDATION_INTERVAL",
        0.01,
    )

    with (
    TestClient(app) as client,
    client.websocket_connect(
        "/api/v1/ws",
        headers={"origin": "http://localhost:3000"},
    ) as websocket,
):
        message = websocket.receive()

        assert message["type"] == "websocket.close"
        assert message["code"] == 1008

    assert not manager.is_connected(user.id)
    assert user.id not in manager.active_sessions
    

def test_authorized_user_can_join_and_leave_room(monkeypatch):
    user = SimpleNamespace(id=uuid4())
    session = SimpleNamespace(id=uuid4())
    conversation_id = uuid4()

    async def fake_auth(websocket, db):
        return user, session

    async def fake_get_user_conversation(db, conversation_id, user_id):
        return SimpleNamespace(id=conversation_id)

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes,
        "get_current_websocket_auth",
        fake_auth,
    )
    monkeypatch.setattr(
        websocket_routes.ConversationRepository,
        "get_user_conversation",
        fake_get_user_conversation,
    )

    with TestClient(app) as client, client.websocket_connect(
        "/api/v1/ws",
        headers={"origin": "http://localhost:3000"},
    ) as websocket:
        websocket.send_json({
            "event": "conversation.join",
            "conversation_id": str(conversation_id),
        })

        response = websocket.receive_json()

        assert response["event"] == "conversation.joined"
        assert user.id in manager.active_rooms[conversation_id]

        websocket.send_json({
            "event": "conversation.leave",
            "conversation_id": str(conversation_id),
        })

        response = websocket.receive_json()

        assert response["event"] == "conversation.left"
        assert conversation_id not in manager.active_rooms
        

def test_unauthorized_user_cannot_join_room(monkeypatch):
    user = SimpleNamespace(id=uuid4())
    session = SimpleNamespace(id=uuid4())
    conversation_id = uuid4()

    async def fake_auth(websocket, db):
        return user, session

    async def fake_get_user_conversation(db, conversation_id, user_id):
        return None

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes,
        "get_current_websocket_auth",
        fake_auth,
    )
    monkeypatch.setattr(
        websocket_routes.ConversationRepository,
        "get_user_conversation",
        fake_get_user_conversation,
    )

    with TestClient(app) as client, client.websocket_connect(
        "/api/v1/ws",
        headers={"origin": "http://localhost:3000"},
    ) as websocket:
        websocket.send_json({
            "event": "conversation.join",
            "conversation_id": str(conversation_id),
        })

        response = websocket.receive_json()

        assert response["event"] == "error"
        assert response["code"] == "conversation_access_denied"
        assert conversation_id not in manager.active_rooms
        

def test_rejects_invalid_conversation_id(monkeypatch):
    user = SimpleNamespace(id=uuid4())
    session = SimpleNamespace(id=uuid4())

    async def fake_auth(websocket, db):
        return user, session

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes,
        "get_current_websocket_auth",
        fake_auth,
    )

    with TestClient(app) as client, client.websocket_connect(
        "/api/v1/ws",
        headers={"origin": "http://localhost:3000"},
    ) as websocket:
        websocket.send_json({
            "event": "conversation.join",
            "conversation_id": "not-a-valid-uuid",
        })

        response = websocket.receive_json()

        assert response["event"] == "error"
        assert response["code"] == "invalid_conversation_id"



def test_broadcast_conversation_event_syncs_before_broadcast(
    monkeypatch,
):
    conversation_id = uuid4()
    sender_id = uuid4()

    payload = {
        "event": "message.created",
        "conversation_id": str(conversation_id),
        "message": {"content": "Hello"},
    }

    execution_order = []

    async def fake_sync(conversation_id):
        execution_order.append(("sync", conversation_id))

    async def fake_broadcast(**kwargs):
        execution_order.append(("broadcast", kwargs))

    monkeypatch.setattr(
        websocket_routes,
        "synchronize_conversation_room",
        fake_sync,
    )

    monkeypatch.setattr(
        manager,
        "broadcast_to_room",
        fake_broadcast,
    )

    asyncio.run(
        websocket_routes.broadcast_conversation_event(
            conversation_id=conversation_id,
            payload=payload,
            exclude_user_id=sender_id,
        )
    )

    assert execution_order == [
        ("sync", conversation_id),
        (
            "broadcast",
            {
                "conversation_id": conversation_id,
                "message": payload,
                "exclude_user_id": sender_id,
            },
        ),
    ]


def test_authorized_user_can_broadcast_typing_events(monkeypatch):
    from unittest.mock import AsyncMock

    user = SimpleNamespace(id=uuid4())
    session = SimpleNamespace(id=uuid4())
    conversation_id = uuid4()

    async def fake_auth(websocket, db):
        return user, session

    async def fake_get_user_conversation(db, conversation_id, user_id):
        return SimpleNamespace(id=conversation_id)

    broadcast_mock = AsyncMock()

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes,
        "get_current_websocket_auth",
        fake_auth,
    )
    monkeypatch.setattr(
        websocket_routes.ConversationRepository,
        "get_user_conversation",
        fake_get_user_conversation,
    )
    monkeypatch.setattr(
        websocket_routes,
        "broadcast_conversation_event",
        broadcast_mock,
    )

    with TestClient(app) as client, client.websocket_connect(
        "/api/v1/ws",
        headers={"origin": "http://localhost:3000"},
    ) as websocket:
        # Join the conversation first.
        websocket.send_json({
            "event": "conversation.join",
            "conversation_id": str(conversation_id),
        })

        response = websocket.receive_json()

        assert response["event"] == "conversation.joined"

        # Start typing.
        websocket.send_json({
            "event": "typing.start",
            "conversation_id": str(conversation_id),
        })

        # Stop typing.
        websocket.send_json({
            "event": "typing.stop",
            "conversation_id": str(conversation_id),
        })

    assert broadcast_mock.await_count == 2

    start_call, stop_call = broadcast_mock.await_args_list

    assert start_call.kwargs["conversation_id"] == conversation_id
    assert start_call.kwargs["exclude_user_id"] == user.id
    assert start_call.kwargs["payload"]["event"] == "typing.started"
    assert start_call.kwargs["payload"]["user_id"] == str(user.id)

    assert stop_call.kwargs["conversation_id"] == conversation_id
    assert stop_call.kwargs["exclude_user_id"] == user.id
    assert stop_call.kwargs["payload"]["event"] == "typing.stopped"
    assert stop_call.kwargs["payload"]["user_id"] == str(user.id)
    

def test_unauthorized_user_cannot_broadcast_typing_events(monkeypatch):
    from unittest.mock import AsyncMock

    user = SimpleNamespace(id=uuid4())
    session = SimpleNamespace(id=uuid4())
    conversation_id = uuid4()

    async def fake_auth(websocket, db):
        return user, session

    async def fake_get_user_conversation(db, conversation_id, user_id):
        return None

    broadcast_mock = AsyncMock()

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes,
        "get_current_websocket_auth",
        fake_auth,
    )
    monkeypatch.setattr(
        websocket_routes.ConversationRepository,
        "get_user_conversation",
        fake_get_user_conversation,
    )
    monkeypatch.setattr(
        websocket_routes,
        "broadcast_conversation_event",
        broadcast_mock,
    )

    with TestClient(app) as client, client.websocket_connect(
        "/api/v1/ws",
        headers={"origin": "http://localhost:3000"},
    ) as websocket:
        websocket.send_json({
            "event": "typing.start",
            "conversation_id": str(conversation_id),
        })

        response = websocket.receive_json()

        assert response["event"] == "error"
        assert response["code"] == "conversation_access_denied"

    broadcast_mock.assert_not_awaited()


def test_member_cannot_broadcast_typing_without_joining_room(monkeypatch):
    from unittest.mock import AsyncMock

    user = SimpleNamespace(id=uuid4())
    session = SimpleNamespace(id=uuid4())
    conversation_id = uuid4()

    async def fake_auth(websocket, db):
        return user, session

    async def fake_get_user_conversation(db, conversation_id, user_id):
        return SimpleNamespace(id=conversation_id)

    broadcast_mock = AsyncMock()

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes,
        "get_current_websocket_auth",
        fake_auth,
    )
    monkeypatch.setattr(
        websocket_routes.ConversationRepository,
        "get_user_conversation",
        fake_get_user_conversation,
    )
    monkeypatch.setattr(
        websocket_routes,
        "broadcast_conversation_event",
        broadcast_mock,
    )

    with TestClient(app) as client, client.websocket_connect(
        "/api/v1/ws",
        headers={"origin": "http://localhost:3000"},
    ) as websocket:
        websocket.send_json({
            "event": "typing.start",
            "conversation_id": str(conversation_id),
        })

        response = websocket.receive_json()

        assert response["event"] == "error"
        assert response["code"] == "conversation_not_joined"

    broadcast_mock.assert_not_awaited()

