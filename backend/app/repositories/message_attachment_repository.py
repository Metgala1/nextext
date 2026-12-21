
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attachment import Attachment
from app.models.message_attachment import MessageAttachment


class MessageAttachmentRepository:

    @staticmethod
    async def get_ready_owned_by_ids(
        db: AsyncSession,
        *,
        attachment_ids: list[uuid.UUID],
        uploaded_by_user_id: uuid.UUID,
    ) -> list[Attachment]:
        if not attachment_ids:
            return []

        statement = (
            select(Attachment)
            .where(
                Attachment.id.in_(attachment_ids),
                Attachment.uploaded_by_user_id == uploaded_by_user_id,
                Attachment.status == "ready",
            )
            .order_by(Attachment.id)
            .with_for_update()
        )

        result = await db.execute(statement)

        return list(result.scalars().all())
    
    @staticmethod
    async def get_ready_by_ids(
        db: AsyncSession,
        *,
        attachment_ids: list[uuid.UUID],
    ) -> list[Attachment]:
        if not attachment_ids:
            return []

        statement = (
            select(Attachment)
            .where(
                Attachment.id.in_(attachment_ids),
                Attachment.status == "ready",
            )
            .order_by(Attachment.id)
            .with_for_update()
        )

        result = await db.execute(statement)

        return list(result.scalars().all())

    @staticmethod
    async def create_for_message(
        db: AsyncSession,
        *,
        message_id: uuid.UUID,
        attachment_ids: list[uuid.UUID],
    ) -> list[MessageAttachment]:
        links = [
            MessageAttachment(
                message_id=message_id,
                attachment_id=attachment_id,
                position=position,
            )
            for position, attachment_id in enumerate(attachment_ids)
        ]

        if not links:
            return []

        db.add_all(links)
        await db.flush()

        return links
