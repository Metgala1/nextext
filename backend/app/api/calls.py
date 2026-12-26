
import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.call import (
    CallCreate,
    CallHistoryPage,
    CallResponse,
    GroupCallCreateResponse,
    IceServer,
    LiveKitTokenResponse,
)
from app.services.call_service import (
    CallAlreadyActiveError,
    CallNotAllowedError,
    CallNotFoundError,
    CallService,
    CallStateError,
    CallUserUnavailableError,
)
from app.services.group_call_service import GroupCallService
from app.services.livekit_service import (
    LiveKitConfigurationError,
    LiveKitService,
)
from app.services.turn_service import (
    TurnConfigurationError,
    TurnProviderError,
    TurnService,
)
from app.websockets.connection_manager import manager

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/calls",
    tags=["Calls"],
)


async def notify_call_participant(
    *,
    recipient_id: uuid.UUID,
    call: object,
    event: str,
) -> None:
    """Send a best-effort call lifecycle notification."""

    if not manager.is_connected(recipient_id):
        return

    try:
        notification_sent = await manager.send_personal_message(
            message={
                "event": event,
                "call": {
                    "id": str(call.id),
                    "conversation_id": str(call.conversation_id),
                    "initiator_id": (
                        str(call.initiator_id)
                        if call.initiator_id
                        else None
                    ),
                    "call_type": call.call_type,
                    "status": call.status,
                    "started_at": (
                        call.started_at.isoformat()
                        if call.started_at
                        else None
                    ),
                    "ended_at": (
                        call.ended_at.isoformat()
                        if call.ended_at
                        else None
                    ),
                },
            },
            user_id=recipient_id,
        )

        if not notification_sent:
            logger.warning(
                "Call notification %s was not delivered for call %s.",
                event,
                call.id,
            )

    except Exception:
        logger.exception(
            "Could not send call notification %s for call %s.",
            event,
            call.id,
        )


async def notify_group_call_members(
    *,
    conversation_id: uuid.UUID,
    call: object,
    event: str,
    exclude_user_id: uuid.UUID | None = None,
) -> None:
    """Broadcast a group-call lifecycle event to connected room members."""

    try:
        await manager.broadcast_to_room(
            conversation_id=conversation_id,
            message={
                "event": event,
                "call": {
                    "id": str(call.id),
                    "conversation_id": str(call.conversation_id),
                    "initiator_id": (
                        str(call.initiator_id)
                        if call.initiator_id
                        else None
                    ),
                    "call_type": call.call_type,
                    "status": call.status,
                    "started_at": (
                        call.started_at.isoformat()
                        if call.started_at
                        else None
                    ),
                    "ended_at": (
                        call.ended_at.isoformat()
                        if call.ended_at
                        else None
                    ),
                },
            },
            exclude_user_id=exclude_user_id,
        )

    except Exception:
        logger.exception(
            "Could not broadcast group-call event %s for call %s.",
            event,
            call.id,
        )


async def perform_call_action(
    *,
    db: AsyncSession,
    call_id: uuid.UUID,
    current_user: User,
    action: str,
    event: str,
):
    """Execute a call lifecycle action and notify the other participant."""

    try:
        service_method = getattr(CallService, action)

        call, recipient_id = await service_method(
            db,
            call_id=call_id,
            user_id=current_user.id,
        )

        await db.commit()

    except CallNotFoundError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except CallNotAllowedError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error

    except CallStateError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        raise

    await notify_call_participant(
        recipient_id=recipient_id,
        call=call,
        event=event,
    )

    return call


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

    await notify_call_participant(
        recipient_id=recipient_id,
        call=call,
        event="call.incoming",
    )

    return call


