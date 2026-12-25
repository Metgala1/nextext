
import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.call import Call
from app.models.call_participant import CallParticipant
from app.repositories.call_repository import CallRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.user_block_repository import UserBlockRepository
from app.repositories.user_repository import UserRepository
from app.schemas.call import (
    CallHistoryParticipant,
    CallHistoryResponse,
    CallHistoryUser,
)
from app.services.conversation_authorization_service import (
    ConversationAccessError,
    ConversationAuthorizationService,
)


class CallError(Exception):
    """Base exception for call-related errors."""


class CallNotFoundError(CallError):
    """The conversation or call is unavailable."""


class CallNotAllowedError(CallError):
    """The requested call action is not allowed."""


class CallUserUnavailableError(CallError):
    """The caller or recipient has an inactive account."""


class CallAlreadyActiveError(CallError):
    """A participant is already involved in an active call."""


class CallStateError(CallError):
    """The call is not in a state that permits this action."""


class CallService:

    @staticmethod
    async def _get_call_context(
        db: AsyncSession,
        *,
        call_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> tuple[Call, list[CallParticipant], CallParticipant, CallParticipant]:
        """Retrieve and lock a call and its two participants."""

        call = await CallRepository.get_by_id_for_update(
            db,
            call_id,
        )

        if call is None:
            raise CallNotFoundError("Call not found.")

        participants = await CallRepository.get_participants_for_update(
            db,
            call_id,
        )

        own_participant = next(
            (
                participant
                for participant in participants
                if participant.user_id == user_id
            ),
            None,
        )

        if own_participant is None or len(participants) != 2:
            raise CallNotFoundError("Call not found.")

        other_participant = next(
            participant
            for participant in participants
            if participant.user_id != user_id
        )

        return call, participants, own_participant, other_participant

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

    @staticmethod
    async def accept_call(
        db: AsyncSession,
        *,
        call_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> tuple[Call, uuid.UUID]:
        call, _, own, other = await CallService._get_call_context(
            db,
            call_id=call_id,
            user_id=user_id,
        )

        if call.status != "ringing":
            raise CallStateError("This call is no longer ringing.")

        if call.initiator_id == user_id or own.status != "ringing":
            raise CallNotAllowedError(
                "Only the recipient can accept this call."
            )

        now = datetime.now(UTC)

        own.status = "joined"
        own.joined_at = now

        call.status = "ongoing"
        call.started_at = now

        return call, other.user_id

    @staticmethod
    async def reject_call(
        db: AsyncSession,
        *,
        call_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> tuple[Call, uuid.UUID]:
        call, participants, own, other = (
            await CallService._get_call_context(
                db,
                call_id=call_id,
                user_id=user_id,
            )
        )

        if call.status != "ringing":
            raise CallStateError("This call is no longer ringing.")

        if call.initiator_id == user_id or own.status != "ringing":
            raise CallNotAllowedError(
                "Only the recipient can reject this call."
            )

        now = datetime.now(UTC)

        own.status = "declined"

        for participant in participants:
            if participant.user_id == call.initiator_id:
                participant.status = "left"
                participant.left_at = now
                break

        call.status = "rejected"

        return call, other.user_id

    @staticmethod
    async def cancel_call(
        db: AsyncSession,
        *,
        call_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> tuple[Call, uuid.UUID]:
        call, _, own, other = await CallService._get_call_context(
            db,
            call_id=call_id,
            user_id=user_id,
        )

        if call.status != "ringing":
            raise CallStateError("Only a ringing call can be cancelled.")

        if call.initiator_id != user_id or own.status != "joined":
            raise CallNotAllowedError(
                "Only the caller can cancel this call."
            )

        own.status = "left"
        own.left_at = datetime.now(UTC)

        call.status = "cancelled"

        return call, other.user_id

    @staticmethod
    async def end_call(
        db: AsyncSession,
        *,
        call_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> tuple[Call, uuid.UUID]:
        call, participants, own, other = (
            await CallService._get_call_context(
                db,
                call_id=call_id,
                user_id=user_id,
            )
        )

        if call.status != "ongoing":
            raise CallStateError("Only an ongoing call can be ended.")

        if own.status != "joined":
            raise CallNotAllowedError(
                "Only a joined participant can end this call."
            )

        now = datetime.now(UTC)

        for participant in participants:
            if participant.status == "joined":
                participant.status = "left"
                participant.left_at = now

        call.status = "ended"
        call.ended_at = now

        return call, other.user_id
    
    
    @staticmethod
    async def authorize_signaling(
        db: AsyncSession,
        call_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> tuple[Call, uuid.UUID]:
        call = await CallRepository.get_by_id(db, call_id)

        if call is None:
            raise CallNotFoundError("Call not found.")

        participants = await CallRepository.get_participants(db, call_id)

        if len(participants) != 2:
            raise CallNotFoundError("Call not found.")

        own_participant = next(
            (participant for participant in participants
             if participant.user_id == user_id),
            None,
        )

        if own_participant is None:
            raise CallNotFoundError("Call not found.")

        if call.status != "ongoing":
            raise CallStateError("Call is not ongoing.")

        if any(participant.status != "joined" for participant in participants):
            raise CallStateError("Both participants must be joined.")

        other_participant = next(
            participant
            for participant in participants
            if participant.user_id != user_id
        )

        return call, other_participant.user_id
    
    @staticmethod
    async def expire_missed_calls(
        db: AsyncSession,
        *,
        timeout_seconds: int = 30,
        batch_size: int = 50,
    ) -> list[tuple[Call, list[uuid.UUID]]]:
        expired_calls = await CallRepository.get_expired_ringing_calls(
            db,
            timeout_seconds=timeout_seconds,
            batch_size=batch_size,
        )

        expired_results = []

        for call in expired_calls:
            participants = (
                await CallRepository.get_participants_for_update(
                    db,
                    call.id,
                )
            )

            if len(participants) != 2:
                continue

            caller = next(
                (
                    participant
                    for participant in participants
                    if participant.user_id == call.initiator_id
                ),
                None,
            )

            recipient = next(
                (
                    participant
                    for participant in participants
                    if participant.user_id != call.initiator_id
                ),
                None,
            )

            if (
                caller is None
                or recipient is None
                or caller.status != "joined"
                or caller.joined_at is None
                or recipient.status != "ringing"
            ):
                continue

            now = datetime.now(UTC)

            caller.status = "left"
            caller.left_at = now

            recipient.status = "missed"

            call.status = "missed"

            expired_results.append(
                (call, [recipient.user_id])
            )

        return expired_results
    
    
    @staticmethod
    async def get_call_history(
        db: AsyncSession,
        *,
        user_id: uuid.UUID,
        limit: int,
        offset: int,
    ) -> tuple[list[CallHistoryResponse], int]:
        """Retrieve a user's call history."""

        records, total = await CallRepository.get_user_call_history(
            db,
            user_id=user_id,
            limit=limit,
            offset=offset,
        )

        history = []

        for call, participant, conversation, other_records in records:
            other_participants = [
                CallHistoryParticipant(
                    id=user.id,
                    username=user.username,
                    display_name=user.display_name,
                    participant_status=other_participant.status,
                )
                for other_participant, user in other_records
            ]

            is_group_call = conversation.type == "group"

            other_participant = None

            if not is_group_call and other_participants:
                first_participant = other_participants[0]

                other_participant = CallHistoryUser(
                    id=first_participant.id,
                    username=first_participant.username,
                    display_name=first_participant.display_name,
                )

            history.append(
                CallHistoryResponse(
                    id=call.id,
                    conversation_id=call.conversation_id,
                    conversation_type=conversation.type,
                    conversation_title=conversation.title,
                    call_type=call.call_type,
                    status=call.status,
                    direction=(
                        None
                        if is_group_call
                        else (
                            "outgoing"
                            if call.initiator_id == user_id
                            else "incoming"
                        )
                    ),
                    participant_status=participant.status,
                    started_at=call.started_at,
                    ended_at=call.ended_at,
                    created_at=call.created_at,
                    other_participant=other_participant,
                    other_participants=(
                        other_participants if is_group_call else []
                    ),
                )
            )

        return history, total
