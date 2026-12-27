import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.message import MessageResponse
from app.schemas.status_reaction import (
    StatusReactionCreate,
    StatusReactionResponse,
)
from app.schemas.status_reply import StatusReplyCreate
from app.schemas.status_update import (
    StatusUpdateCreate,
    StatusUpdateResponse,
)
from app.schemas.status_view import StatusViewResponse
from app.services.conversation_authorization_service import (
    ConversationAccessError,
)
from app.services.conversation_service import (
    BlockedUserError,
    ContactRequiredError,
)
from app.services.message_response_service import MessageResponseService
from app.services.message_service import InvalidMessageError
from app.services.status_service import (
    InvalidStatusAttachmentError,
    InvalidStatusAudienceError,
    StatusService,
)
from app.websockets.router import (
    broadcast_conversation_event,
    broadcast_inbox_event,
    broadcast_status_event,
)

router = APIRouter(
    prefix="/statuses",
    tags=["Statuses"],
)

logger = logging.getLogger(__name__)


@router.post(
    "",
    response_model=StatusUpdateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_status(
    request: StatusUpdateCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        status_update = await StatusService.create_status(
            db,
            user_id=current_user.id,
            media_type=request.media_type,
            content=request.content,
            attachment_id=request.attachment_id,
            audience_mode=request.audience_mode,
            audience_user_ids=request.audience_user_ids,
        )

        await db.commit()
        await db.refresh(status_update)

        return await StatusService.build_status_response(
            db,
            status_update=status_update,
            requester_id=current_user.id,
        )

    except InvalidStatusAttachmentError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error

    except InvalidStatusAudienceError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error

    except HTTPException:
        await db.rollback()
        raise

    except Exception:
        await db.rollback()
        logger.exception("Failed to create status.")
        raise


@router.get(
    "/mine",
    response_model=list[StatusUpdateResponse],
)
async def get_my_statuses(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await StatusService.get_my_statuses(
        db,
        user_id=current_user.id,
    )


@router.get(
    "/feed",
    response_model=list[StatusUpdateResponse],
)
async def get_status_feed(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await StatusService.get_statuses_for_me(
        db,
        viewer_id=current_user.id,
    )

@router.post(
    "/{status_id}/view",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def record_status_view(
    status_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        await StatusService.record_status_view(
            db,
            status_id=status_id,
            viewer_id=current_user.id,
        )

        await db.commit()

    except ValueError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        logger.exception("Failed to record status view.")
        raise


@router.get(
    "/{status_id}/views",
    response_model=list[StatusViewResponse],
)
async def get_status_viewers(
    status_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await StatusService.get_status_viewers(
            db,
            status_id=status_id,
            owner_id=current_user.id,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
        
@router.delete(
    "/{status_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_status(
    status_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    try:
        await StatusService.delete_status(
            db,
            status_id=status_id,
            user_id=current_user.id,
        )

        await db.commit()

        return Response(status_code=status.HTTP_204_NO_CONTENT)

    except ValueError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()

        logger.exception("Failed to delete status.")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not delete status.",
        ) from None
    
@router.post(
    "/{status_id}/replies",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def reply_to_status(
    status_id: uuid.UUID,
    request: StatusReplyCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        # 1. Create a normal message and associate it with the status.
        message, status_reply, status_update, status_author = (
            await StatusService.reply_to_status(
                db,
                status_id=status_id,
                sender=current_user,
                content=request.content,
            )
        )

        # 2. Commit the message and status-reply association together.
        await db.commit()

        # 3. Build the normal message response.
        response = MessageResponse.model_validate(message)

        # 4. Attach the original status preview.
        response = await MessageResponseService.add_status_reply_preview(
            response,
            (status_reply, status_update, status_author),
        )

        conversation_id = message.conversation_id

        # 5. Notify participants that a new message was created.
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
                "Failed to broadcast status reply message %s",
                message.id,
            )

        # 6. Notify inbox subscribers.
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
                "Failed to broadcast inbox update for status reply %s",
                message.id,
            )

        return response

    except ValueError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except ConversationAccessError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except ContactRequiredError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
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
        logger.exception("Failed to reply to status.")
        raise
    

@router.put(
    "/{status_id}/reaction",
    response_model=StatusReactionResponse,
)
async def react_to_status(
    status_id: uuid.UUID,
    request: StatusReactionCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        response, status_owner_id = await StatusService.react_to_status(
            db,
            status_id=status_id,
            user=current_user,
            emoji=request.emoji,
        )

        await db.commit()

        await broadcast_status_event(
            recipient_id=status_owner_id,
            payload={
                "event": "status.reaction",
                "status_id": str(status_id),
                "reaction": response.model_dump(mode="json"),
            },
        )

        return response

    except ValueError as error:
        await db.rollback()
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        logger.exception("Failed to react to status.")
        raise

    
@router.delete(
    "/{status_id}/reaction",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_status_reaction(
    status_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        status_owner_id = await StatusService.remove_status_reaction(
            db,
            status_id=status_id,
            user_id=current_user.id,
        )

        await db.commit()

        await broadcast_status_event(
            recipient_id=status_owner_id,
            payload={
                "event": "status.reaction.deleted",
                "status_id": str(status_id),
                "user_id": str(current_user.id),
            },
        )

        return Response(status_code=status.HTTP_204_NO_CONTENT)

    except ValueError as error:
        await db.rollback()
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        logger.exception("Failed to remove status reaction.")
        raise