
import asyncio
from contextlib import suppress

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.db.database import AsyncSessionLocal
from app.dependencies.auth import (
    get_current_websocket_auth,
    is_websocket_session_valid,
)
from app.websockets.connection_manager import manager
from app.websockets.security import is_allowed_websocket_origin

router = APIRouter()

SESSION_VALIDATION_INTERVAL = 30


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

    await manager.connect(
        user.id,
        websocket,
        session.id,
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
            await websocket.receive_text()

    except WebSocketDisconnect:
        pass

    finally:
        validation_task.cancel()

        with suppress(asyncio.CancelledError):
            await validation_task

        manager.disconnect(user.id, websocket)
