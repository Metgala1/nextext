
import uuid

from sqlalchemy import and_, delete, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.conversation_member import ConversationMember
from app.models.message import Message
from app.models.message_attachment import MessageAttachment
from app.models.starred_message import StarredMessage


class StarredMessageRepository:

    @staticmethod
    async def star_message(
        db: AsyncSession,
        *,
        user_id: uuid.UUID,
        message_id: uuid.UUID,
    ) -> StarredMessage:
        statement = (
            insert(StarredMessage)
            .values(
                user_id=user_id,
                message_id=message_id,
            )
            .on_conflict_do_nothing(
                constraint="uq_starred_messages_user_message"
            )
            .returning(StarredMessage.id)
        )

        result = await db.execute(statement)
        starred_message_id = result.scalar_one_or_none()

        if starred_message_id is None:
            existing_statement = select(StarredMessage).where(
                StarredMessage.user_id == user_id,
                StarredMessage.message_id == message_id,
            )

            existing_result = await db.execute(existing_statement)
            return existing_result.scalar_one()

        starred_message = await db.get(
            StarredMessage,
            starred_message_id,
        )

        if starred_message is None:
            raise RuntimeError("Starred message could not be retrieved.")

        return starred_message

    @staticmethod
    async def unstar_message(
        db: AsyncSession,
        *,
        user_id: uuid.UUID,
        message_id: uuid.UUID,
    ) -> bool:
        statement = (
            delete(StarredMessage)
            .where(
                StarredMessage.user_id == user_id,
                StarredMessage.message_id == message_id,
            )
            .returning(StarredMessage.id)
        )

        result = await db.execute(statement)

        return result.scalar_one_or_none() is not None

    
    @staticmethod
    async def get_starred_messages(
        db: AsyncSession,
        *,
        user_id: uuid.UUID,
    ) -> list[tuple[StarredMessage, Message]]:
        statement = (
            select(StarredMessage, Message)
            .join(
                Message,
                Message.id == StarredMessage.message_id,
            )
            .join(
                ConversationMember,
                and_(
                    ConversationMember.conversation_id
                    == Message.conversation_id,
                    ConversationMember.user_id
                    == StarredMessage.user_id,
                    ConversationMember.left_at.is_(None),
                ),
            )
            .where(
                StarredMessage.user_id == user_id,
                Message.deleted_at.is_(None),
                # Hide messages sent before or when this user cleared
                # the conversation. No clear point means show everything.
                or_(
                    ConversationMember.cleared_at.is_(None),
                    Message.created_at > ConversationMember.cleared_at,
                ),
            )
            .options(
                selectinload(Message.reply_to_message),
                selectinload(Message.attachments).selectinload(
                    MessageAttachment.attachment
                ),
            )
            .order_by(
                StarredMessage.created_at.desc(),
                StarredMessage.id.desc(),
            )
        )

        result = await db.execute(statement)

        return list(result.all())