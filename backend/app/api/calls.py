import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.call import CallCreate, CallResponse
from app.services.call_service import (
    CallAlreadyActiveError,
    CallNotAllowedError,
    CallNotFoundError,
    CallService,
    CallUserUnavailableError,
)
from app.websockets.connection_manager import manager

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/calls",
    tags=["Calls"],
)


@router.post(
    "",
    response_model=CallResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_call(
    request: CallCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        call, recipient_id = await CallService.create_call(
            db,
            conversation_id=request.conversation_id,
            caller_id=current_user.id,
            call_type=request.call_type,
        )

        await db.commit()

    except CallNotFoundError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        ) from error

    except CallNotAllowedError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error

    except CallUserUnavailableError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Participant unavailable.",
        ) from error
        
    except CallAlreadyActiveError as error:
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=str(error),
            ) from error

    except Exception:
        await db.rollback()
        raise
    

    # The call is already committed. Notification failure must not
    # turn a successful call creation into an HTTP failure.
    if manager.is_connected(recipient_id):
        try:
            notification_sent = await manager.send_personal_message(
                message={
                    "event": "call.incoming", 
                    "call": {
                        "id": str(call.id),
                        "conversation_id": str(call.conversation_id),
                        "initiator_id": str(call.initiator_id),
                        "call_type": call.call_type,
                        "status": call.status,
                    },
                },
                user_id=recipient_id,
            )

            if not notification_sent:
                logger.warning(
                    "Incoming-call notification was not delivered for call %s.",
                    call.id,
                )

        except Exception:
            logger.exception(
                "Could not send incoming-call notification for call %s.",
                call.id,
            )

    return call