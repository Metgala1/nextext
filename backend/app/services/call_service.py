import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.call_repository import CallRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.user_block_repository import UserBlockRepository
from app.repositories.user_repository import UserRepository
from app.services.conversation_authorization_service import (
    ConversationAccessError,
    ConversationAuthorizationService,
)


class CallError(Exception):
    """Base exception for call-related errors."""


class CallNotFoundError(CallError):
    """The conversation is unavailable to the caller."""


class CallNotAllowedError(CallError):
    """The requested call is not allowed."""


class CallUserUnavailableError(CallError):
    """The caller or recipient has an inactive account."""
    
class CallAlreadyActiveError(CallError):
    """A participant is already involved in an active call."""


class CallService:

    @staticmethod
    async def create_call(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        caller_id: uuid.UUID,
        call_type: str,
    ):
        # 1. Confirm the caller is still an active member.
        try:
            await ConversationAuthorizationService.require_active_membership(
                db,
                conversation_id=conversation_id,
                user_id=caller_id,
            )
        except ConversationAccessError as exc:
            raise CallNotFoundError(
                "Conversation not found."
            ) from exc

        # 2. Retrieve the conversation itself.
        conversation = await ConversationRepository.get_by_id(
            db,
            conversation_id,
        )

        if conversation is None:
            raise CallNotFoundError("Conversation not found.")

        # 3. This first implementation supports direct calls only.
        if conversation.type != "direct":
            raise CallNotAllowedError(
                "Calls are only available in direct conversations."
            )

        # 4. Identify the other participant.
        if caller_id == conversation.user_low_id:
            recipient_id = conversation.user_high_id
        elif caller_id == conversation.user_high_id:
            recipient_id = conversation.user_low_id
        else:
            raise CallNotFoundError("Conversation not found.")

        # 5. Confirm the recipient is also an active member.
        try:
            await ConversationAuthorizationService.require_active_membership(
                db,
                conversation_id=conversation_id,
                user_id=recipient_id,
            )
        except ConversationAccessError as exc:
            raise CallNotFoundError(
                "Conversation not found."
            ) from exc

        # 6. Both accounts must be active.
        caller = await UserRepository.get_by_id(db, caller_id)
        recipient = await UserRepository.get_by_id(db, recipient_id)

        if (
            caller is None
            or recipient is None
            or not caller.is_active
            or not recipient.is_active
        ):
            raise CallUserUnavailableError(
                "A participant's account is unavailable."
            )

        # 7. A block in either direction prevents the call.
        is_blocked = await UserBlockRepository.exists_between_users(
            db,
            caller_id,
            recipient_id,
        )

        if is_blocked:
            raise CallNotAllowedError(
                "This conversation is unavailable."
            )
        
        # 8. Lock both users before checking for active calls.
        locked_users = await UserRepository.get_many_by_ids_for_update(
            db,
            [caller_id, recipient_id],
        )

        if len(locked_users) != 2:
            raise CallUserUnavailableError(
                "A participant's account is unavailable."
            )

        # 9. Prevent either participant from joining another active call.
        has_active_call = await CallRepository.has_active_call(
            db,
            [caller_id, recipient_id],
        )

        if has_active_call:
            raise CallAlreadyActiveError(
                "One of the participants is already in an active call."
            )

        # 10. All checks passed. Create the call.
        call = await CallRepository.create(
            db,
            conversation_id=conversation_id,
            initiator_id=caller_id,
            recipient_id=recipient_id,
            call_type=call_type,
        )

        return call, recipient_id