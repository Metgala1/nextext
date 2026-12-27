
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.message import Message
from app.models.message_reaction import MessageReaction
from app.models.message_receipt import MessageReceipt
from app.models.pinned_message import PinnedMessage
from app.models.starred_message import StarredMessage
from app.models.user import User
from app.repositories.conversation_member_repository import (
    ConversationMemberRepository,
)
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_attachment_repository import (
    MessageAttachmentRepository,
)
from app.repositories.message_reaction_repository import (
    MessageReactionRepository,
)
from app.repositories.message_receipt_repository import (
    MessageReceiptRepository,
)
from app.repositories.message_repository import MessageRepository
from app.repositories.pinned_message_repository import (
    PinnedMessageRepository,
    PinScope,
)
from app.repositories.starred_message_repository import (
    StarredMessageRepository,
)
from app.repositories.status_reply_repository import (
    StatusReplyRepository,
)
from app.repositories.user_block_repository import (
    UserBlockRepository,
)
from app.schemas.message import (
    MessageHistoryResponse,
    MessageReactionSummary,
    MessageResponse,
)
from app.services.conversation_authorization_service import (
    ConversationAccessError,
    ConversationAuthorizationService,
)
from app.services.conversation_service import BlockedUserError, ConversationService
from app.services.message_response_service import MessageResponseService
from app.utils.message_cursor import (
    MessageCursor,
    decode_cursor,
    encode_cursor,
)


class GroupCreationError(Exception):
    pass


class InvalidMessageError(Exception):
    pass

class MessageNotFoundError(Exception):
    pass


class MessageOwnershipError(Exception):
    pass

