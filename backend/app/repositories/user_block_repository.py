
import uuid

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.user_block import UserBlock


class UserBlockRepository:

    @staticmethod
    async def create(
        db: AsyncSession,
        *,
        blocker_id: uuid.UUID,
        blocked_user_id: uuid.UUID,
    ) -> UserBlock:
        block = UserBlock(
            blocker_id=blocker_id,
            blocked_user_id=blocked_user_id,
        )

        db.add(block)
        await db.flush()

        return block

    @staticmethod
    async def get_by_blocker(
        db: AsyncSession,
        blocker_id: uuid.UUID,
    ) -> list[tuple[UserBlock, User]]:
        result = await db.execute(
            select(UserBlock, User)
            .join(
                User,
                UserBlock.blocked_user_id == User.id,
            )
            .where(
                UserBlock.blocker_id == blocker_id,
                User.is_active.is_(True),
            )
            .order_by(UserBlock.created_at.desc())
        )

        return list(result.all())

    @staticmethod
    async def get_by_blocker_and_blocked(
        db: AsyncSession,
        blocker_id: uuid.UUID,
        blocked_user_id: uuid.UUID,
    ) -> UserBlock | None:
        result = await db.execute(
            select(UserBlock).where(
                UserBlock.blocker_id == blocker_id,
                UserBlock.blocked_user_id == blocked_user_id,
            )
        )

        return result.scalar_one_or_none()

    @staticmethod
    async def exists_between_users(
        db: AsyncSession,
        user_one_id: uuid.UUID,
        user_two_id: uuid.UUID,
    ) -> bool:
        result = await db.execute(
            select(UserBlock.id)
            .where(
                or_(
                    and_(
                        UserBlock.blocker_id == user_one_id,
                        UserBlock.blocked_user_id == user_two_id,
                    ),
                    and_(
                        UserBlock.blocker_id == user_two_id,
                        UserBlock.blocked_user_id == user_one_id,
                    ),
                )
            )
            .limit(1)
        )

        return result.scalar_one_or_none() is not None

    @staticmethod
    async def delete(
        db: AsyncSession,
        block: UserBlock,
    ) -> None:
        await db.delete(block)
        await db.flush()
