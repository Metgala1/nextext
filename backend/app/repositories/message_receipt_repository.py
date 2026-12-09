
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.message import Message
from app.models.message_receipt import MessageReceipt


class MessageReceiptRepository:

    @staticmethod
    async def create_for_recipients(
        db: AsyncSession,
        *,
        message_id: uuid.UUID,
        recipient_ids: list[uuid.UUID],
    ) -> list[MessageReceipt]:

        receipts = [
            MessageReceipt(
                message_id=message_id,
                user_id=recipient_id,
            )
            for recipient_id in recipient_ids
        ]

        db.add_all(receipts)

        await db.flush()

        return receipts

    @staticmethod
    async def mark_delivered(
        db: AsyncSession,
        *,
        message_id: uuid.UUID,
        user_id: uuid.UUID
    ) -> MessageReceipt | None:
        statement = select(MessageReceipt).where(
            MessageReceipt.message_id == message_id,
            MessageReceipt.user_id == user_id,
        )
        
        result = await db.execute(statement)
        receipt = result.scalar_one_or_none()
        
        if receipt is None:
            return None
        
        if receipt.delivered_at is None:
            receipt.delivered_at = datetime.now(UTC)
            
            await db.flush()
        
        return receipt
    
    
    @staticmethod
    async def mark_read(
        db: AsyncSession,
        *,
        message_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> MessageReceipt | None:
        statement = select(MessageReceipt).where(
            MessageReceipt.message_id == message_id,
            MessageReceipt.user_id == user_id,
        )

        result = await db.execute(statement)
        receipt = result.scalar_one_or_none()

        if receipt is None:
            return None

        # Reading a message also confirms that it was delivered.
        now = datetime.now(UTC)

        if receipt.delivered_at is None:
            receipt.delivered_at = now

        # Preserve the original read timestamp on retries.
        if receipt.read_at is None:
            receipt.read_at = now

        await db.flush()

        return receipt

    
    @staticmethod
    async def get_for_message(
        db: AsyncSession,
        *,
        message_id: uuid.UUID,
    ) -> list[MessageReceipt]:

        statement = (
            select(MessageReceipt)
            .where(MessageReceipt.message_id == message_id)
            .order_by(MessageReceipt.created_at.asc())
        )

        result = await db.execute(statement)

        return list(result.scalars().all())

    @staticmethod
    async def get_unread_counts_for_conversations(
        db: AsyncSession,
        *,
        user_id: uuid.UUID,
        conversation_ids: list[uuid.UUID],
    ) -> dict[uuid.UUID, int]:

        if not conversation_ids:
            return {}

        statement = (
            select(
                Message.conversation_id,
                func.count(MessageReceipt.id).label("unread_count"),
            )
            .join(
                Message,
                Message.id == MessageReceipt.message_id,
            )
            .where(
                MessageReceipt.user_id == user_id,
                MessageReceipt.read_at.is_(None),
                Message.deleted_at.is_(None),
                Message.conversation_id.in_(conversation_ids),
            )
            .group_by(Message.conversation_id)
        )

        result = await db.execute(statement)

        return {
            row.conversation_id: row.unread_count
            for row in result
        }