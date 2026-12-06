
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
