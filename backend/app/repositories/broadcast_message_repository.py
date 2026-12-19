import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.broadcast_message import BroadcastMessage
from app.models.message import Message
from app.models.message_attachment import MessageAttachment


class BroadcastMessageRepository:
    @staticmethod
    async def record_deliveries(
        db: AsyncSession,
        *,
        broadcast_list_id: uuid.UUID,
        send_id: uuid.UUID,
        deliveries: list[tuple[uuid.UUID, uuid.UUID]],
    ) -> list[BroadcastMessage]:
        """Record one broadcast send.

        Each delivery is a (recipient_id, message_id) pair, where the
        message is the individual copy that recipient received.
        """
        rows = [
            BroadcastMessage(
                broadcast_list_id=broadcast_list_id,
                recipient_id=recipient_id,
                message_id=message_id,
                send_id=send_id,
            )
            for recipient_id, message_id in deliveries
        ]

        db.add_all(rows)
        await db.flush()

        return rows
    
    
    @staticmethod
    async def get_history(
        db: AsyncSession,
        *,
        broadcast_list_id: uuid.UUID,
    ) -> list[tuple[BroadcastMessage, Message]]:
        statement = (
            select(BroadcastMessage, Message)
            .join(
                Message,
                BroadcastMessage.message_id == Message.id,
            )
            .where(
                BroadcastMessage.broadcast_list_id == broadcast_list_id,
                Message.deleted_at.is_(None),
            )
            .options(
                selectinload(Message.attachments).selectinload(
                    MessageAttachment.attachment
                ),
            )
            .order_by(
                Message.created_at.desc(),
                Message.id.desc(),
            )
        )

        result = await db.execute(statement)

        return list(result.all())