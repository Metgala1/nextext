
import uuid
from datetime import datetime
from typing import Literal

from sqlalchemy import and_, delete, func, or_, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.message import Message
from app.models.message_attachment import MessageAttachment
from app.models.pinned_message import PinnedMessage

PinScope = Literal["personal", "group"]


class PinnedMessageRepository:

    @staticmethod
    async def pin_message(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        message_id: uuid.UUID,
        scope: PinScope,
        user_id: uuid.UUID | None,
        pinned_by_user_id: uuid.UUID | None,
    ) -> PinnedMessage:

        statement = insert(PinnedMessage).values(
            conversation_id=conversation_id,
            message_id=message_id,
            scope=scope,
            user_id=user_id,
            pinned_by_user_id=pinned_by_user_id,
        )

        if scope == "personal":
            statement = statement.on_conflict_do_update(
                index_elements=[
                    PinnedMessage.conversation_id,
                    PinnedMessage.user_id,
                ],
                index_where=text("scope = 'personal'"),
                set_={
                    "message_id": statement.excluded.message_id,
                    "pinned_by_user_id": statement.excluded.pinned_by_user_id,
                    "created_at": func.now(),
                },
            )

        elif scope == "group":
            statement = statement.on_conflict_do_update(
                index_elements=[
                    PinnedMessage.conversation_id,
                ],
                index_where=text("scope = 'group'"),
                set_={
                    "message_id": statement.excluded.message_id,
                    "pinned_by_user_id": statement.excluded.pinned_by_user_id,
                    "created_at": func.now(),
                },
            )

        else:
            raise ValueError("Invalid pin scope.")

        result = await db.execute(
            statement.returning(PinnedMessage)
        )

        return result.scalar_one()

    
    @staticmethod
    async def get_visible_pins(
    db: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
    cleared_at: datetime | None = None,
    ) -> list[tuple[PinnedMessage, Message]]:

        statement = (
            select(PinnedMessage, Message)
            .join(
                Message,
                Message.id == PinnedMessage.message_id,
            )
            .where(
                PinnedMessage.conversation_id == conversation_id,
                Message.deleted_at.is_(None),
                or_(
                    PinnedMessage.scope == "group",
                    and_(
                        PinnedMessage.scope == "personal",
                        PinnedMessage.user_id == user_id,
                    ),
                ),
            )
        )

        # Hide pinned messages sent before or when this user
        # cleared the conversation.
        if cleared_at is not None:
            statement = statement.where(
                Message.created_at > cleared_at
            )

        statement = (
            statement
            .options(
                selectinload(Message.reply_to_message),
                selectinload(Message.attachments).selectinload(
                    MessageAttachment.attachment
                ),
            )
            .order_by(PinnedMessage.created_at.desc())
        )

        result = await db.execute(statement)

        return list(result.all())
    
    @staticmethod
    async def unpin_message(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        scope: PinScope,
        user_id: uuid.UUID | None,
    ) -> bool:

        statement = delete(PinnedMessage).where(
            PinnedMessage.conversation_id == conversation_id,
            PinnedMessage.scope == scope,
        )

        if scope == "personal":
            statement = statement.where(
                PinnedMessage.user_id == user_id,
            )

        elif scope == "group":
            statement = statement.where(
                PinnedMessage.user_id.is_(None),
            )

        else:
            raise ValueError("Invalid pin scope.")

        result = await db.execute(
            statement.returning(PinnedMessage.id)
        )

        return result.scalar_one_or_none() is not None