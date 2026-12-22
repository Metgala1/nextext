
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.attachment_repository import AttachmentRepository
from app.services.storage_service import StorageService, StorageServiceError

logger = logging.getLogger(__name__)


class AttachmentCleanupService:

    RETENTION_PERIOD = timedelta(hours=24)
    DEFAULT_BATCH_SIZE = 50

    @staticmethod
    async def cleanup_abandoned_attachments(
        db: AsyncSession,
        *,
        batch_size: int = DEFAULT_BATCH_SIZE,
    ) -> int:
        """Delete stale, unlinked pending and failed attachments."""

        cutoff = datetime.now(UTC) - AttachmentCleanupService.RETENTION_PERIOD

        candidates = await AttachmentRepository.get_cleanup_candidates(
            db,
            older_than=cutoff,
            batch_size=batch_size,
        )

        deleted_count = 0

        for attachment in candidates:
            try:
                await StorageService.delete_object(
                    bucket=attachment.bucket,
                    storage_key=attachment.storage_key,
                )

            except StorageServiceError:
                logger.exception(
                    "Could not delete abandoned attachment %s from storage.",
                    attachment.id,
                )
                continue

            # Database errors deliberately propagate.
            # The caller must roll back the transaction.
            await AttachmentRepository.delete(db, attachment)
            deleted_count += 1

        return deleted_count