class PinPermissionError(Exception):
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
        attachment_ids: list[uuid.UUID] | None = None,
    ) -> Message:

        # 1. Retrieve the conversation.
        conversation = await ConversationRepository.get_by_id(
            db,
            conversation_id,
        )

        if conversation is None:
            raise ConversationAccessError("Conversation not found.")

        # 2. Apply access rules for each conversation type.
        if conversation.type == "direct":

            # Only the original participants can send messages.
            is_participant = sender.id in {
                conversation.user_low_id,
                conversation.user_high_id,
            }

            if not is_participant:
                raise ConversationAccessError(
                    "Conversation not found."
                )

            # Identify the other participant.
            other_user_id = (
                conversation.user_high_id
                if sender.id == conversation.user_low_id
                else conversation.user_low_id
            )

            # Check whether either participant has blocked the other.
            is_blocked = await UserBlockRepository.exists_between_users(
                db,
                sender.id,
                other_user_id,
            )

            if is_blocked:
                raise BlockedUserError(
                    "You cannot send messages because one of you has blocked the other."
                )

        elif conversation.type == "group":

            # Former group members cannot automatically rejoin.
            await ConversationAuthorizationService.require_active_membership(
                db,
                conversation_id=conversation_id,
                user_id=sender.id,
            )

        else:
            raise ConversationAccessError(
                "Conversation not found."
            )

        # 3. Validate message content and attachments.
        cleaned_content = content.strip() if content else None
        attachment_ids = attachment_ids or []

        if not cleaned_content and not attachment_ids:
            raise InvalidMessageError(
                "A message must contain text or at least one attachment."
            )

        if len(attachment_ids) != len(set(attachment_ids)):
            raise InvalidMessageError(
                "Duplicate attachments are not allowed."
            )

        # Verify attachment ownership and upload status.
        if attachment_ids:
            attachments = (
                await MessageAttachmentRepository.get_ready_owned_by_ids(
                    db,
                    attachment_ids=attachment_ids,
                    uploaded_by_user_id=sender.id,
                )
            )

            if len(attachments) != len(attachment_ids):
                raise InvalidMessageError(
                    "One or more attachments are unavailable."
                )

        # 4. Validate the original message if this is a reply.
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

        # 5. Restore both participants if this is a direct conversation.
        if conversation.type == "direct":
            await ConversationService.restore_direct_memberships(
                db,
                conversation,
            )

        # 6. Save the message.
        message = await MessageRepository.create(
            db,
            conversation_id=conversation_id,
            sender_id=sender.id,
            content=cleaned_content,
            reply_to_message_id=reply_to_message_id,
        )

        # 7. Link attachments to the message.
        if attachment_ids:
            await MessageAttachmentRepository.create_for_message(
                db,
                message_id=message.id,
                attachment_ids=attachment_ids,
            )

        # 8. Create delivery receipts for active recipients.
        active_member_ids = await ConversationRepository.get_active_member_ids(
            db=db,
            conversation_id=conversation_id,
        )

        recipient_ids = [
            member_id
            for member_id in active_member_ids
            if member_id != sender.id
        ]

        await MessageReceiptRepository.create_for_recipients(
            db,
            message_id=message.id,
            recipient_ids=recipient_ids,
        )

        # 9. Retrieve the message with its reply preview.
        message_with_reply = await MessageRepository.get_with_reply(
            db,
            message.id,
        )

        if message_with_reply is None:
            raise RuntimeError(
                "Created message could not be retrieved."
            )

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
        await MessageRepository.update_content(
            db,
            message=message,
            content=content.strip(),
        )

        updated_message = await MessageRepository.get_with_reply(
            db,
            message.id,
        )

        if updated_message is None:
            raise RuntimeError(
                "Updated message could not be retrieved."
            )

        return updated_message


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
        # 1. Verify that the user can access this conversation.
        conversation = await ConversationService.get_user_conversation(
            db,
            conversation_id,
            sender.id,
        )

        if conversation is None:
            raise ConversationAccessError("Conversation not found.")

        # 2. Retrieve this user's membership and clear timestamp.
        membership = await ConversationMemberRepository.get_membership(
            db,
            conversation_id,
            sender.id,
        )

        cleared_at = membership.cleared_at if membership else None

        # 3. Identify the recipient for direct conversations.
        recipient_user_id = None

        if conversation["type"] == "direct":
            recipient_user_id = next(
                (
                    participant["id"]
                    for participant in conversation["participants"]
                    if participant["id"] != sender.id
                ),
                None,
            )

        # 4. Decode the pagination cursor.
        decoded_cursor = None

        if cursor is not None:
            try:
                decoded_cursor = decode_cursor(cursor)
            except ValueError as error:
                raise InvalidMessageError(
                    "Invalid message cursor."
                ) from error

        # 5. Retrieve messages, applying this user's clear timestamp.
        messages = await MessageRepository.get_history(
            db,
            conversation_id=conversation_id,
            recipient_user_id=recipient_user_id,
            limit=limit,
            cleared_at=cleared_at,
            cursor=decoded_cursor,
        )

        has_more = len(messages) > limit

        # 6. Remove the extra message used for pagination.
        messages = messages[:limit]

        # The repository retrieves newest-first.
        # The API returns oldest-first within each page.
        messages.reverse()

        # 7. Collect message IDs.
        message_ids = [
            message.id
            for message, _, _ in messages
        ]

        # 8. Retrieve reactions for this page.
        reactions = await MessageReactionRepository.get_reactions_for_messages(
            db,
            message_ids=message_ids,
        )

        # 9. Group reactions by message.
        reactions_by_message: dict[
            uuid.UUID,
            list[MessageReactionSummary],
        ] = {
            message_id: []
            for message_id in message_ids
        }

        for reaction in reactions:
            reactions_by_message[reaction.message_id].append(
                MessageReactionSummary.model_validate(reaction)
            )

        # 10. Retrieve status replies for this page.
        status_replies = (
            await StatusReplyRepository.get_for_messages(
                db,
                message_ids=message_ids,
            )
        )

        # 11. Build response objects.
        response_messages = []

        for message, delivered_at, read_at in messages:
            response = MessageResponse.model_validate(message)

            response = response.model_copy(
                update={
                    "delivered_at": delivered_at,
                    "read_at": read_at,
                    "reactions": reactions_by_message[message.id],
                }
            )

            status_reply_data = status_replies.get(message.id)

            if status_reply_data is not None:
                response = (
                    await MessageResponseService.add_status_reply_preview(
                        response,
                        status_reply_data,
                    )
                )

            response_messages.append(response)

        # 12. Generate temporary download URLs for ready attachments.
        # Reuse URLs when the same attachment appears more than once.
        url_cache: dict[uuid.UUID, str] = {}

        for (message, _, _), response in zip(
            messages,
            response_messages,
            strict=True,
        ):
            await MessageResponseService.add_download_urls(
                response,
                message,
                url_cache=url_cache,
            )

        # 13. Generate the next pagination cursor.
        next_cursor = None

        if has_more and messages:
            oldest_message = messages[0][0]

            next_cursor = encode_cursor(
                MessageCursor(
                    created_at=oldest_message.created_at,
                    id=oldest_message.id,
                )
            )

        return MessageHistoryResponse(
            messages=response_messages,
            next_cursor=next_cursor,
            has_more=has_more,
        )

   
    @staticmethod
    async def forward_message(
        db: AsyncSession,
        *,
        source_conversation_id: uuid.UUID,
        message_id: uuid.UUID,
        sender: User,
        destination_user_id: uuid.UUID,
    ) -> Message:

        # 1. Verify that the sender can access the source conversation.
        source_conversation = (
            await ConversationService.get_user_conversation(
                db,
                source_conversation_id,
                sender.id,
            )
        )

        if source_conversation is None:
            raise ConversationAccessError(
                "Source conversation not found."
            )

        # 2. Retrieve the original message.
        original_message = await MessageRepository.get_with_reply(
            db,
            message_id,
        )

        if (
            original_message is None
            or original_message.conversation_id != source_conversation_id
            or original_message.deleted_at is not None
        ):
            raise MessageNotFoundError("Message not found.")

        # 3. Ensure the original message has forwardable content.
        if (
            not original_message.content
            and not original_message.attachments
        ):
            raise InvalidMessageError(
                "This message cannot be forwarded."
            )

        # 4. Find or create the destination direct conversation.
        destination_conversation, _, _ = (
            await ConversationService.get_or_create_direct(
                db,
                sender,
                destination_user_id,
            )
        )

        # 5. Restore both participants' memberships.
        await ConversationService.restore_direct_memberships(
            db,
            destination_conversation,
        )

        # 6. Create an independent copy of the original message.
        forwarded_message = await MessageRepository.create(
            db,
            conversation_id=destination_conversation.id,
            sender_id=sender.id,
            content=original_message.content,
            is_forwarded=True,
        )
        
        attachment_ids = [
            link.attachment_id
            for link in original_message.attachments
        ]
        
        if attachment_ids:
            ready_attachments = (
                await MessageAttachmentRepository.get_ready_by_ids(
                    db,
                    attachment_ids=attachment_ids,
                )
            )

            if len(ready_attachments) != len(attachment_ids):
                raise InvalidMessageError(
                    "One or more attachments are unavailable."
                )

        if attachment_ids:
            await MessageAttachmentRepository.create_for_message(
                db,
                message_id=forwarded_message.id,
                attachment_ids=attachment_ids,
            )

        # 7. Retrieve active destination conversation members.
        active_member_ids = (
            await ConversationRepository.get_active_member_ids(
                db,
                destination_conversation.id,
            )
        )

        # 8. Exclude the sender from the receipt recipients.
        recipient_ids = [
            member_id
            for member_id in active_member_ids
            if member_id != sender.id
        ]

        # 9. Create delivery receipts for the recipients.
        await MessageReceiptRepository.create_for_recipients(
            db,
            message_id=forwarded_message.id,
            recipient_ids=recipient_ids,
        )

        # 10. Retrieve and return the saved message.
        result = await MessageRepository.get_with_reply(
            db,
            forwarded_message.id,
        )

        if result is None:
            raise RuntimeError(
                "Forwarded message could not be retrieved."
            )

        return result

    
    @staticmethod
    async def star_message(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        message_id: uuid.UUID,
        user: User
    ) -> tuple[StarredMessage, Message]:
        
        #1. Retriev the message.
        message = await MessageRepository.get_with_reply(
            db,
            message_id,
        )
        
        if (
            message is None
            or message.conversation_id != conversation_id
            or message.deleted_at is not None
        ):
            raise MessageNotFoundError(
                "Message not found"
            )
        #2. Verify active conversation membership
        conversation = await ConversationRepository.get_user_conversation(
            db,
            conversation_id,
            user.id
        )
        
        if conversation is None:
            raise ConversationAccessError("Conversation not found.")
        
        starred_message =  await StarredMessageRepository.star_message(
            db,
            user_id=user.id,
            message_id=message_id
        )
        
        return starred_message, message
    
    @staticmethod
    async def unstar_message(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        message_id: uuid.UUID,
        user: User,
    ) -> bool:

        # 1. Retrieve the message.
        message = await MessageRepository.get_by_id(
            db,
            message_id,
        )

        if (
            message is None
            or message.conversation_id != conversation_id
            or message.deleted_at is not None
        ):
            raise MessageNotFoundError("Message not found.")

        # 2. Verify active conversation membership.
        conversation = await ConversationService.get_user_conversation(
            db,
            conversation_id,
            user.id,
        )

        if conversation is None:
            raise ConversationAccessError("Conversation not found.")

        # 3. Remove the user's star.
        return await StarredMessageRepository.unstar_message(
            db,
            user_id=user.id,
            message_id=message_id,
        )
        
    @staticmethod
    async def get_starred_messages(
        db: AsyncSession,
        *,
        user: User,
    ) -> list[tuple[StarredMessage, Message]]:

        return await StarredMessageRepository.get_starred_messages(
            db,
            user_id=user.id,
        )
    
    @staticmethod
    async def pin_message(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        message_id: uuid.UUID,
        sender: User,
        scope: PinScope,
    ) -> tuple[PinnedMessage, Message]:

        # 1. Confirm the user has active access to the conversation.
        conversation = await ConversationService.get_user_conversation(
            db,
            conversation_id,
            sender.id,
        )

        if conversation is None:
            raise ConversationAccessError("Conversation not found.")

        # 2. Retrieve the membership record to check the user's role.
        membership = await ConversationMemberRepository.get_membership(
            db,
            conversation_id,
            sender.id,
        )

        if membership is None or membership.left_at is not None:
            raise ConversationAccessError("Conversation not found.")

        # 3. Retrieve the message.
        message = await MessageRepository.get_with_reply(
            db,
            message_id,
        )

        if (
            message is None
            or message.conversation_id != conversation_id
            or message.deleted_at is not None
        ):
            raise MessageNotFoundError("Message not found.")

        # 4. Apply conversation-specific pin permissions.
        if conversation["type"] == "direct":

            if scope != "personal":
                raise InvalidMessageError(
                    "Direct conversations only support personal pins."
                )

        elif conversation["type"] == "group":

            if scope == "group" and membership.role != "admin":
                raise PinPermissionError(
                    "Only group admins can create shared pins."
                )

        else:
            raise ConversationAccessError("Conversation not found.")

        # 5. Determine the pin owner.
        user_id = sender.id if scope == "personal" else None

        # 6. Create or replace the pin.
        pinned_message = await PinnedMessageRepository.pin_message(
            db,
            conversation_id=conversation_id,
            message_id=message_id,
            scope=scope,
            user_id=user_id,
            pinned_by_user_id=sender.id,
        )

        return pinned_message, message
        
    @staticmethod
    async def get_pinned_messages(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        sender: User,
    ) -> list[tuple[PinnedMessage, Message]]:

        # 1. Verify active conversation membership.
        conversation = await ConversationService.get_user_conversation(
            db,
            conversation_id,
            sender.id,
        )

        if conversation is None:
            raise ConversationAccessError("Conversation not found.")

        # 2. Retrieve this user's membership and clear timestamp.
        membership = await ConversationMemberRepository.get_membership(
            db,
            conversation_id,
            sender.id,
        )

        cleared_at = membership.cleared_at if membership else None

        # 3. Retrieve only pins visible to this user, hiding pinned
        #    messages sent before or when they cleared the conversation.
        return await PinnedMessageRepository.get_visible_pins(
            db,
            conversation_id=conversation_id,
            user_id=sender.id,
            cleared_at=cleared_at,
        )
    
    @staticmethod
    async def unpin_message(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        sender: User,
        scope: PinScope,
    ) -> bool:

        # 1. Verify active conversation membership.
        conversation = await ConversationService.get_user_conversation(
            db,
            conversation_id,
            sender.id,
        )

        if conversation is None:
            raise ConversationAccessError("Conversation not found.")

        # 2. Retrieve the user's active membership.
        membership = await ConversationMemberRepository.get_membership(
            db,
            conversation_id,
            sender.id,
        )

        if membership is None or membership.left_at is not None:
            raise ConversationAccessError("Conversation not found.")

        # 3. Apply conversation-specific permissions.
        if conversation["type"] == "direct":

            if scope != "personal":
                raise InvalidMessageError(
                    "Direct conversations only support personal pins."
                )

        elif conversation["type"] == "group":

            if scope == "group" and membership.role != "admin":
                raise PinPermissionError(
                    "Only group admins can remove shared pins."
                )

        else:
            raise ConversationAccessError("Conversation not found.")

        # 4. Remove the pin from the requested scope.
        return await PinnedMessageRepository.unpin_message(
            db,
            conversation_id=conversation_id,
            scope=scope,
            user_id=sender.id if scope == "personal" else None,
        )

    @staticmethod
    async def mark_message_delivered(
        db: AsyncSession,
        *,
        message_id: uuid.UUID,
        user: User,
    ) -> MessageReceipt:
        # 1. Find the message.
        message = await MessageRepository.get_by_id(
            db,
            message_id,
        )

        if message is None:
            raise MessageNotFoundError("Message not found.")

        # 2. Verify the user can access the conversation.
        conversation = await ConversationService.get_user_conversation(
            db,
            message.conversation_id,
            user.id,
        )

        if conversation is None:
            raise ConversationAccessError(
                "Conversation not found."
            )

        # 3. Mark this user's receipt as delivered.
        receipt = await MessageReceiptRepository.mark_delivered(
            db,
            message_id=message_id,
            user_id=user.id,
        )

        if receipt is None:
            raise MessageNotFoundError(
                "Message receipt not found."
            )

        return receipt
    
    @staticmethod
    async def mark_message_read(
        db: AsyncSession,
        *,
        message_id: uuid.UUID,
        user: User,
    ) -> MessageReceipt:
        # 1. Find the message.
        message = await MessageRepository.get_by_id(
            db,
            message_id,
        )

        if message is None:
            raise MessageNotFoundError("Message not found.")

        # 2. Verify the user can access the conversation.
        conversation = await ConversationService.get_user_conversation(
            db,
            message.conversation_id,
            user.id,
        )

        if conversation is None:
            raise ConversationAccessError(
                "Conversation not found."
            )

        # 3. Mark this user's receipt as read.
        receipt = await MessageReceiptRepository.mark_read(
            db,
            message_id=message_id,
            user_id=user.id,
        )

        if receipt is None:
            raise MessageNotFoundError(
                "Message receipt not found."
            )

        # 4. A message must be delivered before it can be read.
        if receipt.delivered_at is None:
            raise InvalidMessageError(
                "Message must be delivered before it can be read."
            )

        # 5. Advance the conversation-level read position.
        membership = (
            await ConversationMemberRepository.advance_last_read_at(
                db,
                conversation_id=message.conversation_id,
                user_id=user.id,
                read_at=receipt.read_at,
            )
        )

        if membership is None:
            raise ConversationAccessError(
                "Active conversation membership not found."
            )

        return receipt
    
        
    @staticmethod
    async def toggle_message_reaction(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        message_id: uuid.UUID,
        user: User,
        emoji: str,
    ) -> tuple[Message, list[MessageReaction]]:

        # 1. Retrieve and lock the message.
        message = await MessageRepository.get_by_id_for_update(
            db,
            message_id,
        )

        # 2. Verify the message exists and is valid.
        if (
            message is None
            or message.conversation_id != conversation_id
            or message.deleted_at is not None
        ):
            raise MessageNotFoundError("Message not found.")

        # 3. Verify active conversation membership.
        conversation = await ConversationService.get_user_conversation(
            db,
            conversation_id,
            user.id,
        )

        if conversation is None:
            raise ConversationAccessError("Conversation not found.")

        # 4. Retrieve the user's existing reaction.
        existing_reaction = (
            await MessageReactionRepository.get_user_reaction(
                db,
                message_id=message_id,
                user_id=user.id,
            )
        )

        # 5. Create, remove, or update the reaction.
        if existing_reaction is None:
            await MessageReactionRepository.create_reaction(
                db,
                message_id=message_id,
                user_id=user.id,
                emoji=emoji,
            )

        elif existing_reaction.emoji == emoji:
            await MessageReactionRepository.delete_reaction(
                db,
                message_id=message_id,
                user_id=user.id,
            )

        else:
            await MessageReactionRepository.update_reaction(
                db,
                reaction=existing_reaction,
                emoji=emoji,
            )

        # 6. Retrieve the complete updated reaction list.
        reactions = await MessageReactionRepository.get_message_reactions(
            db,
            message_id=message_id,
        )

        return message, reactions

            