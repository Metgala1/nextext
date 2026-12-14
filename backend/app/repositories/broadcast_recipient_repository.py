import uuid

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.broadcast_recipient import BroadcastRecipient


class BroadcastRecipientRepository:
    @staticmethod
    async def add_many(
        db: AsyncSession,
        *,
        broadcast_list_id: uuid.UUID,
        recipient_ids: list[uuid.UUID],
    ) -> list[uuid.UUID]:
        """Add recipients and return only the ids actually added."""
        if not recipient_ids:
            return []

        statement = (
            insert(BroadcastRecipient)
            .values(
                [
                    {
                        "broadcast_list_id": broadcast_list_id,
                        "recipient_id": recipient_id,
                    }
                    for recipient_id in recipient_ids
                ]
            )
            .on_conflict_do_nothing(
                constraint="uq_broadcast_recipients_list_user"
            )
            .returning(BroadcastRecipient.recipient_id)
        )

        result = await db.execute(statement)

        return list(result.scalars().all())

    @staticmethod
    async def remove_many(
        db: AsyncSession,
        *,
        broadcast_list_id: uuid.UUID,
        recipient_ids: list[uuid.UUID],
    ) -> list[uuid.UUID]:
        """Remove recipients and return the ids actually removed."""
        if not recipient_ids:
            return []

        statement = (
            delete(BroadcastRecipient)
            .where(
                BroadcastRecipient.broadcast_list_id == broadcast_list_id,
                BroadcastRecipient.recipient_id.in_(recipient_ids),
            )
            .returning(BroadcastRecipient.recipient_id)
        )

        result = await db.execute(statement)

        return list(result.scalars().all())

    @staticmethod
    async def get_recipient_ids(
        db: AsyncSession,
        *,
        broadcast_list_id: uuid.UUID,
    ) -> list[uuid.UUID]:
        result = await db.execute(
            select(BroadcastRecipient.recipient_id)
            .where(
                BroadcastRecipient.broadcast_list_id == broadcast_list_id
            )
            .order_by(
                BroadcastRecipient.created_at.asc(),
                BroadcastRecipient.id.asc(),
            )
        )

        return list(result.scalars().all())