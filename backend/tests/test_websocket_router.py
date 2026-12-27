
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

class FakeSessionContextWithDB:
    def __init__(self, db):
        self.db = db

    async def __aenter__(self):
        return self.db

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

    presence_events = []

    async def fake_presence_broadcast(user_id, event):
        presence_events.append((user_id, event))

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
    monkeypatch.setattr(
        websocket_routes,
        "broadcast_presence_event",
        fake_presence_broadcast,
    )

    with TestClient(app) as client:
        with client.websocket_connect(
            "/api/v1/ws",
            headers={"origin": "http://localhost:3000"},
        ):
            assert manager.is_connected(user.id)
            assert manager.active_sessions[user.id] == session.id

            assert presence_events == [
                (user.id, "presence.online"),
            ]

        assert not manager.is_connected(user.id)
        assert user.id not in manager.active_sessions

        assert presence_events == [
            (user.id, "presence.online"),
            (user.id, "presence.offline"),
        ]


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
        websocket.send_json({
            "event": "conversation.join",
            "conversation_id": str(conversation_id),
        })

        response = websocket.receive_json()

        assert response["event"] == "conversation.joined"

        websocket.send_json({
            "event": "typing.start",
            "conversation_id": str(conversation_id),
        })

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
        websocket_routes,
        "ConversationRepository",
        websocket_routes.ConversationRepository,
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


async def test_broadcast_presence_event_notifies_online_contact_owners(monkeypatch):
    user_id = uuid4()

    alice_id = uuid4()
    charlie_id = uuid4()
    david_id = uuid4()

    recipient_ids = [alice_id, charlie_id, david_id]
    online_users = {alice_id, david_id}

    sent_messages = []

    async def fake_get_contact_owner_ids(db, contact_user_id):
        assert contact_user_id == user_id
        return recipient_ids

    def fake_is_connected(recipient_id):
        return recipient_id in online_users

    async def fake_send_personal_message(message, user_id):
        sent_messages.append((user_id, message))
        return True

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes.ContactRepository,
        "get_contact_owner_ids",
        fake_get_contact_owner_ids,
    )
    monkeypatch.setattr(
        manager,
        "is_connected",
        fake_is_connected,
    )
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        fake_send_personal_message,
    )

    await websocket_routes.broadcast_presence_event(
        user_id=user_id,
        event="presence.online",
    )

    assert len(sent_messages) == 2

    assert sent_messages == [
        (
            alice_id,
            {
                "event": "presence.online",
                "user_id": str(user_id),
            },
        ),
        (
            david_id,
            {
                "event": "presence.online",
                "user_id": str(user_id),
            },
        ),
    ]


async def test_presence_broadcast_continues_when_recipient_send_fails(monkeypatch):
    user_id = uuid4()
    alice_id = uuid4()
    charlie_id = uuid4()

    sent_messages = []

    async def fake_get_contact_owner_ids(db, contact_user_id):
        return [alice_id, charlie_id]

    def fake_is_connected(recipient_id):
        return True

    async def fake_send_personal_message(message, user_id):
        if user_id == alice_id:
            raise RuntimeError("Socket connection failed")

        sent_messages.append((user_id, message))
        return True

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes.ContactRepository,
        "get_contact_owner_ids",
        fake_get_contact_owner_ids,
    )
    monkeypatch.setattr(manager, "is_connected", fake_is_connected)
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        fake_send_personal_message,
    )

    await websocket_routes.broadcast_presence_event(
        user_id=user_id,
        event="presence.online",
    )

    assert len(sent_messages) == 1
    assert sent_messages[0][0] == charlie_id
    assert sent_messages[0][1]["event"] == "presence.online"
    

def test_old_socket_disconnect_does_not_broadcast_user_offline(monkeypatch):
    user = SimpleNamespace(id=uuid4())
    session = SimpleNamespace(id=uuid4())

    presence_events = []

    async def fake_auth(websocket, db):
        return user, session

    async def fake_presence_broadcast(user_id, event):
        presence_events.append((user_id, event))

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
        "broadcast_presence_event",
        fake_presence_broadcast,
    )

    with TestClient(app) as client, client.websocket_connect(
        "/api/v1/ws",
        headers={"origin": "http://localhost:3000"},
    ) as old_socket:

        assert manager.is_connected(user.id)

        # A second connection replaces the first one.
        with client.websocket_connect(
            "/api/v1/ws",
            headers={"origin": "http://localhost:3000"},
        ):
            assert manager.is_connected(user.id)

            # Only the first connection established the user's
            # online status.
            assert presence_events == [
                (user.id, "presence.online"),
            ]

            # Disconnect the old socket while the new one remains.
            old_socket.close()

            # The user must remain online.
            assert manager.is_connected(user.id)

            # The old socket must not announce the user offline.
            assert presence_events == [
                (user.id, "presence.online"),
            ]

        # The replacement socket has now disconnected.
        assert not manager.is_connected(user.id)

        assert presence_events == [
            (user.id, "presence.online"),
            (user.id, "presence.offline"),
        ]


