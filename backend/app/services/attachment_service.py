
import uuid
from typing import ClassVar

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.attachment import Attachment
from app.repositories.attachment_repository import AttachmentRepository
from app.services.storage_service import (
    StorageObjectNotFoundError,
    StorageService,
    StorageServiceError,
)


class InvalidAttachmentError(Exception):
    pass


class AttachmentUploadError(Exception):
    pass

class AttachmentNotFoundError(Exception):
    pass


class AttachmentNotReadyError(Exception):
    pass


class AttachmentMetadataMismatchError(Exception):
    pass

class AttachmentVerificationError(Exception):
    pass

class AttachmentService:

    ALLOWED_MIME_TYPES: ClassVar[dict[str, str]] = {
        "image/jpeg": "image",
        "image/png": "image",
        "image/webp": "image",
        "image/gif": "image",
        "video/mp4": "video",
        "video/quicktime": "video",
        "video/webm": "video",
        "audio/mpeg": "audio",
        "audio/mp4": "audio",
        "audio/ogg": "audio",
        "audio/wav": "audio",
        "audio/webm": "audio",
        "application/pdf": "document",
        "text/plain": "document",
        "text/csv": "document",
        "application/msword": "document",
        (
            "application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document"
        ): "document",
        (
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ): "document",
        (
            "application/vnd.openxmlformats-officedocument."
            "presentationml.presentation"
        ): "document",
    }

    @staticmethod
    def get_media_type(mime_type: str) -> str:
        normalized_mime_type = mime_type.strip().lower()

        media_type = AttachmentService.ALLOWED_MIME_TYPES.get(
            normalized_mime_type
        )

        if media_type is None:
            raise InvalidAttachmentError(
                "This file type is not supported."
            )

        return media_type

    @staticmethod
    def validate_upload(
        *,
        file_name: str,
        mime_type: str,
        size_bytes: int,
    ) -> str:

        # 1. Validate filename.
        cleaned_file_name = file_name.strip()

        if not cleaned_file_name or len(cleaned_file_name) > 255:
            raise InvalidAttachmentError(
                "Filename must contain between 1 and 255 characters."
            )

        if "/" in cleaned_file_name or "\\" in cleaned_file_name:
            raise InvalidAttachmentError(
                "Invalid filename."
            )

        # 2. Validate file size.
        if size_bytes <= 0:
            raise InvalidAttachmentError(
                "Empty files are not allowed."
            )

        if size_bytes > settings.MAX_ATTACHMENT_SIZE_BYTES:
            raise InvalidAttachmentError(
                "File exceeds the maximum allowed size of 50 MB."
            )

        # 3. Validate MIME type and return its category.
        return AttachmentService.get_media_type(mime_type)

    @staticmethod
    def _generate_storage_key(
        *,
        user_id: uuid.UUID,
    ) -> str:
        unique_id = uuid.uuid4()

        return f"users/{user_id}/{unique_id}"

    @staticmethod
    async def create_upload(
        db: AsyncSession,
        *,
        user_id: uuid.UUID,
        file_name: str,
        mime_type: str,
        size_bytes: int,
    ) -> tuple[Attachment, dict[str, str]]:

        # 1. Validate file metadata.
        media_type = AttachmentService.validate_upload(
            file_name=file_name,
            mime_type=mime_type,
            size_bytes=size_bytes,
        )

        # 2. Generate a server-controlled storage path.
        storage_key = AttachmentService._generate_storage_key(
            user_id=user_id,
        )

        # 3. Create the pending database record.
        attachment = await AttachmentRepository.create(
            db,
            uploaded_by_user_id=user_id,
            bucket=settings.SUPABASE_STORAGE_BUCKET,
            storage_key=storage_key,
            file_name=file_name.strip(),
            mime_type=mime_type.strip().lower(),
            media_type=media_type,
            size_bytes=size_bytes,
        )

        # 4. Commit before contacting Supabase.
        await db.commit()

        # 5. Request the signed upload token.
        try:
            upload_details = (
                await StorageService.create_signed_upload_url(
                    bucket=attachment.bucket,
                    storage_key=attachment.storage_key,
                )
            )

            return attachment, {
                **upload_details,
                "bucket": attachment.bucket,
                "storage_key": attachment.storage_key,
            }

        except StorageServiceError as error:
            # 6. Mark the attachment as failed.
            try:
                await AttachmentRepository.mark_failed(
                    db,
                    attachment=attachment,
                )
                await db.commit()

            except Exception:
                await db.rollback()
                raise

            raise AttachmentUploadError(
                "Could not prepare the file upload."
            ) from error
            
    @staticmethod
    async def confirm_upload(
        db: AsyncSession,
        *,
        user_id: uuid.UUID,
        attachment_id: uuid.UUID,
    ) -> Attachment:

        # 1. Retrieve the attachment belonging to this user.
        attachment = await AttachmentRepository.get_owned_by_id_for_update(
            db,
            attachment_id=attachment_id,
            user_id=user_id,
        )

        if attachment is None:
            raise AttachmentNotFoundError(
                "Attachment not found."
            )

        # 2. Make confirmation idempotent.
        if attachment.status == "ready":
            return attachment

        if attachment.status != "pending":
            raise AttachmentNotReadyError(
                "This attachment cannot be confirmed."
            )

        # 3. Copy the trusted database metadata.
        bucket = attachment.bucket
        storage_key = attachment.storage_key
        expected_size = attachment.size_bytes
        expected_mime_type = attachment.mime_type

        # 4. Close the read transaction before network communication.
        await db.rollback()

        # 5. Verify that the object exists in Supabase.
        try:
            actual_metadata = (
                await StorageService.get_object_metadata(
                    bucket=bucket,
                    storage_key=storage_key,
                )
            )

        except StorageObjectNotFoundError as error:
            raise AttachmentVerificationError(
                "Uploaded file was not found in storage."
            ) from error

        except StorageServiceError as error:
            raise AttachmentVerificationError(
                "Could not verify the uploaded file."
            ) from error

        # 6. Compare actual metadata with expected metadata.
        if (
            actual_metadata["size_bytes"] != expected_size
            or actual_metadata["mime_type"] != expected_mime_type
        ):
            raise AttachmentMetadataMismatchError(
                "Uploaded file metadata does not match."
            )

        # 7. Retrieve the record again before updating it.
        attachment = (
            await AttachmentRepository.get_owned_by_id_for_update(
                db,
                attachment_id=attachment_id,
                user_id=user_id,
            )
        )

        if attachment is None:
            raise AttachmentNotFoundError(
                "Attachment not found."
            )

        if attachment.status == "ready":
            return attachment

        if attachment.status != "pending":
            raise AttachmentNotReadyError(
                "This attachment cannot be confirmed."
            )

        # 8. Mark the verified attachment as ready.
        return await AttachmentRepository.mark_ready(
            db,
            attachment=attachment,
        )
