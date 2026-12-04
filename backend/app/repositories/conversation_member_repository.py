
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation_member import ConversationMember


class ConversationMemberRepository:

    @staticmethod
    async def create(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        role: str = "member",
    ) -> ConversationMember:
        member = ConversationMember(
            conversation_id=conversation_id,
            user_id=user_id,
            role=role,
        )

        db.add(member)
        await db.flush()

        return member
