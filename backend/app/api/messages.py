
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.message import (
    MessageHistoryResponse,
    MessageResponse,
    MessageSendRequest,
    MessageUpdate,
)
from app.services.message_service import (
    ConversationAccessError,
    InvalidMessageError,
    MessageNotFoundError,
    MessageOwnershipError,
    MessageService,
)

router = APIRouter(
    prefix="/conversations",
    tags=["Messages"],
)


@router.post(
    "/{conversation_id}/messages",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def send_message(
    conversation_id: uuid.UUID,
    request: MessageSendRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        message = await MessageService.send_message(
            db,
            conversation_id=conversation_id,
            sender=current_user,
            content=request.content,
            reply_to_message_id=request.reply_to_message_id,
        )

        await db.commit()

        return message

    except ConversationAccessError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except MessageNotFoundError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        raise


@router.get(
    "/{conversation_id}/messages",
    response_model=MessageHistoryResponse,
    status_code=status.HTTP_200_OK,
)
async def get_message_history(
    conversation_id: uuid.UUID,
    limit: int = Query(default=50, ge=1, le=100),
    cursor: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await MessageService.get_message_history(
            db,
            conversation_id=conversation_id,
            sender=current_user,
            limit=limit,
            cursor=cursor,
        )

    except ConversationAccessError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except InvalidMessageError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error


@router.patch(
    "/{conversation_id}/messages/{message_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
)
async def update_message(
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
    request: MessageUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        message = await MessageService.update_message(
            db,
            conversation_id=conversation_id,
            message_id=message_id,
            sender=current_user,
            content=request.content,
        )

        await db.commit()

        return message

    except ConversationAccessError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except MessageNotFoundError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except MessageOwnershipError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error

    except InvalidMessageError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        raise


@router.delete(
    "/{conversation_id}/messages/{message_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_message(
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        await MessageService.delete_message(
            db,
            conversation_id=conversation_id,
            message_id=message_id,
            sender=current_user,
        )

        await db.commit()

        return None

    except ConversationAccessError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except MessageNotFoundError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except MessageOwnershipError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        raise
