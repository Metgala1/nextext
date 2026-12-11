
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.conversation_member import ConversationMember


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
    async def get_user_conversations(
        db: AsyncSession,
        user_id: uuid.UUID,
    ) -> list[Conversation]:
        result = await db.execute(
            select(Conversation)
            .join(
                ConversationMember,
                ConversationMember.conversation_id == Conversation.id,
            )
            .where(
                ConversationMember.user_id == user_id,
                ConversationMember.left_at.is_(None),
            )
            .order_by(Conversation.updated_at.desc())
        )

        return list(result.scalars().all())
    
    @staticmethod
    async def get_user_conversation(
        db: AsyncSession,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> Conversation | None:
        result = await db.execute(
            select(Conversation)
            .join(
                ConversationMember,
                ConversationMember.conversation_id == Conversation.id,
            )
            .where(
                Conversation.id == conversation_id,
                ConversationMember.user_id == user_id,
                ConversationMember.left_at.is_(None),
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
    
    @staticmethod
    async def create_group(
        db: AsyncSession,
        *,
        created_by_id: uuid.UUID,
        title: str,
        description: str | None,
    ) -> Conversation:
        conversation = Conversation(
            type="group",
            created_by_id=created_by_id,
            title=title,
            description=description,
        )

        db.add(conversation)
        await db.flush()

        return conversation
    
    @staticmethod
    async def update_group(
        db: AsyncSession,
        conversation_id: uuid.UUID,
        updates: dict,
    ) -> Conversation | None:
        conversation = await db.get(Conversation, conversation_id)

        if conversation is None or conversation.type != "group":
            return None

        for field, value in updates.items():
            setattr(conversation, field, value)

        await db.flush()

        return conversation

    @staticmethod
    async def get_by_id(
        db: AsyncSession,
        conversation_id: uuid.UUID
    ) -> Conversation | None:
        return await db.get(Conversation, conversation_id)
    
    @staticmethod
    async def get_by_id_for_update(
        db: AsyncSession,
        conversation_id: uuid.UUID,
    ) -> Conversation | None:
        result = await db.execute(
            select(Conversation)
            .where(Conversation.id == conversation_id)
            .with_for_update()
        )

        return result.scalar_one_or_none()
    
    @staticmethod
    async def delete_group(
        db: AsyncSession,
        conversation_id: uuid.UUID
    ) -> bool:
        conversation = await db.get(Conversation, conversation_id)
        
        if conversation is None or conversation.type != "group":
            return False
        
        await db.delete(conversation)
        await db.flush()
        
        return True
        
    
    @staticmethod
    async def get_active_member_ids(
        db: AsyncSession,
        conversation_id: uuid.UUID,
    ) -> list[uuid.UUID]:
        result = await db.execute(
            select(ConversationMember.user_id).where(
                ConversationMember.conversation_id == conversation_id,
                ConversationMember.left_at.is_(None)
            )
        )
        
        return list(result.scalars().all())
