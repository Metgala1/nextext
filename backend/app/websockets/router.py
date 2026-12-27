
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
from app.models.user import User
from app.repositories.contact_repository import ContactRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_repository import MessageRepository
from app.services.call_service import (
    CallNotFoundError,
    CallService,
    CallStateError,
)
from app.services.conversation_authorization_service import (
    ConversationAccessError,
)
from app.services.message_service import (
    InvalidMessageError,
    MessageNotFoundError,
    MessageService,
)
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
        

async def broadcast_status_event(
    recipient_id: UUID,
    payload: dict,
) -> None:
    if not manager.is_connected(recipient_id):
        return

    try:
        await manager.send_personal_message(
            message=payload,
            user_id=recipient_id,
        )
    except (WebSocketDisconnect, RuntimeError, OSError):
        logger.warning(
            "Could not send status event to user %s",
            recipient_id,
        )


async def handle_call_signaling_event(
    websocket: WebSocket,
    user_id: UUID,
    payload: dict,
    event: str,
) -> None:
    try:
        call_id = UUID(str(payload.get("call_id")))
    except (ValueError, TypeError, AttributeError):
        await websocket.send_json({
            "event": "error",
            "code": "invalid_call_id",
        })
        return

    # Validate the event-specific WebRTC data.
    if event in ("call.offer", "call.answer"):
        description = payload.get("description")

        expected_type = (
            "offer" if event == "call.offer" else "answer"
        )

        if (
            not isinstance(description, dict)
            or description.get("type") != expected_type
            or not isinstance(description.get("sdp"), str)
            or not description["sdp"]
            or len(description["sdp"]) > 65536
        ):
            await websocket.send_json({
                "event": "error",
                "code": "invalid_call_description",
            })
            return

        signaling_data = {
            "description": {
                "type": expected_type,
                "sdp": description["sdp"],
            },
        }

    else:
        candidate = payload.get("candidate")

        candidate_value = (
            candidate.get("candidate")
            if isinstance(candidate, dict)
            else None
        )

        if (
            not isinstance(candidate, dict)
            or not isinstance(candidate_value, str)
            or (
                candidate_value != ""
                and not candidate_value.strip()
            )
            or len(candidate_value) > 8192
        ):
            await websocket.send_json({
                "event": "error",
                "code": "invalid_ice_candidate",
            })
            return

        sdp_mid = candidate.get("sdpMid")
        sdp_mline_index = candidate.get("sdpMLineIndex")
        username_fragment = candidate.get("usernameFragment")

        if (
            sdp_mid is not None
            and (
                not isinstance(sdp_mid, str)
                or len(sdp_mid) > 256
            )
        ):
            await websocket.send_json({
                "event": "error",
                "code": "invalid_ice_candidate",
            })
            return

        if (
            sdp_mline_index is not None
            and (
                type(sdp_mline_index) is not int
                or sdp_mline_index < 0
            )
        ):
            await websocket.send_json({
                "event": "error",
                "code": "invalid_ice_candidate",
            })
            return

        if (
            username_fragment is not None
            and (
                not isinstance(username_fragment, str)
                or len(username_fragment) > 256
            )
        ):
            await websocket.send_json({
                "event": "error",
                "code": "invalid_ice_candidate",
            })
            return

        signaling_data = {
            "candidate": {
                "candidate": candidate_value,
                "sdpMid": sdp_mid,
                "sdpMLineIndex": sdp_mline_index,
                "usernameFragment": username_fragment,
            },
        }

    # Authorize the sender and derive the recipient from persisted data.
    async with AsyncSessionLocal() as db:
        try:
            call, recipient_id = (
                await CallService.authorize_signaling(
                    db=db,
                    call_id=call_id,
                    user_id=user_id,
                )
            )
        except CallNotFoundError:
            await websocket.send_json({
                "event": "error",
                "code": "call_not_found",
            })
            return
        except CallStateError:
            await websocket.send_json({
                "event": "error",
                "code": "call_not_ongoing",
            })
            return

    # Offers must come from the initiator; answers from the recipient.
    if event == "call.offer" and call.initiator_id != user_id:
        await websocket.send_json({
            "event": "error",
            "code": "invalid_call_signaling_role",
        })
        return

    if event == "call.answer" and call.initiator_id == user_id:
        await websocket.send_json({
            "event": "error",
            "code": "invalid_call_signaling_role",
        })
        return

    if not manager.is_connected(recipient_id):
        await websocket.send_json({
            "event": "error",
            "code": "call_participant_disconnected",
        })
        return

    outgoing_payload = {
        "event": event,
        "call_id": str(call_id),
        "sender_id": str(user_id),
        **signaling_data,
    }

    try:
        sent = await manager.send_personal_message(
            message=outgoing_payload,
            user_id=recipient_id,
        )
    except (WebSocketDisconnect, RuntimeError, OSError):
        sent = False

    if not sent:
        await websocket.send_json({
            "event": "error",
            "code": "call_signaling_delivery_failed",
        })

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
    user_id: UUID,
    session_id: UUID,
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

