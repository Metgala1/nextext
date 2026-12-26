import uuid
from datetime import UTC, datetime

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attachment import Attachment
from app.models.status_update import StatusUpdate


class AttachmentRepository:

    @staticmethod
    async def create(
        db: AsyncSession,
        *,
        uploaded_by_user_id: uuid.UUID,
        bucket: str,
        storage_key: str,
        file_name: str,
        mime_type: str,
        media_type: str,
        size_bytes: int,
    ) -> Attachment:

        attachment = Attachment(
            uploaded_by_user_id=uploaded_by_user_id,
            storage_provider="supabase",
            bucket=bucket,
            storage_key=storage_key,
            file_name=file_name,
            mime_type=mime_type,
            media_type=media_type,
            size_bytes=size_bytes,
            status="pending",
        )

        db.add(attachment)
        await db.flush()
        await db.refresh(attachment)

        return attachment

    @staticmethod
    async def get_owned_by_id(
        db: AsyncSession,
        *,
        attachment_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> Attachment | None:

        statement = select(Attachment).where(
            Attachment.id == attachment_id,
            Attachment.uploaded_by_user_id == user_id,
        )

        result = await db.execute(statement)

        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_owned_by_id_for_update(
        db: AsyncSession,
        *,
        attachment_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> Attachment | None:

        statement = (
            select(Attachment)
            .where(
                Attachment.id == attachment_id,
                Attachment.uploaded_by_user_id == user_id,
            )
            .with_for_update()
        )

        result = await db.execute(statement)

        return result.scalar_one_or_none()
    
    @staticmethod
    async def mark_failed(
        db: AsyncSession,
        *,
        attachment: Attachment,
    ) -> Attachment:

        attachment.status = "failed"

        await db.flush()

        return attachment

    @staticmethod
    async def mark_ready(
        db: AsyncSession,
        *,
        attachment: Attachment,
    ) -> Attachment:

        attachment.status = "ready"
        attachment.uploaded_at = datetime.now(UTC)

        await db.flush()

        return attachment

    @staticmethod
    async def get_cleanup_candidates(
        db: AsyncSession,
        *,
        older_than: datetime,
        batch_size: int = 50,
    ) -> list[Attachment]:
        """Lock and return stale, unlinked attachments for cleanup."""

        statement = (
            select(Attachment)
            .where(
                Attachment.storage_provider == "supabase",
                Attachment.status.in_(["pending", "failed"]),
                Attachment.created_at <= older_than,
                ~Attachment.message_links.any(),
                ~exists(
                select(StatusUpdate.id).where(
                    StatusUpdate.attachment_id == Attachment.id,
                )
            ),
            )
            .order_by(
                Attachment.created_at,
                Attachment.id,
            )
            .limit(batch_size)
            .with_for_update(skip_locked=True)
        )

        result = await db.execute(statement)

        return list(result.scalars().all())
    
    @staticmethod
    async def delete(
        db: AsyncSession,
        attachment: Attachment,
    ) -> None:
        """Delete an attachment database record."""

        await db.delete(attachment)
        await db.flush()