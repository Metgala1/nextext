
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user_block import UserBlock
from app.repositories.user_block_repository import UserBlockRepository
from app.repositories.user_repository import UserRepository


class BlockUserNotFoundError(Exception):
    pass


class CannotBlockSelfError(Exception):
    pass


class UserAlreadyBlockedError(Exception):
    pass


class BlockNotFoundError(Exception):
    pass


class UserBlockService:

    @staticmethod
    async def block_user(
        db: AsyncSession,
        *,
        blocker_id: uuid.UUID,
        blocked_user_id: uuid.UUID,
    ) -> UserBlock:

        if blocker_id == blocked_user_id:
            raise CannotBlockSelfError

        user = await UserRepository.get_by_id(db, blocked_user_id)

        if user is None or not user.is_active:
            raise BlockUserNotFoundError

        existing_block = await UserBlockRepository.get_by_blocker_and_blocked(
            db,
            blocker_id,
            blocked_user_id,
        )

        if existing_block is not None:
            raise UserAlreadyBlockedError

        try:
            async with db.begin_nested():
                block = await UserBlockRepository.create(
                    db,
                    blocker_id=blocker_id,
                    blocked_user_id=blocked_user_id,
                )

            return block

        except IntegrityError as error:
            constraint_name = getattr(
                getattr(error.orig, "diag", None),
                "constraint_name",
                None,
            )

            if constraint_name == "uq_user_blocks_blocker_blocked":
                raise UserAlreadyBlockedError from error

            raise

    @staticmethod
    async def get_blocked_users(
        db: AsyncSession,
        *,
        blocker_id: uuid.UUID,
    ) -> list[tuple[UserBlock, object]]:

        return await UserBlockRepository.get_by_blocker(
            db,
            blocker_id,
        )

    @staticmethod
    async def unblock_user(
        db: AsyncSession,
        *,
        blocker_id: uuid.UUID,
        blocked_user_id: uuid.UUID,
    ) -> None:

        block = await UserBlockRepository.get_by_blocker_and_blocked(
            db,
            blocker_id,
            blocked_user_id,
        )

        if block is None:
            raise BlockNotFoundError

        await UserBlockRepository.delete(db, block)
