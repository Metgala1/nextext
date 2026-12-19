import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attachment import Attachment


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
