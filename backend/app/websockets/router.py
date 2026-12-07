
import asyncio
import json
import logging
from contextlib import suppress
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.db.database import AsyncSessionLocal
from app.dependencies.auth import (
    get_current_websocket_auth,
    is_websocket_session_valid,
)
from app.repositories.contact_repository import ContactRepository
from app.repositories.conversation_repository import ConversationRepository
from app.websockets.connection_manager import manager
from app.websockets.security import is_allowed_websocket_origin

router = APIRouter()
logger = logging.getLogger(__name__)

SESSION_VALIDATION_INTERVAL = 30


async def broadcast_presence_event(
    user_id: UUID,
    event: str,
) -> None:
    async with AsyncSessionLocal() as db:
        recipient_ids = await ContactRepository.get_contact_owner_ids(
            db=db,
            contact_user_id=user_id,
        )

    payload = {
        "event": event,
        "user_id": str(user_id),
    }

    for recipient_id in recipient_ids:
        if not manager.is_connected(recipient_id):
            continue

        try:
            await manager.send_personal_message(
                message=payload,
                user_id=recipient_id,
            )
        except (WebSocketDisconnect, RuntimeError, OSError):
            # A recipient may disconnect while we are sending.
            continue

async def send_presence_snapshot(
    user_id: UUID,
    websocket: WebSocket,
) -> None:
    async with AsyncSessionLocal() as db:
        contacts = await ContactRepository.get_by_owner(
            db=db,
            owner_id=user_id,
        )

    online_users = [
        str(contact_user.id)
        for _, contact_user in contacts
        if manager.is_connected(contact_user.id)
    ]

    await websocket.send_json({
        "event": "presence.snapshot",
        "online_users": online_users,
    })

async def monitor_websocket_session(
    websocket: WebSocket,
    user_id,
    session_id,
) -> None:
    while True:
        await asyncio.sleep(SESSION_VALIDATION_INTERVAL)

        async with AsyncSessionLocal() as db:
            is_valid = await is_websocket_session_valid(
                db=db,
                user_id=user_id,
                session_id=session_id,
            )

        if not is_valid:
            await websocket.close(code=1008)
            return


async def synchronize_conversation_room(
    conversation_id: UUID,
) -> None:
    async with AsyncSessionLocal() as db:
        active_member_ids = (
            await ConversationRepository.get_active_member_ids(
                db=db,
                conversation_id=conversation_id,
            )
        )

    manager.sync_room_members(
        conversation_id=conversation_id,
        active_member_ids=set(active_member_ids),
    )


async def broadcast_conversation_event(
    conversation_id: UUID,
    payload: dict,
    exclude_user_id: UUID | None = None,
) -> None:
    await synchronize_conversation_room(conversation_id)

    await manager.broadcast_to_room(
        conversation_id=conversation_id,
        message=payload,
        exclude_user_id=exclude_user_id,
    )


async def handle_room_event(
    websocket: WebSocket,
    user_id: UUID,
    payload: dict,
) -> None:
    event = payload.get("event")

    supported_events = (
        "conversation.join",
        "conversation.leave",
        "typing.start",
        "typing.stop",
    )

    if event not in supported_events:
        await websocket.send_json({
            "event": "error",
            "code": "unsupported_event",
        })
        return

    conversation_id_value = payload.get("conversation_id")

    try:
        conversation_id = UUID(str(conversation_id_value))
    except (ValueError, TypeError, AttributeError):
        await websocket.send_json({
            "event": "error",
            "code": "invalid_conversation_id",
        })
        return

    if event == "conversation.join":
        async with AsyncSessionLocal() as db:
            conversation = (
                await ConversationRepository.get_user_conversation(
                    db=db,
                    conversation_id=conversation_id,
                    user_id=user_id,
                )
            )

        if conversation is None:
            await websocket.send_json({
                "event": "error",
                "code": "conversation_access_denied",
            })
            return

        manager.join_room(conversation_id, user_id)

        await websocket.send_json({
            "event": "conversation.joined",
            "conversation_id": str(conversation_id),
        })

    elif event == "conversation.leave":
        manager.leave_room(conversation_id, user_id)

        await websocket.send_json({
            "event": "conversation.left",
            "conversation_id": str(conversation_id),
        })

    elif event in ("typing.start", "typing.stop"):
        # The user must already belong to this active conversation.
        async with AsyncSessionLocal() as db:
            conversation = (
                await ConversationRepository.get_user_conversation(
                    db=db,
                    conversation_id=conversation_id,
                    user_id=user_id,
                )
            )

        if conversation is None:
            await websocket.send_json({
                "event": "error",
                "code": "conversation_access_denied",
            })
            return

        # The user must also have joined the WebSocket room.
        if user_id not in manager.active_rooms.get(conversation_id, set()):
            await websocket.send_json({
                "event": "error",
                "code": "conversation_not_joined",
            })
            return

        outgoing_event = (
            "typing.started"
            if event == "typing.start"
            else "typing.stopped"
        )

        await broadcast_conversation_event(
            conversation_id=conversation_id,
            payload={
                "event": outgoing_event,
                "conversation_id": str(conversation_id),
                "user_id": str(user_id),
            },
            exclude_user_id=user_id,
        )


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    origin = websocket.headers.get("origin")

    if not is_allowed_websocket_origin(origin):
        await websocket.close(code=1008)
        return

    async with AsyncSessionLocal() as db:
        authentication = await get_current_websocket_auth(
            websocket=websocket,
            db=db,
        )

    if authentication is None:
        await websocket.close(code=1008)
        return

    user, session = authentication

    was_connected = manager.is_connected(user.id)
    
    # Accept and register the WebSocket first.
    await manager.connect(
        user.id,
        websocket,
        session.id,
    )


    try:
        await send_presence_snapshot(
            user_id=user.id,
            websocket=websocket
        )

    except Exception:
        logger.exception(
            "Failed to send presence snapshot for user %s",
            user.id
        )

    if not was_connected:
        try:
            await broadcast_presence_event(
                user_id=user.id,
                event="presence.online",
            )
        except Exception:
            logger.exception(
                "Failed to broadcast online presence for user %s",
                user.id,
            )

    validation_task = asyncio.create_task(
        monitor_websocket_session(
            websocket=websocket,
            user_id=user.id,
            session_id=session.id,
        )
    )

    try:
        while True:
            message = await websocket.receive_text()

            try:
                payload = json.loads(message)
            except json.JSONDecodeError:
                await websocket.send_json({
                    "event": "error",
                    "code": "invalid_json",
                })
                continue

            if not isinstance(payload, dict):
                await websocket.send_json({
                    "event": "error",
                    "code": "invalid_payload",
                })
                continue

            await handle_room_event(
                websocket=websocket,
                user_id=user.id,
                payload=payload,
            )

    except WebSocketDisconnect:
        pass

    finally:
        validation_task.cancel()

        with suppress(asyncio.CancelledError):
            await validation_task

        # Only the currently registered socket can announce offline.
        is_current_connection = (
            manager.active_connections.get(user.id) is websocket
        )

        manager.disconnect(user.id, websocket)

        if is_current_connection:
            try:
                await broadcast_presence_event(
                    user_id=user.id,
                    event="presence.offline",
                )
            except Exception:
                logger.exception(
                    "Failed to broadcast offline presence for user %s",
                    user.id,
                )
