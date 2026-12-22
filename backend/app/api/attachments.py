
import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.message_attachment import (
    AttachmentResponse,
    AttachmentUploadRequest,
    AttachmentUploadResponse,
)
from app.services.attachment_service import (
    AttachmentMetadataMismatchError,
    AttachmentNotFoundError,
    AttachmentNotReadyError,
    AttachmentService,
    AttachmentUploadError,
    AttachmentVerificationError,
    InvalidAttachmentError,
)

router = APIRouter(
    prefix="/attachments",
    tags=["Attachments"],
)

logger = logging.getLogger(__name__)


@router.post(
    "/uploads",
    response_model=AttachmentUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_attachment_upload(
    request: AttachmentUploadRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        attachment, upload_details = await AttachmentService.create_upload(
            db,
            user_id=current_user.id,
            file_name=request.file_name,
            mime_type=request.mime_type,
            size_bytes=request.size_bytes,
        )

        return AttachmentUploadResponse(
            attachment=attachment,
            upload_url=upload_details["upload_url"],
            bucket=upload_details["bucket"],
            storage_key=upload_details["storage_key"],
        )

    except InvalidAttachmentError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error

    except AttachmentUploadError as error:
        logger.exception("Failed to prepare attachment upload.")

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        raise


@router.post(
    "/uploads/{attachment_id}/confirm",
    response_model=AttachmentResponse,
    status_code=status.HTTP_200_OK,
)
async def confirm_attachment_upload(
    attachment_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        attachment = await AttachmentService.confirm_upload(
            db,
            user_id=current_user.id,
            attachment_id=attachment_id,
        )

        await db.commit()

        return attachment

    except AttachmentNotFoundError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except AttachmentNotReadyError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    except AttachmentMetadataMismatchError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error

    except AttachmentVerificationError as error:
        await db.rollback()
        logger.exception("Failed to verify uploaded attachment.")

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        raise
