
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.message import Message
from app.models.status_reply import StatusReply
from app.models.status_update import StatusUpdate
from app.models.user import User
from app.repositories.attachment_repository import AttachmentRepository
from app.repositories.contact_repository import ContactRepository
from app.repositories.status_reaction_repository import (
    StatusReactionRepository,
)
from app.repositories.status_reply_repository import (
    StatusReplyRepository,
)
from app.repositories.status_repository import StatusRepository
from app.schemas.status_reaction import StatusReactionResponse
from app.schemas.status_update import StatusUpdateResponse
from app.schemas.status_view import StatusViewResponse
from app.services.conversation_service import ConversationService
from app.services.message_service import MessageService
from app.services.storage_service import StorageService


class InvalidStatusAudienceError(Exception):
    pass

class InvalidStatusAttachmentError(Exception):
    pass


class StatusService:

    @staticmethod
    async def create_status(
        db: AsyncSession,
        *,
        user_id: uuid.UUID,
        media_type: str,
        content: str | None,
        attachment_id: uuid.UUID | None,
        audience_mode: str,
        audience_user_ids: list[uuid.UUID],
    ):
        storage_key = None
        mime_type = None
        size_bytes = None

        if media_type == "text":
            content = (content or "").strip()

            if not content:
                raise ValueError("Status content cannot be empty.")

            if attachment_id is not None:
                raise ValueError("Text statuses cannot have attachments.")

        elif media_type in {"image", "video"}:
            if attachment_id is None:
                raise InvalidStatusAttachmentError(
                    "Image and video statuses require an attachment."
                )

            attachment = await AttachmentRepository.get_owned_by_id(
                db,
                attachment_id=attachment_id,
                user_id=user_id,
            )

            if attachment is None:
                raise InvalidStatusAttachmentError(
                    "Attachment not found or does not belong to you."
                )

            if attachment.status != "ready":
                raise InvalidStatusAttachmentError(
                    "Attachment must be uploaded and confirmed before publishing."
                )

            if attachment.media_type != media_type:
                raise InvalidStatusAttachmentError(
                    "Attachment type does not match the status media type."
                )

            content = content.strip() or None if content is not None else None
            storage_key = attachment.storage_key
            mime_type = attachment.mime_type
            size_bytes = attachment.size_bytes

        else:
            raise ValueError("Unsupported status media type.")

        mutual_contact_ids = set(
            await ContactRepository.get_mutual_contact_ids(
                db,
                user_id,
            )
        )

        selected_ids = set(audience_user_ids)

        if audience_mode == "contacts":
            audience_ids = mutual_contact_ids

        elif audience_mode == "contacts_except":
            invalid_ids = selected_ids - mutual_contact_ids

            if invalid_ids:
                raise InvalidStatusAudienceError(
                    "Excluded users must be mutual contacts."
                )

            audience_ids = mutual_contact_ids - selected_ids

        elif audience_mode == "only_share_with":
            invalid_ids = selected_ids - mutual_contact_ids

            if invalid_ids:
                raise InvalidStatusAudienceError(
                    "Selected users must be mutual contacts."
                )

            if not selected_ids:
                raise InvalidStatusAudienceError(
                    "Select at least one mutual contact."
                )

            audience_ids = selected_ids

        else:
            raise InvalidStatusAudienceError(
                "Invalid status audience mode."
            )

        now = datetime.now(UTC)

        status_update = await StatusRepository.create(
            db,
            user_id=user_id,
            content=content,
            media_type=media_type,
            attachment_id=attachment_id,
            storage_key=storage_key,
            mime_type=mime_type,
            size_bytes=size_bytes,
            audience_mode=audience_mode,
            expires_at=now + timedelta(hours=24),
        )

        await StatusRepository.create_audience(
            db,
            status_id=status_update.id,
            user_ids=list(audience_ids),
        )

        return status_update

    @staticmethod
    async def get_my_statuses(
        db: AsyncSession,
        *,
        user_id: uuid.UUID,
    ) -> list[StatusUpdateResponse]:
        now = datetime.now(UTC)

        statuses = await StatusRepository.get_own_active(
            db,
            user_id=user_id,
            now=now,
        )

        status_ids = [
            status_update.id
            for status_update in statuses
        ]

        reaction_rows = (
            await StatusReactionRepository.get_reactions_for_statuses(
                db,
                status_ids=status_ids,
            )
        )

        reactions_by_status: dict[
            uuid.UUID,
            list[tuple],
        ] = {}

        for reaction, reactor in reaction_rows:
            reactions_by_status.setdefault(
                reaction.status_id,
                [],
            ).append((reaction, reactor))

        responses = []

        for status_update in statuses:
            response = await StatusService.build_status_response(
                db,
                status_update=status_update,
                requester_id=user_id,
                reaction_rows=reactions_by_status.get(
                    status_update.id,
                    [],
                ),
            )
            responses.append(response)

        return responses

    @staticmethod
    async def get_statuses_for_me(
        db: AsyncSession,
        *,
        viewer_id: uuid.UUID,
    ) -> list[StatusUpdateResponse]:
        now = datetime.now(UTC)

        visible_statuses = await StatusRepository.get_visible_to_user(
            db,
            viewer_id=viewer_id,
            now=now,
        )

        author_ids = list({
            status_update.user_id
            for status_update in visible_statuses
        })

        eligible_author_ids = (
            await ContactRepository.get_mutual_contact_owner_ids(
                db,
                contact_user_id=viewer_id,
                owner_ids=author_ids,
            )
        )

        authorized_statuses = [
            status_update
            for status_update in visible_statuses
            if status_update.user_id in eligible_author_ids
        ]

        status_ids = [
            status_update.id
            for status_update in authorized_statuses
        ]

        reaction_rows = (
            await StatusReactionRepository.get_reactions_for_statuses(
                db,
                status_ids=status_ids,
            )
        )

        reactions_by_status: dict[
            uuid.UUID,
            list[tuple],
        ] = {}

        for reaction, reactor in reaction_rows:
            reactions_by_status.setdefault(
                reaction.status_id,
                [],
            ).append((reaction, reactor))

        responses = []

        for status_update in authorized_statuses:
            response = await StatusService.build_status_response(
                db,
                status_update=status_update,
                requester_id=viewer_id,
                reaction_rows=reactions_by_status.get(
                    status_update.id,
                    [],
                ),
            )
            responses.append(response)

        return responses

    @staticmethod
    async def build_status_response(
        db: AsyncSession,
        *,
        status_update: StatusUpdate,
        requester_id: uuid.UUID,
        reaction_rows: list[tuple] | None = None,
    ) -> StatusUpdateResponse:
        response = StatusUpdateResponse.model_validate(status_update)

        if reaction_rows is None:
            reaction_rows = (
                await StatusReactionRepository.get_status_reactions(
                    db,
                    status_id=status_update.id,
                )
            )

        my_reaction = None
        owner_reactions = []

        for reaction, reactor in reaction_rows:
            reaction_response = StatusReactionResponse(
                id=reaction.id,
                status_id=reaction.status_id,
                user_id=reaction.user_id,
                emoji=reaction.emoji,
                username=reactor.username,
                display_name=reactor.display_name,
                created_at=reaction.created_at,
                updated_at=reaction.updated_at,
            )

            if status_update.user_id == requester_id:
                owner_reactions.append(reaction_response)

            elif reaction.user_id == requester_id:
                my_reaction = reaction_response

        response = response.model_copy(
            update={
                "my_reaction": my_reaction,
                "reactions": owner_reactions,
            }
        )

        if status_update.media_type in {"image", "video"}:
            download_url = await StorageService.create_signed_download_url(
                bucket=settings.SUPABASE_STORAGE_BUCKET,
                storage_key=status_update.storage_key,
            )

            response = response.model_copy(
                update={"download_url": download_url}
            )

        return response
    
    @staticmethod
    async def record_status_view(
        db: AsyncSession,
        *,
        status_id: uuid.UUID,
        viewer_id: uuid.UUID,
    ) -> None:
        now = datetime.now(UTC)

        status_update = await StatusRepository.get_visible_status_by_id(
            db,
            status_id=status_id,
            viewer_id=viewer_id,
            now=now,
        )

        if status_update is None:
            raise ValueError("Status not found.")

        mutual_contact_ids = set(
            await ContactRepository.get_mutual_contact_ids(
                db,
                viewer_id,
            )
        )

        if status_update.user_id not in mutual_contact_ids:
            raise ValueError("Status not found.")

        await StatusRepository.create_view(
            db,
            status_id=status_id,
            viewer_id=viewer_id,
        )

    @staticmethod
    async def get_status_viewers(
        db: AsyncSession,
        *,
        status_id: uuid.UUID,
        owner_id: uuid.UUID,
    ) -> list[StatusViewResponse]:
        now = datetime.now(UTC)

        status_update = await StatusRepository.get_own_active_by_id(
            db,
            status_id=status_id,
            user_id=owner_id,
            now=now,
        )

        if status_update is None:
            raise ValueError("Status not found.")

        views = await StatusRepository.get_status_views(
            db,
            status_id=status_id,
        )

        return [
            StatusViewResponse(
                id=status_view.id,
                status_id=status_view.status_id,
                viewer_id=status_view.viewer_id,
                username=viewer.username,
                display_name=viewer.display_name,
                viewed_at=status_view.viewed_at,
            )
            for status_view, viewer in views
        ]
    
    @staticmethod
    async def delete_status(
        db: AsyncSession,
        *,
        status_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> None:
        """Soft-delete an active status owned by the user."""

        status_update = await StatusRepository.get_own_active_by_id(
            db,
            status_id=status_id,
            user_id=user_id,
            now=datetime.now(UTC),
        )

        if status_update is None:
            raise ValueError("Status not found.")

        await StatusRepository.soft_delete(
            db,
            status_update=status_update,
        )
        
    @staticmethod
    async def reply_to_status(
        db: AsyncSession,
        *,
        status_id: uuid.UUID,
        sender: User,
        content: str,
    ) -> tuple[Message, StatusReply, StatusUpdate, User]:

        # 1. Validate the message content.
        cleaned_content = content.strip()

        if not cleaned_content:
            raise ValueError("Reply content cannot be empty.")

        if len(cleaned_content) > 10000:
            raise ValueError("Reply content cannot exceed 10000 characters.")

        # 2. Retrieve the status if it is visible and still active.
        now = datetime.now(UTC)

        status_update = await StatusRepository.get_visible_status_by_id(
            db,
            status_id=status_id,
            viewer_id=sender.id,
            now=now,
        )

        if status_update is None:
            raise ValueError("Status not found.")

        # 3. Verify that the sender and status owner are mutual contacts.
        mutual_contact_ids = set(
            await ContactRepository.get_mutual_contact_ids(
                db,
                sender.id,
            )
        )

        if status_update.user_id not in mutual_contact_ids:
            raise ValueError("Status not found.")

        # 4. Find or create the direct conversation with the status owner.
        conversation, participants, _ = (
            await ConversationService.get_or_create_direct(
                db,
                sender,
                status_update.user_id,
            )
        )

        # 5. Retrieve the status author's User object.
        status_author = next(
            participant
            for participant in participants
            if participant.id == status_update.user_id
        )

        # 6. Send the reply as a normal NexText message.
        message = await MessageService.send_message(
            db,
            conversation_id=conversation.id,
            sender=sender,
            content=cleaned_content,
        )

        # 7. Associate the message with the original status.
        status_reply = await StatusReplyRepository.create(
            db,
            status_id=status_update.id,
            sender_id=sender.id,
            message_id=message.id,
        )

        return message, status_reply, status_update, status_author
    
    @staticmethod
    async def get_reactable_status(
        db: AsyncSession,
        *,
        status_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> StatusUpdate:
        status_update = await StatusRepository.get_visible_status_by_id(
            db,
            status_id=status_id,
            viewer_id=user_id,
            now=datetime.now(UTC),
        )

        if status_update is None:
            raise ValueError("Status not found.")

        mutual_contact_ids = set(
            await ContactRepository.get_mutual_contact_ids(db, user_id)
        )

        if status_update.user_id not in mutual_contact_ids:
            raise ValueError("Status not found.")

        return status_update
    
    
    @staticmethod
    async def react_to_status(
        db: AsyncSession,
        *,
        status_id: uuid.UUID,
        user: User,
        emoji: str,
    ) -> tuple[StatusReactionResponse, uuid.UUID]:
        status_update = await StatusService.get_reactable_status(
            db,
            status_id=status_id,
            user_id=user.id,
        )

        reaction = await StatusReactionRepository.upsert_reaction(
            db,
            status_id=status_id,
            user_id=user.id,
            emoji=emoji,
        )

        response = StatusReactionResponse(
            id=reaction.id,
            status_id=reaction.status_id,
            user_id=reaction.user_id,
            emoji=reaction.emoji,
            username=user.username,
            display_name=user.display_name,
            created_at=reaction.created_at,
            updated_at=reaction.updated_at,
        )

        return response, status_update.user_id


    @staticmethod
    async def remove_status_reaction(
        db: AsyncSession,
        *,
        status_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> uuid.UUID:
        status_update = await StatusService.get_reactable_status(
            db,
            status_id=status_id,
            user_id=user_id,
        )

        deleted = await StatusReactionRepository.delete_reaction(
            db,
            status_id=status_id,
            user_id=user_id,
        )

        if not deleted:
            raise ValueError("Reaction not found.")

        return status_update.user_id