import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.conversation import (
    DirectConversationCreate,
    DirectConversationResponse,
    UserConversationResponse,
)
from app.services.conversation_service import (
    ContactRequiredError,
    ConversationService,
)
from app.schemas.conversation import (
    ConversationMuteUpdate,
    DirectConversationCreate,
    DirectConversationResponse,
    UserConversationResponse,
)

router = APIRouter(
    prefix="/conversations",
    tags=["Conversations"],
)

@router.get(
    "",
    response_model=list[UserConversationResponse],
    status_code=status.HTTP_200_OK,
)
async def get_user_conversations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await ConversationService.get_user_conversations(
        db,
        current_user.id,
    )

@router.get(
    "/{conversation_id}",
    response_model=UserConversationResponse,
    status_code=status.HTTP_200_OK,
)
async def get_user_conversation(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conversation = await ConversationService.get_user_conversation(
        db,
        conversation_id,
        current_user.id,
    )

    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )

    return conversation

@router.post(
    "/direct",
    response_model=DirectConversationResponse,
    status_code=status.HTTP_200_OK,
)
async def get_or_create_direct_conversation(
    request: DirectConversationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        conversation, participants, is_new = (
            await ConversationService.get_or_create_direct(
                db,
                current_user,
                request.contact_user_id,
            )
        )

        await db.commit()

        return {
            "id": conversation.id,
            "type": conversation.type,
            "created_at": conversation.created_at,
            "participants": participants,
            "is_new": is_new,
        }

    except ContactRequiredError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        raise


@router.delete(
    "/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
async def delete_user_conversation(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    deleted = await ConversationService.delete_user_conversation(
        db,
        conversation_id,
        current_user.id,
    )

    if not deleted:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )

    await db.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{conversation_id}/clear",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
async def clear_user_conversation(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Response:
    cleared = await ConversationService.clear_user_conversation(
        db=db,
        conversation_id=conversation_id,
        user_id=current_user.id,
    )
    
    if not cleared:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )
    
    await db.commit()
    
    return  Response(status_code=status.HTTP_204_NO_CONTENT)

@router.patch(
    "/{conversation_id}/mute",
    response_model=ConversationMuteUpdate,
    status_code=status.HTTP_200_OK,
)
async def update_conversation_mute(
    conversation_id: uuid.UUID,
    request: ConversationMuteUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    updated = await ConversationService.set_conversation_mute(
        db,
        conversation_id,
        current_user.id,
        request.is_muted,
    )

    if not updated:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )

    await db.commit()

    return {"is_muted": request.is_muted}