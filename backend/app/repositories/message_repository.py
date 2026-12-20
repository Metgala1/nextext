
import uuid
from datetime import UTC, datetime

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.message import Message
from app.models.message_attachment import MessageAttachment
from app.models.message_receipt import MessageReceipt
from app.utils.message_cursor import MessageCursor


class MessageRepository:

    @staticmethod
    async def create(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        sender_id: uuid.UUID,
        content: str | None,
        reply_to_message_id: uuid.UUID | None = None,
        is_forwarded: bool = False,
    ) -> Message:
        message = Message(
            conversation_id=conversation_id,
            sender_id=sender_id,
            content=content,
            reply_to_message_id=reply_to_message_id,
            is_forwarded=is_forwarded,
            created_at=func.statement_timestamp(),
        )

        db.add(message)
        await db.flush()
        await db.refresh(message)

        return message

    @staticmethod
    async def get_by_id(
        db: AsyncSession,
        message_id: uuid.UUID,
    ) -> Message | None:
        return await db.get(Message, message_id)

    @staticmethod
    async def get_by_id_for_update(
        db: AsyncSession,
        message_id: uuid.UUID,
    ) -> Message | None:
        statement = (
            select(Message)
            .where(Message.id == message_id)
            .with_for_update()
        )
        result = await db.execute(statement)

        return result.scalar_one_or_none()


    @staticmethod
    async def get_with_reply(
        db: AsyncSession,
        message_id: uuid.UUID,
    ) -> Message | None:
        statement = (
            select(Message)
            .options(
                selectinload(Message.reply_to_message),
                selectinload(Message.attachments).selectinload(
                    MessageAttachment.attachment
                ),
            )
            .where(Message.id == message_id)
        )

        result = await db.execute(statement)

        return result.scalar_one_or_none()


    @staticmethod
    async def update_content(
        db: AsyncSession,
        *,
        message: Message,
        content: str,
    ) -> Message:
        message.content = content
        message.edited_at = func.statement_timestamp()

        await db.flush()
        await db.refresh(message)

        return message

    @staticmethod
    async def soft_delete(
        db: AsyncSession,
        *,
        message: Message,
    ) -> Message:
        message.deleted_at = datetime.now(UTC)

        await db.flush()
        await db.refresh(message)

        return message

    @staticmethod
    async def get_history(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        recipient_user_id: uuid.UUID | None,
        limit: int,
        cleared_at: datetime | None = None,
        cursor: MessageCursor | None = None,
    ) -> list[tuple[Message, datetime | None, datetime | None]]:

        statement = (
            select(
                Message,
                MessageReceipt.delivered_at,
                MessageReceipt.read_at,
            )
            .outerjoin(
                MessageReceipt,
                and_(
                    MessageReceipt.message_id == Message.id,
                    MessageReceipt.user_id == recipient_user_id,
                ),
            )
            .options(
                selectinload(Message.reply_to_message),
                selectinload(Message.attachments).selectinload(
                    MessageAttachment.attachment
                ),
            )
        )

        # Only retrieve messages belonging to the requested conversation.
        statement = statement.where(
            Message.conversation_id == conversation_id
        )

        # Exclude messages that have been soft-deleted.
        statement = statement.where(
            Message.deleted_at.is_(None)
        )

        # Hide messages sent before or when this user cleared the conversation.
        if cleared_at is not None:
            statement = statement.where(
                Message.created_at > cleared_at
            )

        # Apply cursor pagination.
        if cursor is not None:
            statement = statement.where(
                or_(
                    Message.created_at < cursor.created_at,
                    and_(
                        Message.created_at == cursor.created_at,
                        Message.id < cursor.id,
                    ),
                )
            )

        # Retrieve newest messages first.
        statement = (
            statement
            .order_by(
                Message.created_at.desc(),
                Message.id.desc(),
            )
            .limit(limit + 1)
        )

        result = await db.execute(statement)

        return list(result.all())

    @staticmethod
    async def get_latest_for_conversations(
        db: AsyncSession,
        conversation_clear_timestamps: dict[
            uuid.UUID,
            datetime | None,
        ],
    ) -> list[dict]:

        if not conversation_clear_timestamps:
            return []

        visibility_conditions = []

        for conversation_id, cleared_at in (
            conversation_clear_timestamps.items()
        ):
            condition = Message.conversation_id == conversation_id

            if cleared_at is not None:
                condition = and_(
                    condition,
                    Message.created_at > cleared_at,
                )

            visibility_conditions.append(condition)

        ranked_messages = (
            select(
                Message.id.label("id"),
                Message.conversation_id.label("conversation_id"),
                Message.sender_id.label("sender_id"),
                Message.content.label("content"),
                Message.created_at.label("created_at"),
                func.row_number()
                .over(
                    partition_by=Message.conversation_id,
                    order_by=(
                        Message.created_at.desc(),
                        Message.id.desc(),
                    ),
                )
                .label("message_rank"),
            )
            .where(
                Message.deleted_at.is_(None),
                or_(*visibility_conditions),
            )
            .subquery()
        )

        statement = select(ranked_messages).where(
            ranked_messages.c.message_rank == 1,
        )

        result = await db.execute(statement)

        return [
            dict(row)
            for row in result.mappings().all()
        ]
