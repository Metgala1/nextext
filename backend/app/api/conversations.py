import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.conversation import (
    ConversationMuteUpdate,
    DirectConversationCreate,
    DirectConversationResponse,
    GroupConversationCreate,
    GroupConversationUpdate,
    GroupMembersAddRequest,
    GroupMembersAddResponse,
    UserConversationResponse,
)
from app.services.conversation_service import (
    ContactRequiredError,
    ConversationService,
    GroupCreationError,
    GroupNotFoundError,
    GroupPermissionError,
    GroupUpdateError,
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

@router.post(
    "/group",
    response_model=UserConversationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_group_conversation(
    request: GroupConversationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        conversation, participants = (
            await ConversationService.create_group(
                db,
                current_user,
                request.title,
                request.description,
                request.participant_ids,
            )
        )

        response = {
            "id": conversation.id,
            "type": conversation.type,
            "title": conversation.title,
            "description": conversation.description,
            "created_by_id": conversation.created_by_id,
            "created_at": conversation.created_at,
            "updated_at": conversation.updated_at,
            "participants": [
                {
                    "id": user.id,
                    "username": user.username,
                    "display_name": user.display_name,
                    "role": role,
                }
                for user, role in participants
            ],
            "last_message": None,
            "unread_count": 0,
            "is_muted": False,
        }

        await db.commit()

        return response

    except GroupCreationError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        raise


@router.post(
    "/{conversation_id}/members",
    response_model=GroupMembersAddResponse,
    status_code=status.HTTP_200_OK,
)
async def add_group_members(
    conversation_id: uuid.UUID,
    request: GroupMembersAddRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await ConversationService.add_group_members(
            db=db,
            conversation_id=conversation_id,
            requester_id=current_user.id,
            user_ids=request.user_ids,
        )

        await db.commit()

        return result

    except GroupNotFoundError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except GroupPermissionError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        raise


@router.delete(
    "/{conversation_id}/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_group_member(
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        await ConversationService.remove_group_member(
            db=db,
            conversation_id=conversation_id,
            requester_id=current_user.id,
            target_user_id=user_id,
        )

        await db.commit()

        return Response(status_code=status.HTTP_204_NO_CONTENT)

    except GroupNotFoundError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except GroupPermissionError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        raise

@router.post(
    "/{conversation_id}/members/{user_id}/admin",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def promote_group_member(
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        await ConversationService.promote_group_member(
            db=db,
            conversation_id=conversation_id,
            requester_id=current_user.id,
            target_user_id=user_id,
        )

        await db.commit()

        return Response(status_code=status.HTTP_204_NO_CONTENT)

    except GroupNotFoundError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except GroupPermissionError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        raise
    

@router.delete(
    "/{conversation_id}/members/{user_id}/admin",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def demote_group_admin(
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        await ConversationService.demote_group_admin(
            db=db,
            conversation_id=conversation_id,
            requester_id=current_user.id,
            target_user_id=user_id,
        )

        await db.commit()

        return Response(status_code=status.HTTP_204_NO_CONTENT)

    except GroupNotFoundError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except GroupPermissionError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        raise

@router.patch(
    "/{conversation_id}",
    response_model=UserConversationResponse,
    status_code=status.HTTP_200_OK,
)
async def edit_group_conversation(
    conversation_id: uuid.UUID,
    request: GroupConversationUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        updates = request.model_dump(exclude_unset=True)

        await ConversationService.edit_group(
            db=db,
            conversation_id=conversation_id,
            requester_id=current_user.id,
            updates=updates,
        )

        updated_conversation = await ConversationService.get_user_conversation(
            db,
            conversation_id,
            current_user.id,
        )

        await db.commit()

        return updated_conversation

    except GroupNotFoundError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except GroupPermissionError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error

    except GroupUpdateError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        raise
    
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

@router.post(
    "/{conversation_id}/leave",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
async def leave_group_conversation(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    try:
        await ConversationService.leave_group(
            db=db,
            conversation_id=conversation_id,
            requester_id=current_user.id,
        )

        await db.commit()

        return Response(status_code=status.HTTP_204_NO_CONTENT)

    except GroupNotFoundError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except GroupPermissionError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        raise