async def test_presence_snapshot_includes_only_online_contacts(monkeypatch):
    from unittest.mock import AsyncMock

    user_id = uuid4()

    bob = SimpleNamespace(id=uuid4())
    charlie = SimpleNamespace(id=uuid4())
    david = SimpleNamespace(id=uuid4())

    contacts = [
        (SimpleNamespace(), bob),
        (SimpleNamespace(), charlie),
        (SimpleNamespace(), david),
    ]

    online_users = {bob.id, david.id}

    async def fake_get_by_owner(db, owner_id):
        assert owner_id == user_id
        return contacts

    def fake_is_connected(contact_user_id):
        return contact_user_id in online_users

    websocket = SimpleNamespace(send_json=AsyncMock())

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes.ContactRepository,
        "get_by_owner",
        fake_get_by_owner,
    )
    monkeypatch.setattr(
        manager,
        "is_connected",
        fake_is_connected,
    )

    await websocket_routes.send_presence_snapshot(
        user_id=user_id,
        websocket=websocket,
    )

    websocket.send_json.assert_awaited_once_with({
        "event": "presence.snapshot",
        "online_users": [
            str(bob.id),
            str(david.id),
        ],
    })


async def test_presence_snapshot_returns_empty_list_when_no_contacts_online(
    monkeypatch,
):
    from unittest.mock import AsyncMock

    user_id = uuid4()

    bob = SimpleNamespace(id=uuid4())
    charlie = SimpleNamespace(id=uuid4())

    async def fake_get_by_owner(db, owner_id):
        return [
            (SimpleNamespace(), bob),
            (SimpleNamespace(), charlie),
        ]

    def fake_is_connected(contact_user_id):
        return False

    websocket = SimpleNamespace(send_json=AsyncMock())

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes.ContactRepository,
        "get_by_owner",
        fake_get_by_owner,
    )
    monkeypatch.setattr(
        manager,
        "is_connected",
        fake_is_connected,
    )

    await websocket_routes.send_presence_snapshot(
        user_id=user_id,
        websocket=websocket,
    )

    websocket.send_json.assert_awaited_once_with({
        "event": "presence.snapshot",
        "online_users": [],
    })



def test_new_connection_receives_online_contacts_snapshot(monkeypatch):
    alice = SimpleNamespace(id=uuid4())
    session = SimpleNamespace(id=uuid4())
    bob = SimpleNamespace(id=uuid4())

    async def fake_auth(websocket, db):
        return alice, session

    async def fake_get_by_owner(db, owner_id):
        assert owner_id == alice.id
        return [(SimpleNamespace(), bob)]

    async def fake_presence_broadcast(user_id, event):
        pass

    def fake_is_connected(user_id):
        return user_id == bob.id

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
        websocket_routes.ContactRepository,
        "get_by_owner",
        fake_get_by_owner,
    )
    monkeypatch.setattr(
        websocket_routes,
        "broadcast_presence_event",
        fake_presence_broadcast,
    )
    monkeypatch.setattr(
        manager,
        "is_connected",
        fake_is_connected,
    )

    with TestClient(app) as client, client.websocket_connect(
        "/api/v1/ws",
        headers={"origin": "http://localhost:3000"},
    ) as websocket:
        snapshot = websocket.receive_json()

        assert snapshot == {
            "event": "presence.snapshot",
            "online_users": [str(bob.id)],
        }

