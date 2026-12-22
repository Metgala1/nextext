import asyncio
import logging

from app.db.database import AsyncSessionLocal, engine
from app.services.attachment_cleanup_service import AttachmentCleanupService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

logger = logging.getLogger(__name__)

async def main() -> None:
    try:
        async with AsyncSessionLocal() as db:
            try:
                delete_count = (
                    await AttachmentCleanupService.cleanup_abandoned_attachments(
                        db=db
                    )
                )
                
                await db.commit()
                
                logger.info(
                    "Attachment cleanup completed. Delete %s abandoned "
                    "attachment(s).",
                    delete_count
                )
            
            except Exception:
                await db.rollback()
                logger.exception("Attachment cleanup failed.")
                raise
    finally:
        await engine.dispose()
    
if __name__ == "__main__":
    asyncio.run(main())