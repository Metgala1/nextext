
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.user_block import UserBlockCreate, UserBlockResponse
from app.services.user_block_service import (
    BlockNotFoundError,
    BlockUserNotFoundError,
    CannotBlockSelfError,
    UserAlreadyBlockedError,
    UserBlockService,
)

router = APIRouter(
    prefix="/blocks",
    tags=["Blocks"],
)


@router.post(
    "",
    response_model=UserBlockResponse,
    status_code=status.HTTP_201_CREATED,
)
async def block_user(
    request: UserBlockCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        block = await UserBlockService.block_user(
            db,
            blocker_id=current_user.id,
            blocked_user_id=request.blocked_user_id,
        )

        await db.refresh(block)
        await db.commit()

        return block

    except BlockUserNotFoundError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active NexText account was found.",
        ) from error

    except CannotBlockSelfError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot block yourself.",
        ) from error

    except UserAlreadyBlockedError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already blocked this user.",
        ) from error

    except Exception:
        await db.rollback()
        raise


@router.get(
    "",
    response_model=list[UserBlockResponse],
)
async def get_my_blocked_users(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    blocks = await UserBlockService.get_blocked_users(
        db,
        blocker_id=current_user.id,
    )

    return [block for block, user in blocks]


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def unblock_user(
    user_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        await UserBlockService.unblock_user(
            db,
            blocker_id=current_user.id,
            blocked_user_id=user_id,
        )

        await db.commit()

        return Response(status_code=status.HTTP_204_NO_CONTENT)

    except BlockNotFoundError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Block not found.",
        ) from error

    except Exception:
        await db.rollback()
        raise
