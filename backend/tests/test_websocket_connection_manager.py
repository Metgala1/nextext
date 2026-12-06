import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import WebSocket

from app.websockets.connection_manager import ConnectionManager


@pytest.mark.asyncio
async def test_connect_registers_user():
    manager = ConnectionManager()
    user_id = uuid.uuid4()

    websocket = AsyncMock(spec=WebSocket)

    await manager.connect(user_id, websocket)

    websocket.accept.assert_awaited_once()
    assert manager.active_connections[user_id] is websocket
    assert manager.is_connected(user_id) is True
    
def test_disconnect_removes_user():
    manager = ConnectionManager()
    user_id = uuid.uuid4()

    websocket = AsyncMock(spec=WebSocket)
    manager.active_connections[user_id] = websocket

    manager.disconnect(user_id, websocket)

    assert user_id not in manager.active_connections
    assert manager.is_connected(user_id) is False

@pytest.mark.asyncio
async def test_old_connection_cannot_remove_new_connection():
    manager = ConnectionManager()
    user_id = uuid.uuid4()

    old_websocket = AsyncMock(spec=WebSocket)
    new_websocket = AsyncMock(spec=WebSocket)

    await manager.connect(user_id, old_websocket)
    await manager.connect(user_id, new_websocket)

    manager.disconnect(user_id, old_websocket)

    assert manager.active_connections[user_id] is new_websocket
    assert manager.is_connected(user_id) is True

@pytest.mark.asyncio
async def test_send_personal_message():
    manager = ConnectionManager()
    user_id = uuid.uuid4()

    websocket = AsyncMock(spec=WebSocket)
    manager.active_connections[user_id] = websocket

    message = {
        "event": "message.new",
        "data": {
            "content": "Hey Alice!",
        },
    }

    result = await manager.send_personal_message(message, user_id)

    websocket.send_json.assert_awaited_once_with(message)
    assert result is True

@pytest.mark.asyncio
async def test_send_personal_message_to_disconnected_user():
    manager = ConnectionManager()
    user_id = uuid.uuid4()

    message = {
        "event": "message.new",
        "data": {
            "content": "Hey Alice!",
        },
    }

    result = await manager.send_personal_message(message, user_id)

    assert result is False
    assert manager.is_connected(user_id) is False

@pytest.mark.asyncio
async def test_join_room_adds_connected_user():
    manager = ConnectionManager()
    user_id = uuid.uuid4()
    conversation_id = uuid.uuid4()

    websocket = AsyncMock(spec=WebSocket)
    await manager.connect(user_id, websocket)

    result = manager.join_room(conversation_id, user_id)

    assert result is True
    assert user_id in manager.active_rooms[conversation_id]

@pytest.mark.asyncio
async def test_leave_room_removes_user():
    manager = ConnectionManager()
    user_id = uuid.uuid4()
    conversation_id = uuid.uuid4()

    websocket = AsyncMock(spec=WebSocket)
    await manager.connect(user_id, websocket)
    manager.join_room(conversation_id, user_id)

    manager.leave_room(conversation_id, user_id)

    assert conversation_id not in manager.active_rooms
    

@pytest.mark.asyncio
async def test_disconnect_removes_user_from_all_rooms():
    manager = ConnectionManager()
    user_id = uuid.uuid4()

    conversation_ids = [uuid.uuid4() for _ in range(3)]
    websocket = AsyncMock(spec=WebSocket)

    await manager.connect(user_id, websocket)

    for conversation_id in conversation_ids:
        manager.join_room(conversation_id, user_id)

    manager.disconnect(user_id, websocket)

    assert manager.is_connected(user_id) is False

    for conversation_id in conversation_ids:
        assert conversation_id not in manager.active_rooms
        
