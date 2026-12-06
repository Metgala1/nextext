
import uuid

from fastapi import WebSocket, WebSocketDisconnect


class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[uuid.UUID, WebSocket] = {}
        self.active_rooms: dict[uuid.UUID, set[uuid.UUID]] = {}
        self.active_sessions: dict[uuid.UUID, uuid.UUID] = {}

    async def connect(
    self,
    user_id: uuid.UUID,
    websocket: WebSocket,
    session_id: uuid.UUID | None = None,
    ) -> None:
        await websocket.accept()

        self.active_connections[user_id] = websocket

        if session_id is not None:
            self.active_sessions[user_id] = session_id

    def disconnect(
    self,
    user_id: uuid.UUID,
    websocket: WebSocket,
    ) -> None:
        if self.active_connections.get(user_id) is not websocket:
            return

        del self.active_connections[user_id]
        self.active_sessions.pop(user_id, None)

        for conversation_id, room in list(self.active_rooms.items()):
            if user_id in room:
                self.leave_room(conversation_id, user_id)

    async def send_personal_message(
        self,
        message: dict,
        user_id: uuid.UUID,
    ) -> bool:
        websocket = self.active_connections.get(user_id)

        if websocket is None:
            return False

        await websocket.send_json(message)
        return True

    def is_connected(self, user_id: uuid.UUID) -> bool:
        return user_id in self.active_connections
    
    def join_room(
        self,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> bool:
        if user_id not in self.active_connections:
            return False
        
        self.active_rooms.setdefault(conversation_id , set()).add(user_id)
        
        return True
    
    def leave_room(
        self,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID
    ) -> None:
        room = self.active_rooms.get(conversation_id)
        
        if room is None:
            return 
        
        room.discard(user_id)
        
        if not room:
            del self.active_rooms[conversation_id]
            
    async def broadcast_to_room(
    self,
    conversation_id: uuid.UUID,
    message: dict,
    exclude_user_id: uuid.UUID | None = None,
    ) -> None:
        user_ids = self.active_rooms.get(conversation_id, set()).copy()

        for user_id in user_ids:
            if user_id == exclude_user_id:
                continue

            websocket = self.active_connections.get(user_id)

            if websocket is None:
                continue

            try:
                await websocket.send_json(message)
            except (WebSocketDisconnect, RuntimeError, OSError):
                self.disconnect(user_id, websocket)
                
    
    async def close_user_connection(
    self,
    user_id: uuid.UUID,
    code: int = 1008,
    ) -> bool:
        websocket = self.active_connections.get(user_id)

        if websocket is None:
            return False

        try:
            await websocket.close(code=code)
        except (RuntimeError, OSError):
            pass
        finally:
            self.disconnect(user_id, websocket)

        return True
    
    
    def sync_room_members(
        self,
        conversation_id: uuid.UUID,
        active_member_ids: set[uuid.UUID],
    ) -> set[uuid.UUID]:
        room = self.active_rooms.get(conversation_id)

        if room is None:
            return set()

        # Find users whose database membership is no longer active.
        removed_user_ids = room - active_member_ids

        # Remove them from the in-memory room.
        room.difference_update(removed_user_ids)

        # Remove empty rooms from the registry.
        if not room:
            del self.active_rooms[conversation_id]

        return removed_user_ids

        

manager = ConnectionManager()