async def test_message_delivered_event_notifies_sender(monkeypatch):
    from datetime import UTC, datetime
    from unittest.mock import AsyncMock

    user_id = uuid4()
    sender_id = uuid4()
    message_id = uuid4()
    

    user = SimpleNamespace(id=user_id)
    message = SimpleNamespace(sender_id=sender_id)
    delivered_at = datetime.now(UTC)

    receipt = SimpleNamespace(
        message_id=message_id,
        user_id=user_id,
        delivered_at=delivered_at,
        read_at=None,
    )

    class FakeDatabase:
        async def get(self, model, object_id):
            assert object_id == user_id
            return user

        async def commit(self):
            pass

    class FakeDatabaseContext:
        async def __aenter__(self):
            return FakeDatabase()

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

    async def fake_mark_delivered(db, *, message_id, user):
        assert message_id == message_id_value
        assert user.id == user_id
        return receipt

    async def fake_get_message(db, requested_message_id):
        assert requested_message_id == message_id
        return message

    websocket = SimpleNamespace(
        send_json=AsyncMock(),
    )

    sender_notification = AsyncMock()

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeDatabaseContext,
    )
    monkeypatch.setattr(
        websocket_routes.MessageService,
        "mark_message_delivered",
        fake_mark_delivered,
    )
    monkeypatch.setattr(
        websocket_routes.MessageRepository,
        "get_by_id",
        fake_get_message,
    )
    monkeypatch.setattr(
        manager,
        "is_connected",
        lambda connected_user_id: connected_user_id == sender_id,
    )
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        sender_notification,
    )

    message_id_value = message_id

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=user_id,
        payload={
            "event": "message.delivered",
            "message_id": str(message_id),
        },
    )

    # Recipient receives acknowledgement.
    websocket.send_json.assert_awaited_once_with({
        "event": "message.delivered.acknowledged",
        "message_id": str(message_id),
        "delivered_at": delivered_at.isoformat(),
    })

    # Original sender receives delivery notification.
    sender_notification.assert_awaited_once_with(
        user_id=sender_id,
        message={
            "event": "message.delivered",
            "message_id": str(message_id),
            "user_id": str(user_id),
            "delivered_at": delivered_at.isoformat(),
        },
    )

async def test_message_delivery_is_saved_when_sender_is_offline(monkeypatch):
    from datetime import UTC, datetime
    from unittest.mock import AsyncMock

    user_id = uuid4()
    sender_id = uuid4()
    message_id = uuid4()
    delivered_at = datetime.now(UTC)

    user = SimpleNamespace(id=user_id)
    message = SimpleNamespace(sender_id=sender_id)

    receipt = SimpleNamespace(
        message_id=message_id,
        user_id=user_id,
        delivered_at=delivered_at,
        read_at=None,
    )

    class FakeDatabase:
        committed = False

        async def get(self, model, object_id):
            return user

        async def commit(self):
            self.committed = True

    database = FakeDatabase()

    class FakeDatabaseContext:
        async def __aenter__(self):
            return database

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

    async def fake_mark_delivered(db, *, message_id, user):
        return receipt

    async def fake_get_message(db, requested_message_id):
        return message

    websocket = SimpleNamespace(send_json=AsyncMock())
    sender_notification = AsyncMock()

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeDatabaseContext,
    )
    monkeypatch.setattr(
        websocket_routes.MessageService,
        "mark_message_delivered",
        fake_mark_delivered,
    )
    monkeypatch.setattr(
        websocket_routes.MessageRepository,
        "get_by_id",
        fake_get_message,
    )
    monkeypatch.setattr(
        manager,
        "is_connected",
        lambda connected_user_id: False,
    )
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        sender_notification,
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=user_id,
        payload={
            "event": "message.delivered",
            "message_id": str(message_id),
        },
    )

    assert database.committed is True

    websocket.send_json.assert_awaited_once_with({
        "event": "message.delivered.acknowledged",
        "message_id": str(message_id),
        "delivered_at": delivered_at.isoformat(),
    })

    sender_notification.assert_not_awaited()
    
async def test_message_delivered_rejects_invalid_message_id():
    from unittest.mock import AsyncMock

    websocket = SimpleNamespace(send_json=AsyncMock())

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=uuid4(),
        payload={
            "event": "message.delivered",
            "message_id": "not-a-valid-uuid",
        },
    )

    websocket.send_json.assert_awaited_once_with({
        "event": "error",
        "code": "invalid_message_id",
    })

