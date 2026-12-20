
import logging
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.message import (
    MessageForwardRequest,
    MessageHistoryResponse,
    MessageResponse,
    MessageSendRequest,
    MessageUpdate,
    PinMessageRequest,
    PinnedMessageResponse,
    StarredMessageResponse,
)
from app.schemas.message_reaction import (
    MessageReactionCreate,
    MessageReactionResponse,
)
from app.services.conversation_authorization_service import (
    ConversationAccessError,
)
from app.services.conversation_service import (
    BlockedUserError,
    ContactRequiredError,
)
from app.services.message_response_service import MessageResponseService
from app.services.message_service import (
    InvalidMessageError,
    MessageNotFoundError,
    MessageOwnershipError,
    MessageService,
    PinPermissionError,
)
from app.websockets.router import (
    broadcast_conversation_event,
    broadcast_inbox_event,
)

router = APIRouter(
    prefix="/conversations",
    tags=["Messages"],
)

logger = logging.getLogger(__name__)

starred_router = APIRouter(prefix="/messages", tags=["Messages"])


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
            attachment_ids=request.attachment_ids,
        )

        await db.commit()

        response = MessageResponse.model_validate(message)

        response = await MessageResponseService.add_download_urls(
            response,
            message,
        )

        try:
            await broadcast_conversation_event(
                conversation_id=conversation_id,
                payload={
                    "event": "message.created",
                    "conversation_id": str(conversation_id),
                    "message": response.model_dump(mode="json"),
                },
                exclude_user_id=current_user.id,
            )
        except Exception:
            logger.exception(
                "Failed to broadcast message %s",
                message.id,
            )
        
        try:
            await broadcast_inbox_event(
                conversation_id=conversation_id,
                payload={
                    "event": "inbox.message.created",
                    "conversation_id": str(conversation_id),
                    "message": response.model_dump(mode="json"),
                },
                exclude_user_id=current_user.id,
            )
        except Exception:
            logger.exception(
                "Failed to broadcast inbox update for message %s",
                message.id,
            )

        return response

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
    
    except BlockedUserError as error:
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

        response = MessageResponse.model_validate(message)

        response = await MessageResponseService.add_download_urls(
            response,
            message,
        )

        try:
            await broadcast_conversation_event(
                conversation_id=conversation_id,
                payload={
                    "event": "message.updated",
                    "conversation_id": str(conversation_id),
                    "message": response.model_dump(mode="json"),
                },
                exclude_user_id=current_user.id,
            )
        except Exception:
            logger.exception(
                "Failed to broadcast updated message %s",
                message.id,
            )

        return response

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

        try:
            await broadcast_conversation_event(
                conversation_id=conversation_id,
                payload={
                    "event": "message.deleted",
                    "conversation_id": str(conversation_id),
                    "message_id": str(message_id),
                },
                exclude_user_id=current_user.id,
            )
        except Exception:
            logger.exception(
                "Failed to broadcast deleted message %s",
                message_id,
            )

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