@pytest.mark.asyncio
async def test_leaving_room_preserves_other_users():
    manager = ConnectionManager()

    alice_id = uuid.uuid4()
    bob_id = uuid.uuid4()
    conversation_id = uuid.uuid4()

    alice_socket = AsyncMock(spec=WebSocket)
    bob_socket = AsyncMock(spec=WebSocket)

    await manager.connect(alice_id, alice_socket)
    await manager.connect(bob_id, bob_socket)

    manager.join_room(conversation_id, alice_id)
    manager.join_room(conversation_id, bob_id)

    manager.leave_room(conversation_id, alice_id)

    assert conversation_id in manager.active_rooms
    assert alice_id not in manager.active_rooms[conversation_id]
    assert bob_id in manager.active_rooms[conversation_id]
    
def test_disconnected_user_cannot_join_room():
    manager = ConnectionManager()
    user_id = uuid.uuid4()
    conversation_id = uuid.uuid4()

    result = manager.join_room(conversation_id, user_id)

    assert result is False
    assert conversation_id not in manager.active_rooms

@pytest.mark.asyncio
async def test_old_connection_cannot_remove_new_connection_rooms():
    manager = ConnectionManager()

    user_id = uuid.uuid4()
    conversation_id = uuid.uuid4()

    old_websocket = AsyncMock(spec=WebSocket)
    new_websocket = AsyncMock(spec=WebSocket)

    await manager.connect(user_id, old_websocket)
    manager.join_room(conversation_id, user_id)

    await manager.connect(user_id, new_websocket)

    manager.disconnect(user_id, old_websocket)

    assert manager.active_connections[user_id] is new_websocket
    assert user_id in manager.active_rooms[conversation_id]
    
@pytest.mark.asyncio
async def test_broadcast_to_room_excludes_sender():
    manager = ConnectionManager()

    alice_id = uuid.uuid4()
    bob_id = uuid.uuid4()
    charlie_id = uuid.uuid4()
    conversation_id = uuid.uuid4()

    alice_ws = AsyncMock(spec=WebSocket)
    bob_ws = AsyncMock(spec=WebSocket)
    charlie_ws = AsyncMock(spec=WebSocket)

    await manager.connect(alice_id, alice_ws)
    await manager.connect(bob_id, bob_ws)
    await manager.connect(charlie_id, charlie_ws)

    manager.join_room(conversation_id, alice_id)
    manager.join_room(conversation_id, bob_id)
    manager.join_room(conversation_id, charlie_id)

    message = {"type": "new_message", "content": "Hello!"}

    await manager.broadcast_to_room(
        conversation_id,
        message,
        exclude_user_id=alice_id,
    )

    alice_ws.send_json.assert_not_awaited()
    bob_ws.send_json.assert_awaited_once_with(message)
    charlie_ws.send_json.assert_awaited_once_with(message)
    
@pytest.mark.asyncio
async def test_broadcast_to_room_skips_missing_connections():
    manager = ConnectionManager()

    alice_id = uuid.uuid4()
    bob_id = uuid.uuid4()
    conversation_id = uuid.uuid4()

    alice_ws = AsyncMock(spec=WebSocket)
    bob_ws = AsyncMock(spec=WebSocket)

    await manager.connect(alice_id, alice_ws)
    await manager.connect(bob_id, bob_ws)

    manager.join_room(conversation_id, alice_id)
    manager.join_room(conversation_id, bob_id)

    # Simulate a stale room entry.
    del manager.active_connections[bob_id]

    message = {"type": "new_message", "content": "Hello!"}

    await manager.broadcast_to_room(conversation_id, message)

    alice_ws.send_json.assert_awaited_once_with(message)
    bob_ws.send_json.assert_not_awaited()
    
