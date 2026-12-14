import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.broadcast_list import (
    BroadcastListCreate,
    BroadcastListCreateResponse,
    BroadcastListDetailResponse,
    BroadcastListResponse,
    BroadcastListUpdate,
    BroadcastRecipientsAddResponse,
    BroadcastRecipientsRemoveResponse,
    BroadcastRecipientsRequest,
)
from app.services.broadcast_list_service import (
    BroadcastListNotFoundError,
    BroadcastListService,
    InvalidBroadcastListNameError,
)

router = APIRouter(
    prefix="/broadcasts",
    tags=["Broadcasts"],
)


def not_found(error: Exception) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=str(error),
    )


def invalid_name(error: Exception) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail=str(error),
    )


@router.post(
    "",
    response_model=BroadcastListCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_broadcast_list(
    request: BroadcastListCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await BroadcastListService.create_list(
            db,
            owner=current_user,
            name=request.name,
            recipient_ids=request.recipient_ids,
        )

        response = BroadcastListCreateResponse(
            broadcast_list=BroadcastListResponse.model_validate(
                result["broadcast_list"]
            ),
            added_user_ids=result["added_user_ids"],
            skipped_user_ids=result["skipped_user_ids"],
        )

        await db.commit()

        return response

    except InvalidBroadcastListNameError as error:
        await db.rollback()
        raise invalid_name(error) from error

    except Exception:
        await db.rollback()
        raise


@router.get(
    "",
    response_model=list[BroadcastListResponse],
)
async def get_broadcast_lists(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    lists = await BroadcastListService.list_lists(
        db,
        owner=current_user,
    )

    return [
        BroadcastListResponse.model_validate(item) for item in lists
    ]


@router.get(
    "/{broadcast_list_id}",
    response_model=BroadcastListDetailResponse,
)
async def get_broadcast_list(
    broadcast_list_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await BroadcastListService.get_list(
            db,
            owner=current_user,
            broadcast_list_id=broadcast_list_id,
        )

        return BroadcastListDetailResponse(
            **BroadcastListResponse.model_validate(
                result["broadcast_list"]
            ).model_dump(),
            recipient_ids=result["recipient_ids"],
        )

    except BroadcastListNotFoundError as error:
        raise not_found(error) from error


@router.patch(
    "/{broadcast_list_id}",
    response_model=BroadcastListResponse,
)
async def rename_broadcast_list(
    broadcast_list_id: uuid.UUID,
    request: BroadcastListUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        broadcast_list = await BroadcastListService.rename_list(
            db,
            owner=current_user,
            broadcast_list_id=broadcast_list_id,
            name=request.name,
        )

        response = BroadcastListResponse.model_validate(broadcast_list)

        await db.commit()

        return response

    except BroadcastListNotFoundError as error:
        await db.rollback()
        raise not_found(error) from error

    except InvalidBroadcastListNameError as error:
        await db.rollback()
        raise invalid_name(error) from error

    except Exception:
        await db.rollback()
        raise


@router.delete(
    "/{broadcast_list_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_broadcast_list(
    broadcast_list_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        await BroadcastListService.delete_list(
            db,
            owner=current_user,
            broadcast_list_id=broadcast_list_id,
        )

        await db.commit()

        return Response(status_code=status.HTTP_204_NO_CONTENT)

    except BroadcastListNotFoundError as error:
        await db.rollback()
        raise not_found(error) from error

    except Exception:
        await db.rollback()
        raise


@router.post(
    "/{broadcast_list_id}/recipients",
    response_model=BroadcastRecipientsAddResponse,
)
async def add_broadcast_recipients(
    broadcast_list_id: uuid.UUID,
    request: BroadcastRecipientsRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await BroadcastListService.add_recipients(
            db,
            owner=current_user,
            broadcast_list_id=broadcast_list_id,
            recipient_ids=request.recipient_ids,
        )

        await db.commit()

        return result

    except BroadcastListNotFoundError as error:
        await db.rollback()
        raise not_found(error) from error

    except Exception:
        await db.rollback()
        raise


@router.post(
    "/{broadcast_list_id}/recipients/remove",
    response_model=BroadcastRecipientsRemoveResponse,
)
async def remove_broadcast_recipients(
    broadcast_list_id: uuid.UUID,
    request: BroadcastRecipientsRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await BroadcastListService.remove_recipients(
            db,
            owner=current_user,
            broadcast_list_id=broadcast_list_id,
            recipient_ids=request.recipient_ids,
        )

        await db.commit()

        return result

    except BroadcastListNotFoundError as error:
        await db.rollback()
        raise not_found(error) from error

    except Exception:
        await db.rollback()
        raise