@router.post(
    "/{conversation_id}/messages/{message_id}/forward",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def forward_message(
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
    request: MessageForwardRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        message = await MessageService.forward_message(
            db,
            source_conversation_id=conversation_id,
            message_id=message_id,
            sender=current_user,
            destination_user_id=request.destination_user_id,
        )

        # 1. Commit the forwarded message and its receipt records.
        await db.commit()

        # 2. Convert the saved message into the API response schema.
        response = MessageResponse.model_validate(message)

        response = await MessageResponseService.add_download_urls(
                response,
                message,
            )

        # 3. Notify the destination conversation through WebSocket.
        try:
            await broadcast_conversation_event(
                conversation_id=message.conversation_id,
                payload={
                    "event": "message.created",
                    "conversation_id": str(message.conversation_id),
                    "message": response.model_dump(mode="json"),
                },
                exclude_user_id=current_user.id,
            )
        except Exception:
            logger.exception(
                "Failed to broadcast forwarded message %s",
                message.id,
            )
        
        try:
            await broadcast_inbox_event(
                conversation_id=message.conversation_id,
                payload={
                    "event": "inbox.message.created",
                    "conversation_id": str(message.conversation_id),
                    "message": response.model_dump(mode="json"),
                },
                exclude_user_id=current_user.id,
            )
        except Exception:
            logger.exception(
                "Failed to broadcast forwarded inbox update for message %s",
                message.id,
            )

        # 4. Return the saved forwarded message.
        return response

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

    except BlockedUserError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error

    except ContactRequiredError as error:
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

@router.post(
    "/{conversation_id}/messages/{message_id}/star",
    response_model=StarredMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def star_message(
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        starred_message, message = await MessageService.star_message(
            db,
            conversation_id=conversation_id,
            message_id=message_id,
            user=current_user,
        )

        await db.commit()

        return StarredMessageResponse(
            starred_at=starred_message.created_at,
            message=message,
        )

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
    
@router.delete(
    "/{conversation_id}/messages/{message_id}/star",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def unstar_message(
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        await MessageService.unstar_message(
            db,
            conversation_id=conversation_id,
            message_id=message_id,
            user=current_user,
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

    except Exception:
        await db.rollback()
        raise


@starred_router.get(
    "/starred",
    response_model=list[StarredMessageResponse],
)
async def get_starred_messages(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    starred_messages = await MessageService.get_starred_messages(
        db,
        user=current_user,
    )

    url_cache: dict[uuid.UUID, str] = {}
    responses = []

    for starred_message, message in starred_messages:
        message_response = MessageResponse.model_validate(message)

        message_response = (
            await MessageResponseService.add_download_urls(
                message_response,
                message,
                url_cache=url_cache,
            )
        )

        responses.append(
            StarredMessageResponse(
                starred_at=starred_message.created_at,
                message=message_response,
            )
        )

    return responses


@router.post(
    "/{conversation_id}/messages/{message_id}/pin",
    response_model=PinnedMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def pin_message(
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
    payload: PinMessageRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        pinned_message, message = await MessageService.pin_message(
            db,
            conversation_id=conversation_id,
            message_id=message_id,
            sender=current_user,
            scope=payload.scope,
        )

        await db.commit()

        return PinnedMessageResponse(
            pinned_at=pinned_message.created_at,
            scope=pinned_message.scope,
            message=message,
        )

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

    except PinPermissionError as error:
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


@router.get(
    "/{conversation_id}/pins",
    response_model=list[PinnedMessageResponse],
)
async def get_pinned_messages(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        pinned_messages = await MessageService.get_pinned_messages(
            db,
            conversation_id=conversation_id,
            sender=current_user,
        )

        url_cache: dict[uuid.UUID, str] = {}
        responses = []

        for pinned_message, message in pinned_messages:
            message_response = MessageResponse.model_validate(message)

            message_response = (
                await MessageResponseService.add_download_urls(
                    message_response,
                    message,
                    url_cache=url_cache,
                )
            )

            responses.append(
                PinnedMessageResponse(
                    pinned_at=pinned_message.created_at,
                    scope=pinned_message.scope,
                    message=message_response,
                )
            )

        return responses

    except ConversationAccessError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error


@router.delete(
    "/{conversation_id}/pins/{scope}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def unpin_message(
    conversation_id: uuid.UUID,
    scope: Literal["personal", "group"],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        await MessageService.unpin_message(
            db,
            conversation_id=conversation_id,
            sender=current_user,
            scope=scope,
        )

        await db.commit()

        return None

    except ConversationAccessError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except PinPermissionError as error:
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
    
@router.put(
     "/{conversation_id}/messages/{message_id}/reaction",
     response_model=list[MessageReactionResponse],
     status_code=status.HTTP_200_OK,
)
async def toggle_message_reaction(
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
    request: MessageReactionCreate,
    current_user: User =  Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        _, reactions = await MessageService.toggle_message_reaction(
            db,
            conversation_id=conversation_id,
            message_id=message_id,
            user=current_user,
            emoji=request.emoji,
        )

        await db.commit()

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
    
    response = [
        MessageReactionResponse.model_validate(reaction)
        for reaction in reactions
    ]
    
    try:
        await broadcast_conversation_event(
            conversation_id=conversation_id,
            payload={
                "event": "message.reaction.updated",
                "conversation_id": str(conversation_id),
                "message_id": str(message_id),
                "reactions": [
                    item.model_dump(mode="json")
                    for item in response
                ],
            },
            exclude_user_id=current_user.id,
        )
    except Exception:
        logger.exception(
            "Failed to broadcast reaction update for message %s",
            message_id,
        )

    return response