async def test_message_delivered_rejects_user_without_conversation_access(
    monkeypatch,
):
    from unittest.mock import AsyncMock

    user_id = uuid4()
    message_id = uuid4()

    user = SimpleNamespace(id=user_id)

    class FakeDatabase:
        async def get(self, model, object_id):
            return user

    class FakeDatabaseContext:
        async def __aenter__(self):
            return FakeDatabase()

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

    async def reject_delivery(db, *, message_id, user):
        raise websocket_routes.ConversationAccessError(
            "Conversation not found."
        )

    websocket = SimpleNamespace(send_json=AsyncMock())

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeDatabaseContext,
    )
    monkeypatch.setattr(
        websocket_routes.MessageService,
        "mark_message_delivered",
        reject_delivery,
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=user_id,
        payload={
            "event": "message.delivered",
            "message_id": str(message_id),
        },
    )

    websocket.send_json.assert_awaited_once_with({
        "event": "error",
        "code": "conversation_access_denied",
    })


@pytest.mark.asyncio
async def test_message_read_event_notifies_sender(monkeypatch):
    from datetime import UTC, datetime
    from unittest.mock import AsyncMock

    user_id = uuid4()
    sender_id = uuid4()
    message_id = uuid4()
    read_at = datetime.now(UTC)

    receipt = SimpleNamespace(read_at=read_at)
    message = SimpleNamespace(sender_id=sender_id)

    db = SimpleNamespace(
        get=AsyncMock(return_value=SimpleNamespace(id=user_id)),
        commit=AsyncMock(),
    )

    websocket = SimpleNamespace(
        send_json=AsyncMock(),
    )

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        lambda: FakeSessionContext(),
    )

    monkeypatch.setattr(
        websocket_routes.MessageService,
        "mark_message_read",
        AsyncMock(return_value=receipt),
    )

    monkeypatch.setattr(
        websocket_routes.MessageRepository,
        "get_by_id",
        AsyncMock(return_value=message),
    )

    monkeypatch.setattr(
        websocket_routes.manager,
        "is_connected",
        lambda connected_user_id: connected_user_id == sender_id,
    )

    send_personal_message = AsyncMock()

    monkeypatch.setattr(
        websocket_routes.manager,
        "send_personal_message",
        send_personal_message,
    )

    # Capture the fake database used by the handler.
    async def fake_get_db():
        return db

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        lambda: FakeSessionContextWithDB(db),
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=user_id,
        payload={
            "event": "message.read",
            "message_id": str(message_id),
        },
    )

    websocket.send_json.assert_awaited_once_with({
        "event": "message.read.acknowledged",
        "message_id": str(message_id),
        "read_at": read_at.isoformat(),
    })

    send_personal_message.assert_awaited_once_with(
        user_id=sender_id,
        message={
            "event": "message.read",
            "message_id": str(message_id),
            "user_id": str(user_id),
            "read_at": read_at.isoformat(),
        },
    )


@pytest.mark.asyncio
async def test_message_read_is_saved_when_sender_is_offline(monkeypatch):
    from datetime import UTC, datetime
    from unittest.mock import AsyncMock

    user_id = uuid4()
    sender_id = uuid4()
    message_id = uuid4()
    read_at = datetime.now(UTC)

    receipt = SimpleNamespace(read_at=read_at)
    message = SimpleNamespace(sender_id=sender_id)

    db = SimpleNamespace(
        get=AsyncMock(return_value=SimpleNamespace(id=user_id)),
        commit=AsyncMock(),
    )

    websocket = SimpleNamespace(
        send_json=AsyncMock(),
    )

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        lambda: FakeSessionContextWithDB(db),
    )

    monkeypatch.setattr(
        websocket_routes.MessageService,
        "mark_message_read",
        AsyncMock(return_value=receipt),
    )

    monkeypatch.setattr(
        websocket_routes.MessageRepository,
        "get_by_id",
        AsyncMock(return_value=message),
    )

    monkeypatch.setattr(
        websocket_routes.manager,
        "is_connected",
        lambda connected_user_id: False,
    )

    send_personal_message = AsyncMock()

    monkeypatch.setattr(
        websocket_routes.manager,
        "send_personal_message",
        send_personal_message,
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=user_id,
        payload={
            "event": "message.read",
            "message_id": str(message_id),
        },
    )

    websocket.send_json.assert_awaited_once_with({
        "event": "message.read.acknowledged",
        "message_id": str(message_id),
        "read_at": read_at.isoformat(),
    })

    db.commit.assert_awaited_once()
    send_personal_message.assert_not_awaited()

    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_message_read_rejects_invalid_message_id():
    from unittest.mock import AsyncMock

    websocket = SimpleNamespace(
        send_json=AsyncMock(),
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=uuid4(),
        payload={
            "event": "message.read",
            "message_id": "not-a-valid-uuid",
        },
    )

    websocket.send_json.assert_awaited_once_with({
        "event": "error",
        "code": "invalid_message_id",
    })


