
import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.message_reaction import MessageReaction


class MessageReactionRepository:

    @staticmethod
    async def get_user_reaction(
        db: AsyncSession,
        *,
        message_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> MessageReaction | None:
        statement = select(MessageReaction).where(
            MessageReaction.message_id == message_id,
            MessageReaction.user_id == user_id,
        )

        result = await db.execute(statement)

        return result.scalar_one_or_none()

    @staticmethod
    async def create_reaction(
        db: AsyncSession,
        *,
        user_id: uuid.UUID,
        message_id: uuid.UUID,
        emoji: str,
    ) -> MessageReaction:
        reaction = MessageReaction(
            message_id=message_id,
            user_id=user_id,
            emoji=emoji,
        )

        db.add(reaction)

        await db.flush()
        await db.refresh(reaction)

        return reaction

    @staticmethod
    async def update_reaction(
        db: AsyncSession,
        *,
        reaction: MessageReaction,
        emoji: str,
    ) -> MessageReaction:
        reaction.emoji = emoji

        await db.flush()
        await db.refresh(reaction)

        return reaction

    @staticmethod
    async def delete_reaction(
        db: AsyncSession,
        *,
        message_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> bool:
        statement = (
            delete(MessageReaction)
            .where(
                MessageReaction.message_id == message_id,
                MessageReaction.user_id == user_id,
            )
            .returning(MessageReaction.id)
        )

        result = await db.execute(statement)

        return result.scalar_one_or_none() is not None

    @staticmethod
    async def get_message_reactions(
        db: AsyncSession,
        *,
        message_id: uuid.UUID,
    ) -> list[MessageReaction]:
        statement = (
            select(MessageReaction)
            .where(MessageReaction.message_id == message_id)
            .order_by(MessageReaction.created_at.asc())
        )

        result = await db.execute(statement)

        return list(result.scalars().all())

    @staticmethod
    async def get_reactions_for_messages(
        db: AsyncSession,
        *,
        message_ids: list[uuid.UUID],
    ) -> list[MessageReaction]:
        if not message_ids:
            return []

        statement = (
            select(MessageReaction)
            .where(MessageReaction.message_id.in_(message_ids))
            .order_by(MessageReaction.created_at.asc())
        )

        result = await db.execute(statement)

        return list(result.scalars().all())
