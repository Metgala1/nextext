
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.message import Message
from app.models.user import User
from app.repositories.message_repository import MessageRepository
from app.schemas.message import MessageHistoryResponse
from app.services.conversation_service import ConversationService
from app.utils.message_cursor import (
    MessageCursor,
    decode_cursor,
    encode_cursor,
)


class ConversationAccessError(Exception):
    pass


class InvalidMessageError(Exception):
    pass

class MessageNotFoundError(Exception):
    pass


class MessageOwnershipError(Exception):
    pass

class MessageService:

    @staticmethod
    async def send_message(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        sender: User,
        content: str | None,
        reply_to_message_id: uuid.UUID | None = None,
    ) -> Message:

        # 1. Confirm that the sender is an active conversation member.
        conversation = await ConversationService.get_user_conversation(
            db,
            conversation_id,
            sender.id,
        )

        if conversation is None:
            raise ConversationAccessError("Conversation not found.")

        # 2. Validate the message content.
        if content is None or not content.strip():
            raise InvalidMessageError(
                "Message content cannot be empty."
            )

        # 3. Validate the original message if this is a reply.
        if reply_to_message_id is not None:
            original_message = await MessageRepository.get_by_id(
                db,
                reply_to_message_id,
            )

            if (
                original_message is None
                or original_message.conversation_id != conversation_id
                or original_message.deleted_at is not None
            ):
                raise MessageNotFoundError("Reply target not found.")

        # 4. Save the message.
        message = await MessageRepository.create(
            db,
            conversation_id=conversation_id,
            sender_id=sender.id,
            content=content.strip(),
            reply_to_message_id=reply_to_message_id,
        )

        message_with_reply = await MessageRepository.get_with_reply(
            db,
            message.id,
        )

        if message_with_reply is None:
            raise RuntimeError("Created message could not be retrieved.")

        return message_with_reply
   
    @staticmethod
    async def update_message(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        message_id: uuid.UUID,
        sender: User,
        content: str,
    ) -> Message:

        # 1. Retrieve the message.
        message = await MessageRepository.get_by_id(
            db,
            message_id,
        )

        if message is None:
            raise MessageNotFoundError("Message not found.")

        # 2. Verify that the message belongs to this conversation.
        if message.conversation_id != conversation_id:
            raise MessageNotFoundError("Message not found.")

        # 3. Confirm active conversation membership.
        conversation = await ConversationService.get_user_conversation(
            db,
            message.conversation_id,
            sender.id,
        )

        if conversation is None:
            raise ConversationAccessError("Conversation not found.")

        # 4. Reject deleted messages.
        if message.deleted_at is not None:
            raise MessageNotFoundError("Message not found.")

        # 5. Only the original sender can edit.
        if message.sender_id != sender.id:
            raise MessageOwnershipError(
                "You can only edit your own messages."
            )

        # 6. Validate replacement content.
        if not content.strip():
            raise InvalidMessageError(
                "Message content cannot be empty."
            )

        # 7. Persist the update.
        return await MessageRepository.update_content(
            db,
            message=message,
            content=content.strip(),
        )


    @staticmethod
    async def delete_message(
        db,
        *,
        conversation_id: uuid.UUID,
        message_id: uuid.UUID,
        sender: User
    ) -> Message:
         # 1. Retrieve the message.
        message = await MessageRepository.get_by_id(
            db,
            message_id
        )
        
        if message is None:
            raise MessageNotFoundError(
                "Message not found"
            )
        # 2. Verify that it belongs to the requested conversation.
        if message.conversation_id != conversation_id:
            raise MessageNotFoundError(
                "Message not found"
            )
        # 3. Confirm active conversation membership.
        conversation = await ConversationService.get_user_conversation(
            db,
            conversation_id,
            sender.id
        )
        
        if conversation is None:
            raise ConversationAccessError("Conversation not found.")
        
        #4. Reject message that have already been deleted.
        if message.deleted_at is not None:
            raise MessageNotFoundError("Message not found")
        
        #5. Only the original sender can delete the message
        if message.sender_id != sender.id:
            raise MessageOwnershipError(
                "You can only delete your own messages."
            )
        
        #6. Perform soft deletion 
        return await MessageRepository.soft_delete(
            db,
            message=message
        )
    
    @staticmethod
    async def get_message_history(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        sender: User,
        limit: int = 50,
        cursor: str | None = None,
    ) -> MessageHistoryResponse:
        conversation = await ConversationService.get_user_conversation(
            db,
            conversation_id,
            sender.id,
        )

        if conversation is None:
            raise ConversationAccessError("Conversation not found.")

        decoded_cursor = None

        if cursor is not None:
            try:
                decoded_cursor = decode_cursor(cursor)
            except ValueError as error:
                raise InvalidMessageError(
                    "Invalid message cursor."
                ) from error

        messages = await MessageRepository.get_history(
            db,
            conversation_id=conversation_id,
            limit=limit,
            cursor=decoded_cursor,
        )

        has_more = len(messages) > limit

        # Remove the extra message used to determine whether another page exists.
        messages = messages[:limit]

        # The repository retrieves newest-first.
        # The API returns oldest-first within each page.
        messages.reverse()

        next_cursor = None

        if has_more and messages:
            oldest_message = messages[0]

            next_cursor = encode_cursor(
                MessageCursor(
                    created_at=oldest_message.created_at,
                    id=oldest_message.id,
                )
            )

        return MessageHistoryResponse(
            messages=messages,
            next_cursor=next_cursor,
            has_more=has_more,
        )