@pytest.mark.asyncio
async def test_message_read_rejects_user_without_conversation_access(
    monkeypatch,
):
    from unittest.mock import AsyncMock

    user_id = uuid4()
    message_id = uuid4()

    db = SimpleNamespace(
        get=AsyncMock(return_value=SimpleNamespace(id=user_id)),
        commit=AsyncMock(),
    )

    websocket = SimpleNamespace(
        send_json=AsyncMock(),
    )

    mark_message_read = AsyncMock(
        side_effect=websocket_routes.ConversationAccessError,
    )

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        lambda: FakeSessionContextWithDB(db),
    )

    monkeypatch.setattr(
        websocket_routes.MessageService,
        "mark_message_read",
        mark_message_read,
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=user_id,
        payload={
            "event": "message.read",
            "message_id": str(message_id),
        },
    )

    websocket.send_json.assert_awaited_once_with({
        "event": "error",
        "code": "conversation_access_denied",
    })

    mark_message_read.assert_awaited_once()
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_message_read_rejects_undelivered_message(monkeypatch):
    from unittest.mock import AsyncMock

    user_id = uuid4()
    message_id = uuid4()

    db = SimpleNamespace(
        get=AsyncMock(return_value=SimpleNamespace(id=user_id)),
        commit=AsyncMock(),
    )

    websocket = SimpleNamespace(
        send_json=AsyncMock(),
    )

    mark_message_read = AsyncMock(
        side_effect=websocket_routes.InvalidMessageError(
            "Message must be delivered before it can be read."
        ),
    )

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        lambda: FakeSessionContextWithDB(db),
    )

    monkeypatch.setattr(
        websocket_routes.MessageService,
        "mark_message_read",
        mark_message_read,
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=user_id,
        payload={
            "event": "message.read",
            "message_id": str(message_id),
        },
    )

    websocket.send_json.assert_awaited_once_with({
        "event": "error",
        "code": "message_not_delivered",
    })

    db.commit.assert_not_awaited()




async def test_call_offer_and_answer_are_forwarded_to_other_participant(
    monkeypatch,
):
    from unittest.mock import AsyncMock

    caller_id = uuid4()
    recipient_id = uuid4()
    call_id = uuid4()

    async def fake_authorize_signaling(db, *, call_id, user_id):
        assert call_id == expected_call_id

        if user_id == caller_id:
            return (
                SimpleNamespace(initiator_id=caller_id),
                recipient_id,
            )

        assert user_id == recipient_id
        return (
            SimpleNamespace(initiator_id=caller_id),
            caller_id,
        )

    send_notification = AsyncMock()
    websocket = SimpleNamespace(send_json=AsyncMock())

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes.CallService,
        "authorize_signaling",
        fake_authorize_signaling,
    )
    monkeypatch.setattr(
        manager,
        "is_connected",
        lambda user_id: user_id in (caller_id, recipient_id),
    )
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        send_notification,
    )

    expected_call_id = call_id

    for event, description_type, sender_id, target_id in (
        ("call.offer", "offer", caller_id, recipient_id),
        ("call.answer", "answer", recipient_id, caller_id),
    ):
        description = {
            "type": description_type,
            "sdp": f"example-{description_type}-sdp",
        }

        await websocket_routes.handle_room_event(
            websocket=websocket,
            user_id=sender_id,
            payload={
                "event": event,
                "call_id": str(call_id),
                "description": description,
            },
        )

        send_notification.assert_awaited_with(
            user_id=target_id,
            message={
                "event": event,
                "call_id": str(call_id),
                "sender_id": str(sender_id),
                "description": description,
            },
        )

    assert send_notification.await_count == 2
    websocket.send_json.assert_not_awaited()



async def test_call_ice_candidate_is_forwarded_to_other_participant(
    monkeypatch,
):
    from unittest.mock import AsyncMock

    caller_id = uuid4()
    recipient_id = uuid4()
    call_id = uuid4()

    candidate = {
        "candidate": "candidate:example",
        "sdpMid": "0",
        "sdpMLineIndex": 0,
        "usernameFragment": "example",
    }

    async def fake_authorize_signaling(db, *, call_id, user_id):
        return SimpleNamespace(id=call_id), recipient_id

    send_notification = AsyncMock()
    websocket = SimpleNamespace(send_json=AsyncMock())

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes.CallService,
        "authorize_signaling",
        fake_authorize_signaling,
    )
    monkeypatch.setattr(
        manager,
        "is_connected",
        lambda user_id: user_id == recipient_id,
    )
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        send_notification,
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=caller_id,
        payload={
            "event": "call.ice_candidate",
            "call_id": str(call_id),
            "candidate": candidate,
        },
    )

    send_notification.assert_awaited_once_with(
        user_id=recipient_id,
        message={
            "event": "call.ice_candidate",
            "call_id": str(call_id),
            "sender_id": str(caller_id),
            "candidate": candidate,
        },
    )


