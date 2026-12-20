
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.message import Message
from app.models.user import User
from app.repositories.broadcast_list_repository import (
    BroadcastListRepository,
)
from app.repositories.broadcast_message_repository import (
    BroadcastMessageRepository,
)
from app.repositories.broadcast_recipient_repository import (
    BroadcastRecipientRepository,
)
from app.schemas.message import MessageResponse
from app.services.broadcast_list_service import (
    BroadcastListNotFoundError,
)
from app.services.conversation_authorization_service import (
    ConversationAccessError,
)
from app.services.conversation_service import (
    BlockedUserError,
    ContactRequiredError,
    ConversationService,
)
from app.services.message_response_service import MessageResponseService
from app.services.message_service import (
    InvalidMessageError,
    MessageService,
)

MAX_BROADCAST_LENGTH = 10000


class EmptyBroadcastListError(Exception):
    pass


class BroadcastMessageService:
    @staticmethod
    async def send_broadcast(
        db: AsyncSession,
        *,
        owner: User,
        broadcast_list_id: uuid.UUID,
        content: str | None,
        attachment_ids: list[uuid.UUID] | None = None,
    ) -> dict:
        # 1. Validate the message before touching anything.
        cleaned_content = content.strip() if content else None
        attachment_ids = attachment_ids or []

        if not cleaned_content and not attachment_ids:
            raise InvalidMessageError(
                "A broadcast must contain text or at least one attachment."
            )

        if (
            cleaned_content
            and len(cleaned_content) > MAX_BROADCAST_LENGTH
        ):
            raise InvalidMessageError("Message is too long.")

        if len(attachment_ids) != len(set(attachment_ids)):
            raise InvalidMessageError(
                "Duplicate attachments are not allowed."
            )

        # 2. Only the owner can send to a list.
        broadcast_list = await BroadcastListRepository.get_owned(
            db,
            broadcast_list_id=broadcast_list_id,
            owner_id=owner.id,
        )

        if broadcast_list is None:
            raise BroadcastListNotFoundError(
                "Broadcast list not found."
            )

        # 3. Load the recipients.
        recipient_ids = (
            await BroadcastRecipientRepository.get_recipient_ids(
                db,
                broadcast_list_id=broadcast_list.id,
            )
        )

        if not recipient_ids:
            raise EmptyBroadcastListError(
                "Add at least one recipient before sending."
            )

        # 4. Deliver one ordinary direct message per recipient.
        # Each delivery runs in its own savepoint.
        deliveries: list[tuple[uuid.UUID, Message]] = []
        skipped_user_ids: list[uuid.UUID] = []

        for recipient_id in recipient_ids:
            try:
                async with db.begin_nested():
                    (
                        conversation,
                        _,
                        _,
                    ) = await ConversationService.get_or_create_direct(
                        db,
                        owner,
                        recipient_id,
                    )

                    message = await MessageService.send_message(
                        db,
                        conversation_id=conversation.id,
                        sender=owner,
                        content=cleaned_content,
                        attachment_ids=attachment_ids,
                    )

            except (
                ContactRequiredError,
                BlockedUserError,
                ConversationAccessError,
            ):
                # Not a contact any more, unavailable, or blocked.
                # The reason is deliberately not reported.
                skipped_user_ids.append(recipient_id)
                continue

            deliveries.append((recipient_id, message))

        # 5. Record the send, so history can group its copies.
        send_id = uuid.uuid4()

        await BroadcastMessageRepository.record_deliveries(
            db,
            broadcast_list_id=broadcast_list.id,
            send_id=send_id,
            deliveries=[
                (recipient_id, message.id)
                for recipient_id, message in deliveries
            ],
        )

        return {
            "send_id": send_id,
            "broadcast_list": broadcast_list,
            "deliveries": deliveries,
            "skipped_user_ids": skipped_user_ids,
        }

    
    @staticmethod
    async def get_broadcast_history(
        db: AsyncSession,
        *,
        owner: User,
        broadcast_list_id: uuid.UUID,
    ) -> list[dict]:
        # 1. Verify that this list belongs to the requesting user.
        broadcast_list = await BroadcastListRepository.get_owned(
            db,
            broadcast_list_id=broadcast_list_id,
            owner_id=owner.id,
        )

        if broadcast_list is None:
            raise BroadcastListNotFoundError(
                "Broadcast list not found."
            )

        # 2. Retrieve all individual deliveries.
        records = await BroadcastMessageRepository.get_history(
            db,
            broadcast_list_id=broadcast_list.id,
        )

        # 3. Group deliveries belonging to the same send.
        grouped_messages: dict[uuid.UUID, dict] = {}

        # Reuse signed URLs for attachments shared across broadcast sends.
        url_cache: dict[uuid.UUID, str] = {}

        for delivery, message in records:
            if delivery.send_id not in grouped_messages:
                # Build the normal message response.
                message_response = MessageResponse.model_validate(message)

                # Add temporary download URLs to ready attachments.
                message_response = (
                    await MessageResponseService.add_download_urls(
                        message_response,
                        message,
                        url_cache=url_cache,
                    )
                )

                grouped_messages[delivery.send_id] = {
                    "id": delivery.send_id,
                    "broadcast_list_id": broadcast_list.id,
                    "content": message.content,
                    "attachments": message_response.attachments,
                    "created_at": message.created_at,
                    "recipient_ids": [],
                }

            # Add this delivery's recipient to the grouped send.
            grouped_messages[delivery.send_id][
                "recipient_ids"
            ].append(delivery.recipient_id)

        # 4. Return newest broadcast sends first.
        return list(grouped_messages.values())
