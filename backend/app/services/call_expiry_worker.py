
import asyncio
import logging

from app.db.database import AsyncSessionLocal
from app.services.call_service import CallService
from app.websockets.connection_manager import manager

logger = logging.getLogger(__name__)


async def notify_missed_call(call, user_id):
    """Notify a connected participant that a call was missed."""

    if not manager.is_connected(user_id):
        return

    try:
        await manager.send_personal_message(
            message={
                "event": "call.missed",
                "call": {
                    "id": str(call.id),
                    "conversation_id": str(call.conversation_id),
                    "initiator_id": (
                        str(call.initiator_id)
                        if call.initiator_id
                        else None
                    ),
                    "call_type": call.call_type,
                    "status": call.status,
                    "started_at": (
                        call.started_at.isoformat()
                        if call.started_at
                        else None
                    ),
                    "ended_at": (
                        call.ended_at.isoformat()
                        if call.ended_at
                        else None
                    ),
                },
            },
            user_id=user_id,
        )

    except Exception:
        logger.exception(
            "Could not send missed-call notification for call %s.",
            call.id,
        )


async def expire_missed_calls_once():
    """Expire unanswered calls and notify participants after commit."""

    async with AsyncSessionLocal() as db:
        try:
            expired_calls = await CallService.expire_missed_calls(
                db,
                timeout_seconds=30,
                batch_size=50,
            )

            await db.commit()

        except Exception:
            await db.rollback()
            raise

    for call, recipient_ids in expired_calls:
        participant_ids = set(recipient_ids)

        if call.initiator_id is not None:
            participant_ids.add(call.initiator_id)

        for user_id in participant_ids:
            await notify_missed_call(call, user_id)


async def run_call_expiry_worker():
    """Periodically check for unanswered calls."""

    while True:
        try:
            await expire_missed_calls_once()

        except Exception:
            logger.exception("Missed-call expiry cycle failed.")

        await asyncio.sleep(5)
