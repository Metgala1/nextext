
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation


class ConversationRepository:

    @staticmethod
    async def get_direct_by_pair(
        db: AsyncSession,
        user_low_id: uuid.UUID,
        user_high_id: uuid.UUID,
    ) -> Conversation | None:
        result = await db.execute(
            select(Conversation).where(
                Conversation.type == "direct",
                Conversation.user_low_id == user_low_id,
                Conversation.user_high_id == user_high_id,
            )
        )

        return result.scalar_one_or_none()
    
    
    @staticmethod
    async def create_direct(
        db: AsyncSession,
        *,
        created_by_id: uuid.UUID,
        user_low_id: uuid.UUID,
        user_high_id: uuid.UUID,
    ) -> Conversation:
        conversation = Conversation(
            type="direct",
            created_by_id=created_by_id,
            user_low_id=user_low_id,
            user_high_id=user_high_id,
        )

        db.add(conversation)
        await db.flush()

        return conversation

