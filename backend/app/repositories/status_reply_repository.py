
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.status_reply import StatusReply
from app.models.status_update import StatusUpdate
from app.models.user import User


class StatusReplyRepository:

    @staticmethod
    async def create(
        db: AsyncSession,
        *,
        status_id: uuid.UUID,
        sender_id: uuid.UUID,
        message_id: uuid.UUID,
    ) -> StatusReply:
        status_reply = StatusReply(
            status_id=status_id,
            sender_id=sender_id,
            message_id=message_id,
        )

        db.add(status_reply)
        await db.flush()
        await db.refresh(status_reply)

        return status_reply
    
    @staticmethod
    async def get_for_messages(
        db: AsyncSession,
        *,
        message_ids: list[uuid.UUID],
    ) -> dict[uuid.UUID, tuple[StatusReply, StatusUpdate, User]]:
        if not message_ids:
            return {}

        result = await db.execute(
            select(StatusReply, StatusUpdate, User)
            .join(
                StatusUpdate,
                StatusUpdate.id == StatusReply.status_id,
            )
            .join(
                User,
                User.id == StatusUpdate.user_id,
            )
            .where(StatusReply.message_id.in_(message_ids))
        )

        return {
            status_reply.message_id: (
                status_reply,
                status_update,
                author,
            )
            for status_reply, status_update, author in result.all()
        }