@pytest.mark.asyncio
async def test_broadcast_continues_when_one_connection_fails():
    manager = ConnectionManager()

    alice_id = uuid.uuid4()
    bob_id = uuid.uuid4()
    charlie_id = uuid.uuid4()
    conversation_id = uuid.uuid4()

    alice_ws = AsyncMock(spec=WebSocket)
    bob_ws = AsyncMock(spec=WebSocket)
    charlie_ws = AsyncMock(spec=WebSocket)

    await manager.connect(alice_id, alice_ws)
    await manager.connect(bob_id, bob_ws)
    await manager.connect(charlie_id, charlie_ws)

    manager.join_room(conversation_id, alice_id)
    manager.join_room(conversation_id, bob_id)
    manager.join_room(conversation_id, charlie_id)

    bob_ws.send_json.side_effect = RuntimeError("Connection closed")

    message = {"type": "new_message", "content": "Hello!"}

    await manager.broadcast_to_room(conversation_id, message)

    bob_ws.send_json.assert_awaited_once_with(message)
    charlie_ws.send_json.assert_awaited_once_with(message)

    assert not manager.is_connected(bob_id)
    assert bob_id not in manager.active_rooms[conversation_id]

    assert manager.is_connected(alice_id)
    assert manager.is_connected(charlie_id)
    
@pytest.mark.asyncio
async def test_close_user_connection_closes_socket_and_cleans_rooms():
    manager = ConnectionManager()
    user_id = uuid.uuid4()
    conversation_id = uuid.uuid4()

    websocket = MagicMock()
    websocket.accept = AsyncMock()
    websocket.close = AsyncMock()

    await manager.connect(user_id, websocket)
    manager.join_room(conversation_id, user_id)

    result = await manager.close_user_connection(user_id)

    assert result is True
    websocket.close.assert_awaited_once_with(code=1008)
    assert not manager.is_connected(user_id)
    assert conversation_id not in manager.active_rooms


@pytest.mark.asyncio
async def test_close_user_connection_returns_false_when_disconnected():
    manager = ConnectionManager()
    user_id = uuid.uuid4()

    result = await manager.close_user_connection(user_id)

    assert result is False
    
@pytest.mark.asyncio
async def test_connect_stores_authenticated_session():
    manager = ConnectionManager()
    user_id = uuid.uuid4()
    session_id = uuid.uuid4()

    websocket = MagicMock()
    websocket.accept = AsyncMock()

    await manager.connect(
        user_id,
        websocket,
        session_id,
    )

    assert manager.active_sessions[user_id] == session_id


@pytest.mark.asyncio
async def test_disconnect_removes_authenticated_session():
    manager = ConnectionManager()
    user_id = uuid.uuid4()
    session_id = uuid.uuid4()

    websocket = MagicMock()
    websocket.accept = AsyncMock()

    await manager.connect(
        user_id,
        websocket,
        session_id,
    )

    manager.disconnect(user_id, websocket)

    assert user_id not in manager.active_sessions
    
def test_sync_room_members_removes_inactive_members():
    manager = ConnectionManager()

    conversation_id = uuid.uuid4()
    alice_id = uuid.uuid4()
    bob_id = uuid.uuid4()
    charlie_id = uuid.uuid4()

    manager.active_rooms[conversation_id] = {
        alice_id,
        bob_id,
        charlie_id,
    }

    removed_user_ids = manager.sync_room_members(
        conversation_id=conversation_id,
        active_member_ids={bob_id, charlie_id},
    )

    assert removed_user_ids == {alice_id}
    assert manager.active_rooms[conversation_id] == {
        bob_id,
        charlie_id,
    }


def test_sync_room_members_removes_empty_room():
    manager = ConnectionManager()

    conversation_id = uuid.uuid4()
    alice_id = uuid.uuid4()
    bob_id = uuid.uuid4()

    manager.active_rooms[conversation_id] = {
        alice_id,
        bob_id,
    }

    removed_user_ids = manager.sync_room_members(
        conversation_id=conversation_id,
        active_member_ids=set(),
    )

    assert removed_user_ids == {alice_id, bob_id}
    assert conversation_id not in manager.active_rooms


def test_sync_room_members_returns_empty_for_unknown_room():
    manager = ConnectionManager()
    conversation_id = uuid.uuid4()

    removed_user_ids = manager.sync_room_members(
        conversation_id=conversation_id,
        active_member_ids=set(),
    )

    assert removed_user_ids == set()