@router.post(
    "/{call_id}/accept",
    response_model=CallResponse,
)
async def accept_call(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await perform_call_action(
        db=db,
        call_id=call_id,
        current_user=current_user,
        action="accept_call",
        event="call.accepted",
    )


@router.post(
    "/{call_id}/reject",
    response_model=CallResponse,
)
async def reject_call(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await perform_call_action(
        db=db,
        call_id=call_id,
        current_user=current_user,
        action="reject_call",
        event="call.rejected",
    )


@router.post(
    "/{call_id}/cancel",
    response_model=CallResponse,
)
async def cancel_call(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await perform_call_action(
        db=db,
        call_id=call_id,
        current_user=current_user,
        action="cancel_call",
        event="call.cancelled",
    )


@router.post(
    "/{call_id}/end",
    response_model=CallResponse,
)
async def end_call(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await perform_call_action(
        db=db,
        call_id=call_id,
        current_user=current_user,
        action="end_call",
        event="call.ended",
    )

@router.get("/ice-servers", response_model=list[IceServer])
async def get_ice_servers(
    current_user: User = Depends(get_current_user),
) -> list[IceServer]:
    """Return authenticated WebRTC ICE server configuration."""

    try:
        return await TurnService.get_ice_servers()

    except TurnConfigurationError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="TURN service is not configured.",
        ) from error

    except TurnProviderError as error:
        logger.error("TURN provider request failed.")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to retrieve call connection configuration.",
        ) from error

@router.get("", response_model=CallHistoryPage)
async def get_call_history(
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = await CallService.get_call_history(
        db,
        user_id=current_user.id,
        limit=limit,
        offset=offset,
    )

    return CallHistoryPage(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )

@router.get("/group/active", response_model=CallResponse | None)
async def get_active_group_call(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await GroupCallService.get_active_group_call(
            db,
            conversation_id=conversation_id,
            user_id=current_user.id,
        )
    except CallNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except CallNotAllowedError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error
    
@router.post(
    "/group",
    response_model=GroupCallCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_group_call(
    request: CallCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        call, unavailable_user_ids = (
            await GroupCallService.create_group_call(
                db,
                conversation_id=request.conversation_id,
                caller_id=current_user.id,
                call_type=request.call_type,
            )
        )

        await db.commit()

    except CallNotFoundError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except CallNotAllowedError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error

    except CallAlreadyActiveError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    except CallUserUnavailableError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        raise

    await notify_group_call_members(
        conversation_id=call.conversation_id,
        call=call,
        event="group_call.started",
        exclude_user_id=current_user.id,
    )

    return GroupCallCreateResponse(
        call=call,
        unavailable_user_ids=unavailable_user_ids,
    )

@router.post(
    "/{call_id}/join",
    response_model=CallResponse,
)
async def join_group_call(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        call, _participant = await GroupCallService.join_group_call(
            db,
            call_id=call_id,
            user_id=current_user.id,
        )

        await db.commit()

    except CallNotFoundError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except CallNotAllowedError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error

    except CallStateError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    except CallUserUnavailableError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        raise

    await notify_group_call_members(
        conversation_id=call.conversation_id,
        call=call,
        event="group_call.participant_joined",
        exclude_user_id=current_user.id,
    )

    return call


@router.post(
    "/{call_id}/leave",
    response_model=CallResponse,
)
async def leave_group_call(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        call, _participant, call_ended = (
            await GroupCallService.leave_group_call(
                db,
                call_id=call_id,
                user_id=current_user.id,
            )
        )

        await db.commit()

    except CallNotFoundError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except CallNotAllowedError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error

    except CallStateError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        raise

    # Clean up the participant's LiveKit connection after DB commit.
    try:
        if call_ended:
            await LiveKitService.delete_room(
                call_id=call.id,
            )
        else:
            await LiveKitService.remove_participant(
                call_id=call.id,
                user_id=current_user.id,
            )

    except Exception:
        logger.exception(
            "Failed to clean up LiveKit after user %s left call %s.",
            current_user.id,
            call.id,
        )

    await notify_group_call_members(
        conversation_id=call.conversation_id,
        call=call,
        event=(
            "group_call.ended"
            if call_ended
            else "group_call.participant_left"
        ),
        exclude_user_id=current_user.id,
    )
    return call

@router.post(
    "/{call_id}/decline",
    response_model=CallResponse,
)
async def decline_group_call(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        call, _participant = await GroupCallService.decline_group_call(
            db,
            call_id=call_id,
            user_id=current_user.id,
        )

        await db.commit()

    except CallNotFoundError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except CallNotAllowedError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error

    except CallStateError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        raise

    await notify_group_call_members(
        conversation_id=call.conversation_id,
        call=call,
        event="group_call.participant_declined",
        exclude_user_id=current_user.id,
    )

    return call


@router.get(
    "/{call_id}/livekit-token",
    response_model=LiveKitTokenResponse,
)
async def get_group_call_livekit_token(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        call = await GroupCallService.authorize_livekit_access(
            db,
            call_id=call_id,
            user_id=current_user.id,
        )

        token = LiveKitService.create_participant_token(
            call_id=call.id,
            user_id=current_user.id,
        )

        if not settings.LIVEKIT_URL:
            raise LiveKitConfigurationError(
                "LiveKit is not properly configured."
            )

        return LiveKitTokenResponse(
            url=settings.LIVEKIT_URL,
            token=token,
            room_name=LiveKitService.get_room_name(call.id),
        )

    except CallNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except CallNotAllowedError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error

    except CallStateError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    except LiveKitConfigurationError as error:
        logger.error("LiveKit is not properly configured.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Group calling is temporarily unavailable.",
        ) from error
