import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.status_update import (
    StatusUpdateCreate,
    StatusUpdateResponse,
)
from app.schemas.status_view import StatusViewResponse
from app.services.status_service import (
    InvalidStatusAttachmentError,
    InvalidStatusAudienceError,
    StatusService,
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

        return await StatusService.build_status_response(status_update)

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