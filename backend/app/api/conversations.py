
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.conversation import (
    DirectConversationCreate,
    DirectConversationResponse,
)
from app.services.conversation_service import (
    ContactRequiredError,
    ConversationService,
)

router = APIRouter(
    prefix="/conversations",
    tags=["Conversations"],
)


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
