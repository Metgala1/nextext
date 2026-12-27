import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.status_reaction import StatusReaction
from app.models.user import User


class StatusReactionRepository:

    @staticmethod
    async def get_user_reaction(
        db: AsyncSession,
        *,
        status_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> StatusReaction | None:
        statement = select(StatusReaction).where(
            StatusReaction.status_id == status_id,
            StatusReaction.user_id == user_id,
        )

        result = await db.execute(statement)

        return result.scalar_one_or_none()

    @staticmethod
    async def create_reaction(
        db: AsyncSession,
        *,
        status_id: uuid.UUID,
        user_id: uuid.UUID,
        emoji: str,
    ) -> StatusReaction:
        reaction = StatusReaction(
            status_id=status_id,
            user_id=user_id,
            emoji=emoji,
        )

        db.add(reaction)

        await db.flush()
        await db.refresh(reaction)

        return reaction

    @staticmethod
    async def update_reaction(
        db: AsyncSession,
        *,
        reaction: StatusReaction,
        emoji: str,
    ) -> StatusReaction:
        reaction.emoji = emoji

        await db.flush()
        await db.refresh(reaction)

        return reaction

    @staticmethod
    async def delete_reaction(
        db: AsyncSession,
        *,
        status_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> bool:
        statement = (
            delete(StatusReaction)
            .where(
                StatusReaction.status_id == status_id,
                StatusReaction.user_id == user_id,
            )
            .returning(StatusReaction.id)
        )

        result = await db.execute(statement)

        return result.scalar_one_or_none() is not None

    @staticmethod
    async def get_status_reactions(
        db: AsyncSession,
        *,
        status_id: uuid.UUID,
    ) -> list[tuple[StatusReaction, User]]:
        statement = (
            select(StatusReaction, User)
            .join(
                User,
                User.id == StatusReaction.user_id,
            )
            .where(
                StatusReaction.status_id == status_id,
                User.is_active.is_(True),
            )
            .order_by(StatusReaction.created_at.asc())
        )

        result = await db.execute(statement)

        return list(result.all())

    @staticmethod
    async def get_reactions_for_statuses(
        db: AsyncSession,
        *,
        status_ids: list[uuid.UUID],
    ) -> list[tuple[StatusReaction, User]]:
        if not status_ids:
            return []

        statement = (
            select(StatusReaction, User)
            .join(
                User,
                User.id == StatusReaction.user_id,
            )
            .where(
                StatusReaction.status_id.in_(status_ids),
                User.is_active.is_(True),
            )
            .order_by(StatusReaction.created_at.asc())
        )

        result = await db.execute(statement)

        return list(result.all())
    
    @staticmethod
    async def upsert_reaction(
        db: AsyncSession,
        *,
        status_id: uuid.UUID,
        user_id: uuid.UUID,
        emoji: str,
    ) -> StatusReaction:
        from sqlalchemy import func
        from sqlalchemy.dialects.postgresql import insert

        statement = insert(StatusReaction).values(
            status_id=status_id,
            user_id=user_id,
            emoji=emoji,
        )

        statement = statement.on_conflict_do_update(
            constraint="uq_status_reactions_status_user",
            set_={
                "emoji": emoji,
                "updated_at": func.now(),
            },
        ).returning(StatusReaction)

        result = await db.execute(statement)

        return result.scalar_one()