async def test_call_signaling_rejects_unauthorized_participant(
    monkeypatch,
):
    from unittest.mock import AsyncMock

    from app.services.call_service import CallNotFoundError

    caller_id = uuid4()
    call_id = uuid4()

    async def fake_authorize_signaling(db, *, call_id, user_id):
        raise CallNotFoundError("Call not found.")

    send_notification = AsyncMock()
    websocket = SimpleNamespace(send_json=AsyncMock())

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes.CallService,
        "authorize_signaling",
        fake_authorize_signaling,
    )
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        send_notification,
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=caller_id,
        payload={
            "event": "call.offer",
            "call_id": str(call_id),
            "description": {
                "type": "offer",
                "sdp": "example-sdp",
            },
        },
    )

    websocket.send_json.assert_awaited_once_with({
        "event": "error",
        "code": "call_not_found",
    })

    send_notification.assert_not_awaited()


async def test_call_signaling_rejects_invalid_sdp(
    monkeypatch,
):
    from unittest.mock import AsyncMock

    authorize_signaling = AsyncMock()
    send_notification = AsyncMock()
    websocket = SimpleNamespace(send_json=AsyncMock())

    monkeypatch.setattr(
        websocket_routes.CallService,
        "authorize_signaling",
        authorize_signaling,
    )
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        send_notification,
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=uuid4(),
        payload={
            "event": "call.offer",
            "call_id": str(uuid4()),
            "description": {
                "type": "answer",
                "sdp": "example-sdp",
            },
        },
    )

    websocket.send_json.assert_awaited_once_with({
        "event": "error",
        "code": "invalid_call_description",
    })

    authorize_signaling.assert_not_awaited()
    send_notification.assert_not_awaited()


async def test_call_signaling_rejects_invalid_ice_candidate(
    monkeypatch,
):
    from unittest.mock import AsyncMock

    authorize_signaling = AsyncMock()
    send_notification = AsyncMock()
    websocket = SimpleNamespace(send_json=AsyncMock())

    monkeypatch.setattr(
        websocket_routes.CallService,
        "authorize_signaling",
        authorize_signaling,
    )
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        send_notification,
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=uuid4(),
        payload={
            "event": "call.ice_candidate",
            "call_id": str(uuid4()),
            "candidate": {
                "candidate": "candidate:example",
                "sdpMLineIndex": "not-an-integer",
            },
        },
    )

    websocket.send_json.assert_awaited_once_with({
        "event": "error",
        "code": "invalid_ice_candidate",
    })

    authorize_signaling.assert_not_awaited()
    send_notification.assert_not_awaited()


async def test_call_signaling_accepts_empty_ice_candidate(
    monkeypatch,
):
    from unittest.mock import AsyncMock

    caller_id = uuid4()
    recipient_id = uuid4()
    call_id = uuid4()

    authorize_signaling = AsyncMock(
        return_value=(
            SimpleNamespace(initiator_id=caller_id),
            recipient_id,
        )
    )
    send_notification = AsyncMock(return_value=True)
    websocket = SimpleNamespace(send_json=AsyncMock())

    monkeypatch.setattr(
        websocket_routes.CallService,
        "authorize_signaling",
        authorize_signaling,
    )
    monkeypatch.setattr(manager, "is_connected", lambda user_id: True)
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        send_notification,
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=caller_id,
        payload={
            "event": "call.ice_candidate",
            "call_id": str(call_id),
            "candidate": {
                "candidate": "",
                "sdpMid": "0",
                "sdpMLineIndex": 0,
                "usernameFragment": "test-fragment",
            },
        },
    )

    send_notification.assert_awaited_once_with(
        message={
            "event": "call.ice_candidate",
            "call_id": str(call_id),
            "sender_id": str(caller_id),
            "candidate": {
                "candidate": "",
                "sdpMid": "0",
                "sdpMLineIndex": 0,
                "usernameFragment": "test-fragment",
            },
        },
        user_id=recipient_id,
    )
    websocket.send_json.assert_not_awaited()


