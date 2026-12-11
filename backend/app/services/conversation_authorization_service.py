import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation_member import ConversationMember
from app.repositories.conversation_member_repository import (
    ConversationMemberRepository,
)


class ConversationAccessError(Exception):
    pass


class ConversationAuthorizationService:

    @staticmethod
    async def require_active_membership(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ConversationMember:

        membership = await ConversationMemberRepository.get_membership(
            db,
            conversation_id,
            user_id,
        )

        if membership is None or membership.left_at is not None:
            raise ConversationAccessError(
                "Conversation not found."
            )

        return membership