async def broadcast_inbox_event(
    conversation_id: UUID,
    payload: dict,
    exclude_user_id: UUID | None = None,
) -> None:
    async with AsyncSessionLocal() as db:
        active_member_ids = (
            await ConversationRepository.get_active_member_ids(
                db=db,
                conversation_id=conversation_id,
            )
        )

    for recipient_id in active_member_ids:
        if recipient_id == exclude_user_id:
            continue

        if not manager.is_connected(recipient_id):
            continue

        try:
            await manager.send_personal_message(
                message=payload,
                user_id=recipient_id,
            )
        except (WebSocketDisconnect, RuntimeError, OSError):
            logger.warning(
                "Could not send inbox event to user %s "
                "for conversation %s",
                recipient_id,
                conversation_id,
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
        "message.delivered",
        "message.read",
        "call.offer",
        "call.answer",
        "call.ice_candidate",
    )

    if event not in supported_events:
        await websocket.send_json({
            "event": "error",
            "code": "unsupported_event",
        })
        return
    
    if event in (
        "call.offer",
        "call.answer",
        "call.ice_candidate",
    ):
        await handle_call_signaling_event(
            websocket=websocket,
            user_id=user_id,
            payload=payload,
            event=event,
        )
        return

    # Handle delivery acknowledgements separately because they
    # require a message_id, not a conversation_id.
    if event == "message.delivered":
        try:
            message_id = UUID(str(payload.get("message_id")))
        except (ValueError, TypeError, AttributeError):
            await websocket.send_json({
                "event": "error",
                "code": "invalid_message_id",
            })
            return

        async with AsyncSessionLocal() as db:
            user = await db.get(User, user_id)

            if user is None:
                await websocket.send_json({
                    "event": "error",
                    "code": "user_not_found",
                })
                return

            try:
                receipt = await MessageService.mark_message_delivered(
                    db,
                    message_id=message_id,
                    user=user,
                )
            except ConversationAccessError:
                await websocket.send_json({
                    "event": "error",
                    "code": "conversation_access_denied",
                })
                return
            except MessageNotFoundError:
                await websocket.send_json({
                    "event": "error",
                    "code": "message_receipt_not_found",
                })
                return

            message = await MessageRepository.get_by_id(
                db,
                message_id,
            )

            sender_id = (
                message.sender_id
                if message is not None
                else None
            )

            await db.commit()

            delivered_at = receipt.delivered_at.isoformat()

        await websocket.send_json({
            "event": "message.delivered.acknowledged",
            "message_id": str(message_id),
            "delivered_at": delivered_at,
        })

        if sender_id is not None and manager.is_connected(sender_id):
            try:
                await manager.send_personal_message(
                    user_id=sender_id,
                    message={
                        "event": "message.delivered",
                        "message_id": str(message_id),
                        "user_id": str(user_id),
                        "delivered_at": delivered_at,
                    },
                )
            except (WebSocketDisconnect, RuntimeError, OSError):
                logger.warning(
                    "Could not notify sender %s about delivery "
                    "of message %s",
                    sender_id,
                    message_id,
                )

        return

    # Handle read acknowledgements separately because they
    # also require a message_id, not a conversation_id.
    if event == "message.read":
        try:
            message_id = UUID(str(payload.get("message_id")))
        except (ValueError, TypeError, AttributeError):
            await websocket.send_json({
                "event": "error",
                "code": "invalid_message_id",
            })
            return

        async with AsyncSessionLocal() as db:
            user = await db.get(User, user_id)

            if user is None:
                await websocket.send_json({
                    "event": "error",
                    "code": "user_not_found",
                })
                return

            try:
                receipt = await MessageService.mark_message_read(
                    db,
                    message_id=message_id,
                    user=user,
                )
            except ConversationAccessError:
                await websocket.send_json({
                    "event": "error",
                    "code": "conversation_access_denied",
                })
                return
            except MessageNotFoundError:
                await websocket.send_json({
                    "event": "error",
                    "code": "message_receipt_not_found",
                })
                return
            except InvalidMessageError:
                await websocket.send_json({
                    "event": "error",
                    "code": "message_not_delivered",
                })
                return

            message = await MessageRepository.get_by_id(
                db,
                message_id,
            )

            sender_id = (
                message.sender_id
                if message is not None
                else None
            )

            # Persist both the per-message read receipt and the
            # conversation-level read cursor before notifying anyone.
            await db.commit()

            read_at = receipt.read_at.isoformat()

        # Confirm the read acknowledgement to the recipient.
        await websocket.send_json({
            "event": "message.read.acknowledged",
            "message_id": str(message_id),
            "read_at": read_at,
        })

        # Notify the original sender if they are connected.
        if sender_id is not None and manager.is_connected(sender_id):
            try:
                await manager.send_personal_message(
                    user_id=sender_id,
                    message={
                        "event": "message.read",
                        "message_id": str(message_id),
                        "user_id": str(user_id),
                        "read_at": read_at,
                    },
                )
            except (WebSocketDisconnect, RuntimeError, OSError):
                logger.warning(
                    "Could not notify sender %s about read "
                    "of message %s",
                    sender_id,
                    message_id,
                )

        return

    # Existing conversation events require a conversation_id.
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

        if user_id not in manager.active_rooms.get(
            conversation_id,
            set(),
        ):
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
            websocket=websocket,
        )
    except Exception:
        logger.exception(
            "Failed to send presence snapshot for user %s",
            user.id,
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