async def test_call_signaling_rejects_whitespace_ice_candidate(
    monkeypatch,
):
    from unittest.mock import AsyncMock

    authorize_signaling = AsyncMock()
    send_notification = AsyncMock()
    websocket = SimpleNamespace(send_json=AsyncMock())

    monkeypatch.setattr(
        websocket_routes.CallService,
        "authorize_signaling",
        authorize_signaling,
    )
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        send_notification,
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=uuid4(),
        payload={
            "event": "call.ice_candidate",
            "call_id": str(uuid4()),
            "candidate": {"candidate": "   "},
        },
    )

    websocket.send_json.assert_awaited_once_with({
        "event": "error",
        "code": "invalid_ice_candidate",
    })
    authorize_signaling.assert_not_awaited()
    send_notification.assert_not_awaited()


async def test_call_signaling_rejects_missing_ice_candidate(
    monkeypatch,
):
    from unittest.mock import AsyncMock

    authorize_signaling = AsyncMock()
    send_notification = AsyncMock()
    websocket = SimpleNamespace(send_json=AsyncMock())

    monkeypatch.setattr(
        websocket_routes.CallService,
        "authorize_signaling",
        authorize_signaling,
    )
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        send_notification,
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=uuid4(),
        payload={
            "event": "call.ice_candidate",
            "call_id": str(uuid4()),
            "candidate": {},
        },
    )

    websocket.send_json.assert_awaited_once_with({
        "event": "error",
        "code": "invalid_ice_candidate",
    })
    authorize_signaling.assert_not_awaited()
    send_notification.assert_not_awaited()


async def test_call_signaling_rejects_oversized_ice_candidate(
    monkeypatch,
):
    from unittest.mock import AsyncMock

    authorize_signaling = AsyncMock()
    send_notification = AsyncMock()
    websocket = SimpleNamespace(send_json=AsyncMock())

    monkeypatch.setattr(
        websocket_routes.CallService,
        "authorize_signaling",
        authorize_signaling,
    )
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        send_notification,
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=uuid4(),
        payload={
            "event": "call.ice_candidate",
            "call_id": str(uuid4()),
            "candidate": {
                "candidate": "x" * 8193,
            },
        },
    )

    websocket.send_json.assert_awaited_once_with({
        "event": "error",
        "code": "invalid_ice_candidate",
    })
    authorize_signaling.assert_not_awaited()
    send_notification.assert_not_awaited()


async def test_call_signaling_rejects_invalid_username_fragment(
    monkeypatch,
):
    from unittest.mock import AsyncMock

    authorize_signaling = AsyncMock()
    send_notification = AsyncMock()
    websocket = SimpleNamespace(send_json=AsyncMock())

    monkeypatch.setattr(
        websocket_routes.CallService,
        "authorize_signaling",
        authorize_signaling,
    )
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        send_notification,
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=uuid4(),
        payload={
            "event": "call.ice_candidate",
            "call_id": str(uuid4()),
            "candidate": {
                "candidate": "candidate:example",
                "usernameFragment": 123,
            },
        },
    )

    websocket.send_json.assert_awaited_once_with({
        "event": "error",
        "code": "invalid_ice_candidate",
    })
    authorize_signaling.assert_not_awaited()
    send_notification.assert_not_awaited()


async def test_call_signaling_rejects_offer_from_recipient(monkeypatch):
    from unittest.mock import AsyncMock

    caller_id = uuid4()
    recipient_id = uuid4()
    call_id = uuid4()

    authorize = AsyncMock(
        return_value=(
            SimpleNamespace(initiator_id=caller_id),
            caller_id,
        )
    )
    send_notification = AsyncMock()
    websocket = SimpleNamespace(send_json=AsyncMock())

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes.CallService,
        "authorize_signaling",
        authorize,
    )
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        send_notification,
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=recipient_id,
        payload={
            "event": "call.offer",
            "call_id": str(call_id),
            "description": {
                "type": "offer",
                "sdp": "example-sdp",
            },
        },
    )

    websocket.send_json.assert_awaited_once_with({
        "event": "error",
        "code": "invalid_call_signaling_role",
    })
    send_notification.assert_not_awaited()


