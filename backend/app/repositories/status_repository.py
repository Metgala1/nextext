
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.status_audience import StatusAudience
from app.models.status_update import StatusUpdate
from app.models.status_view import StatusView
from app.models.user import User


class StatusRepository:

    @staticmethod
    async def create(
        db: AsyncSession,
        *,
        user_id: uuid.UUID,
        content: str | None = None,
        media_type: str = "text",
        attachment_id: uuid.UUID | None = None,
        storage_key: str | None = None,
        mime_type: str | None = None,
        size_bytes: int | None = None,
        audience_mode: str,
        expires_at: datetime,
    ) -> StatusUpdate:
        status_update = StatusUpdate(
            user_id=user_id,
            content=content,
            media_type=media_type,
            attachment_id=attachment_id,
            storage_key=storage_key,
            mime_type=mime_type,
            size_bytes=size_bytes,
            audience_mode=audience_mode,
            expires_at=expires_at,
        )

        db.add(status_update)
        await db.flush()

        return status_update

    @staticmethod
    async def create_audience(
        db: AsyncSession,
        *,
        status_id: uuid.UUID,
        user_ids: list[uuid.UUID],
    ) -> None:
        audience_entries = [
            StatusAudience(
                status_id=status_id,
                user_id=user_id,
            )
            for user_id in user_ids
        ]

        if audience_entries:
            db.add_all(audience_entries)
            await db.flush()

    @staticmethod
    async def get_own_active(
        db: AsyncSession,
        *,
        user_id: uuid.UUID,
        now: datetime,
    ) -> list[StatusUpdate]:
        result = await db.execute(
            select(StatusUpdate)
            .where(
                StatusUpdate.user_id == user_id,
                StatusUpdate.deleted_at.is_(None),
                StatusUpdate.expires_at > now,
            )
            .order_by(StatusUpdate.created_at.desc())
        )

        return list(result.scalars().all())

    @staticmethod
    async def get_visible_to_user(
        db: AsyncSession,
        *,
        viewer_id: uuid.UUID,
        now: datetime,
    ) -> list[StatusUpdate]:
        result = await db.execute(
            select(StatusUpdate)
            .join(
                StatusAudience,
                StatusAudience.status_id == StatusUpdate.id,
            )
            .where(
                StatusAudience.user_id == viewer_id,
                StatusUpdate.user_id != viewer_id,
                StatusUpdate.deleted_at.is_(None),
                StatusUpdate.expires_at > now,
            )
            .order_by(StatusUpdate.created_at.desc())
        )

        return list(result.scalars().all())
    
    
    @staticmethod
    async def create_view(
        db: AsyncSession,
        *,
        status_id: uuid.UUID,
        viewer_id: uuid.UUID,
    ) -> StatusView | None:
        statement = (
            insert(StatusView)
            .values(
                status_id=status_id,
                viewer_id=viewer_id,
            )
            .on_conflict_do_nothing(
                constraint="uq_status_views_status_viewer",
            )
            .returning(StatusView)
        )

        result = await db.execute(statement)

        return result.scalar_one_or_none()

    @staticmethod
    async def get_status_views(
        db: AsyncSession,
        *,
        status_id: uuid.UUID,
    ):
        result = await db.execute(
            select(StatusView, User)
            .join(
                User,
                User.id == StatusView.viewer_id,
            )
            .where(
                StatusView.status_id == status_id,
                User.is_active.is_(True),
            )
            .order_by(StatusView.viewed_at.desc())
        )

        return result.all()
    
    
    @staticmethod
    async def get_visible_status_by_id(
        db: AsyncSession,
        *,
        status_id: uuid.UUID,
        viewer_id: uuid.UUID,
        now: datetime,
    ) -> StatusUpdate | None:
        result = await db.execute(
            select(StatusUpdate)
            .join(
                StatusAudience,
                StatusAudience.status_id == StatusUpdate.id,
            )
            .where(
                StatusUpdate.id == status_id,
                StatusAudience.user_id == viewer_id,
                StatusUpdate.user_id != viewer_id,
                StatusUpdate.deleted_at.is_(None),
                StatusUpdate.expires_at > now,
            )
        )

        return result.scalar_one_or_none()

    @staticmethod
    async def get_own_active_by_id(
        db: AsyncSession,
        *,
        status_id: uuid.UUID,
        user_id: uuid.UUID,
        now: datetime,
    ) -> StatusUpdate | None:
        result = await db.execute(
            select(StatusUpdate).where(
                StatusUpdate.id == status_id,
                StatusUpdate.user_id == user_id,
                StatusUpdate.deleted_at.is_(None),
                StatusUpdate.expires_at > now,
            )
        )

        return result.scalar_one_or_none()
    
    @staticmethod
    async def soft_delete(
        db: AsyncSession,
        *,
        status_update: StatusUpdate,
    ) -> StatusUpdate:
        """Mark a status as deleted without deleting its media."""

        status_update.deleted_at = datetime.now(UTC)

        await db.flush()

        return status_update