async def test_call_signaling_rejects_answer_from_initiator(monkeypatch):
    from unittest.mock import AsyncMock

    caller_id = uuid4()
    recipient_id = uuid4()
    call_id = uuid4()

    authorize = AsyncMock(
        return_value=(
            SimpleNamespace(initiator_id=caller_id),
            recipient_id,
        )
    )
    send_notification = AsyncMock()
    websocket = SimpleNamespace(send_json=AsyncMock())

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes.CallService,
        "authorize_signaling",
        authorize,
    )
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        send_notification,
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=caller_id,
        payload={
            "event": "call.answer",
            "call_id": str(call_id),
            "description": {
                "type": "answer",
                "sdp": "example-sdp",
            },
        },
    )

    websocket.send_json.assert_awaited_once_with({
        "event": "error",
        "code": "invalid_call_signaling_role",
    })
    send_notification.assert_not_awaited()


async def test_call_signaling_rejects_call_that_is_not_ongoing(monkeypatch):
    from unittest.mock import AsyncMock

    from app.services.call_service import CallStateError

    authorize = AsyncMock(
        side_effect=CallStateError("Call is not ongoing.")
    )
    send_notification = AsyncMock()
    websocket = SimpleNamespace(send_json=AsyncMock())

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes.CallService,
        "authorize_signaling",
        authorize,
    )
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        send_notification,
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=uuid4(),
        payload={
            "event": "call.offer",
            "call_id": str(uuid4()),
            "description": {
                "type": "offer",
                "sdp": "example-sdp",
            },
        },
    )

    websocket.send_json.assert_awaited_once_with({
        "event": "error",
        "code": "call_not_ongoing",
    })
    send_notification.assert_not_awaited()


async def test_call_signaling_rejects_disconnected_recipient(monkeypatch):
    from unittest.mock import AsyncMock

    caller_id = uuid4()
    recipient_id = uuid4()
    call_id = uuid4()

    authorize = AsyncMock(
        return_value=(
            SimpleNamespace(initiator_id=caller_id),
            recipient_id,
        )
    )
    send_notification = AsyncMock()
    websocket = SimpleNamespace(send_json=AsyncMock())

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes.CallService,
        "authorize_signaling",
        authorize,
    )
    monkeypatch.setattr(
        manager,
        "is_connected",
        lambda user_id: False,
    )
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        send_notification,
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=caller_id,
        payload={
            "event": "call.offer",
            "call_id": str(call_id),
            "description": {
                "type": "offer",
                "sdp": "example-sdp",
            },
        },
    )

    websocket.send_json.assert_awaited_once_with({
        "event": "error",
        "code": "call_participant_disconnected",
    })
    send_notification.assert_not_awaited()


async def test_call_signaling_reports_delivery_failure(monkeypatch):
    from unittest.mock import AsyncMock

    caller_id = uuid4()
    recipient_id = uuid4()
    call_id = uuid4()

    authorize = AsyncMock(
        return_value=(
            SimpleNamespace(initiator_id=caller_id),
            recipient_id,
        )
    )
    send_notification = AsyncMock(return_value=False)
    websocket = SimpleNamespace(send_json=AsyncMock())

    monkeypatch.setattr(
        websocket_routes,
        "AsyncSessionLocal",
        FakeSessionContext,
    )
    monkeypatch.setattr(
        websocket_routes.CallService,
        "authorize_signaling",
        authorize,
    )
    monkeypatch.setattr(
        manager,
        "is_connected",
        lambda user_id: True,
    )
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        send_notification,
    )

    await websocket_routes.handle_room_event(
        websocket=websocket,
        user_id=caller_id,
        payload={
            "event": "call.offer",
            "call_id": str(call_id),
            "description": {
                "type": "offer",
                "sdp": "example-sdp",
            },
        },
    )

    send_notification.assert_awaited_once()
    websocket.send_json.assert_awaited_once_with({
        "event": "error",
        "code": "call_signaling_delivery_failed",
    })


async def test_status_broadcast_skips_offline_recipient(monkeypatch):
    recipient_id = uuid4()
    sent_messages = []

    def fake_is_connected(user_id):
        assert user_id == recipient_id
        return False

    async def fake_send_personal_message(message, user_id):
        sent_messages.append((user_id, message))

    monkeypatch.setattr(
        manager,
        "is_connected",
        fake_is_connected,
    )
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        fake_send_personal_message,
    )

    await websocket_routes.broadcast_status_event(
        recipient_id=recipient_id,
        payload={
            "event": "status.reaction",
            "status_id": str(uuid4()),
        },
    )

    assert sent_messages == []