
import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.call import Call
from app.models.call_participant import CallParticipant
from app.repositories.call_repository import CallRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.user_repository import UserRepository
from app.services.call_service import (
    CallAlreadyActiveError,
    CallNotAllowedError,
    CallNotFoundError,
    CallStateError,
    CallUserUnavailableError,
)
from app.services.conversation_authorization_service import (
    ConversationAccessError,
    ConversationAuthorizationService,
)


class GroupCallService:

    @staticmethod
    async def create_group_call(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        caller_id: uuid.UUID,
        call_type: str,
    ) -> tuple[Call, list[uuid.UUID]]:

        # 1. Verify that the caller belongs to the conversation.
        try:
            await ConversationAuthorizationService.require_active_membership(
                db,
                conversation_id=conversation_id,
                user_id=caller_id,
            )
        except ConversationAccessError as exc:
            raise CallNotFoundError("Conversation not found.") from exc

        # 2. Lock the conversation to prevent simultaneous group calls.
        conversation = await ConversationRepository.get_by_id_for_update(
            db,
            conversation_id,
        )

        if conversation is None:
            raise CallNotFoundError("Conversation not found.")

        if conversation.type != "group":
            raise CallNotAllowedError(
                "Group calls require a group conversation."
            )

        # 3. Only one active group call is allowed per conversation.
        existing_call = await CallRepository.get_active_call_for_conversation(
            db,
            conversation_id,
        )

        if existing_call is not None:
            raise CallAlreadyActiveError(
                "This group already has an active call."
            )

        # 4. Retrieve the current active group members.
        member_ids = await ConversationRepository.get_active_member_ids(
            db,
            conversation_id,
        )

        if caller_id not in member_ids:
            raise CallNotFoundError("Conversation not found.")

        # 5. Lock all group members in deterministic UUID order.
        users = await UserRepository.get_many_by_ids_for_update(
            db,
            member_ids,
        )

        users_by_id = {
            user.id: user
            for user in users
        }

        caller = users_by_id.get(caller_id)

        if caller is None or not caller.is_active:
            raise CallUserUnavailableError(
                "Your account is unavailable for calls."
            )

        # 6. Identify inactive accounts.
        unavailable_user_ids = [
            user_id
            for user_id in member_ids
            if user_id != caller_id
            and (
                user_id not in users_by_id
                or not users_by_id[user_id].is_active
            )
        ]

        active_member_ids = [
            user_id
            for user_id in member_ids
            if user_id in users_by_id
            and users_by_id[user_id].is_active
        ]

        # 7. Identify members already participating in another call.
        busy_user_ids = await CallRepository.get_users_with_active_calls(
            db,
            active_member_ids,
        )

        if caller_id in busy_user_ids:
            raise CallAlreadyActiveError(
                "You are already participating in another call."
            )

        unavailable_user_ids.extend(
            user_id
            for user_id in busy_user_ids
            if user_id != caller_id
            and user_id not in unavailable_user_ids
        )

        # 8. Invite only available members.
        invited_user_ids = [
            user_id
            for user_id in active_member_ids
            if user_id != caller_id
            and user_id not in busy_user_ids
        ]

        call = await CallRepository.create_group_call(
            db,
            conversation_id=conversation_id,
            initiator_id=caller_id,
            invited_user_ids=invited_user_ids,
            call_type=call_type,
        )

        return call, unavailable_user_ids

    @staticmethod
    async def join_group_call(
        db: AsyncSession,
        *,
        call_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> tuple[Call, CallParticipant]:

        # 1. Find the call so we know which conversation to authorize.
        call = await CallRepository.get_by_id(db, call_id)

        if call is None:
            raise CallNotFoundError("Call not found.")

        conversation_id = call.conversation_id

        # 2. Verify that the user is an active conversation member.
        try:
            await ConversationAuthorizationService.require_active_membership(
                db,
                conversation_id=conversation_id,
                user_id=user_id,
            )
        except ConversationAccessError as exc:
            raise CallNotFoundError("Call not found.") from exc

        # 3. Lock the conversation to serialize group-call operations.
        conversation = await ConversationRepository.get_by_id_for_update(
            db,
            conversation_id,
        )

        if conversation is None:
            raise CallNotFoundError("Call not found.")

        if conversation.type != "group":
            raise CallNotAllowedError(
                "This is not a group call."
            )

        # 4. Lock the call and verify that it is still ongoing.
        call = await CallRepository.get_by_id_for_update(
            db,
            call_id,
        )

        if (
            call is None
            or call.conversation_id != conversation_id
        ):
            raise CallNotFoundError("Call not found.")

        if call.status != "ongoing":
            raise CallStateError(
                "This call is no longer active."
            )

        # 5. Lock the joining user's account.
        users = await UserRepository.get_many_by_ids_for_update(
            db,
            [user_id],
        )

        if not users or not users[0].is_active:
            raise CallUserUnavailableError(
                "Your account is unavailable for calls."
            )

        # 6. Check whether the user is participating in another call.
        busy_user_ids = await CallRepository.get_users_with_active_calls(
            db,
            [user_id],
            exclude_call_id=call_id,
        )

        if user_id in busy_user_ids:
            raise CallUserUnavailableError(
                "You are already participating in another call."
            )

        # 7. Lock this call's participant records.
        participants = await CallRepository.get_participants_for_update(
            db,
            call_id,
        )

        participant = next(
            (
                item
                for item in participants
                if item.user_id == user_id
            ),
            None,
        )

        now = datetime.now(UTC)

        # 8. Create a participant record if the member was never invited.
        if participant is None:
            participant = await CallRepository.create_participant(
                db,
                call_id=call_id,
                user_id=user_id,
                status="joined",
                joined_at=now,
            )

        # 9. Reactivate an existing participant record.
        elif participant.status != "joined":
            participant.status = "joined"
            participant.joined_at = now
            participant.left_at = None

            await db.flush()

        return call, participant
    
    @staticmethod
    async def leave_group_call(
        db: AsyncSession,
        *,
        call_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> tuple[Call, CallParticipant, bool]:

        # 1. Find the call so we know which conversation to authorize.
        call = await CallRepository.get_by_id(db, call_id)

        if call is None:
            raise CallNotFoundError("Call not found.")

        conversation_id = call.conversation_id

        # 2. Verify that the user belongs to the conversation.
        try:
            await ConversationAuthorizationService.require_active_membership(
                db,
                conversation_id=conversation_id,
                user_id=user_id,
            )
        except ConversationAccessError as exc:
            raise CallNotFoundError("Call not found.") from exc

        # 3. Lock the conversation to serialize group-call operations.
        conversation = await ConversationRepository.get_by_id_for_update(
            db,
            conversation_id,
        )

        if conversation is None:
            raise CallNotFoundError("Call not found.")

        if conversation.type != "group":
            raise CallNotAllowedError(
                "This is not a group call."
            )

        # 4. Lock the call and verify that it is still ongoing.
        call = await CallRepository.get_by_id_for_update(
            db,
            call_id,
        )

        if (
            call is None
            or call.conversation_id != conversation_id
        ):
            raise CallNotFoundError("Call not found.")

        if call.status != "ongoing":
            raise CallStateError(
                "This call is no longer active."
            )

        # 5. Lock all participants in deterministic order.
        participants = await CallRepository.get_participants_for_update(
            db,
            call_id,
        )

        participant = next(
            (
                item
                for item in participants
                if item.user_id == user_id
            ),
            None,
        )

        if participant is None or participant.status != "joined":
            raise CallStateError(
                "You are not currently participating in this call."
            )

        # 6. Mark this participant as having left.
        now = datetime.now(UTC)

        participant.status = "left"
        participant.left_at = now

        # 7. Check whether anyone else remains in the call.
        remaining_participants = [
            item
            for item in participants
            if item.status == "joined"
        ]

        call_ended = not remaining_participants

        # 8. End the call only when the last participant leaves.
        if call_ended:
            call.status = "ended"
            call.ended_at = now

        await db.flush()

        return call, participant, call_ended
    
    @staticmethod
    async def decline_group_call(
        db: AsyncSession,
        *,
        call_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> tuple[Call, CallParticipant]:

        # 1. Find the call so we know which conversation to authorize.
        call = await CallRepository.get_by_id(db, call_id)

        if call is None:
            raise CallNotFoundError("Call not found.")

        conversation_id = call.conversation_id

        # 2. Verify that the user is an active conversation member.
        try:
            await ConversationAuthorizationService.require_active_membership(
                db,
                conversation_id=conversation_id,
                user_id=user_id,
            )
        except ConversationAccessError as exc:
            raise CallNotFoundError("Call not found.") from exc

        # 3. Lock the conversation to serialize group-call operations.
        conversation = await ConversationRepository.get_by_id_for_update(
            db,
            conversation_id,
        )

        if conversation is None:
            raise CallNotFoundError("Call not found.")

        if conversation.type != "group":
            raise CallNotAllowedError("This is not a group call.")

        # 4. Lock the call and verify that it is still ongoing.
        call = await CallRepository.get_by_id_for_update(db, call_id)

        if call is None or call.conversation_id != conversation_id:
            raise CallNotFoundError("Call not found.")

        if call.status != "ongoing":
            raise CallStateError("This call is no longer active.")

        # 5. Lock participant records and find this user's invitation.
        participants = await CallRepository.get_participants_for_update(
            db,
            call_id,
        )

        participant = next(
            (item for item in participants if item.user_id == user_id),
            None,
        )

        if participant is None or participant.status != "ringing":
            raise CallStateError(
                "You do not have a pending invitation to decline."
            )

        # 6. Decline only this user's invitation.
        participant.status = "declined"

        await db.flush()

        return call, participant
    
    
    
    @staticmethod
    async def expire_group_invites(
        db: AsyncSession,
        *,
        timeout_seconds: int = 30,
        batch_size: int = 50,
    ) -> list[CallParticipant]:
        # 1. Retrieve expired invitations.
        participants = await CallRepository.get_expired_group_invites(
            db,
            timeout_seconds=timeout_seconds,
            batch_size=batch_size,
        )

        # 2. Mark each expired invitation as missed.
        for participant in participants:
            participant.status = "missed"

        # 3. Flush changes without committing the transaction.
        if participants:
            await db.flush()

        return participants
    
    
    @staticmethod
    async def get_active_group_call(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> Call | None:
        """Return the ongoing group call visible to an active member."""

        # 1. Verify that the requester is an active conversation member.
        try:
            await ConversationAuthorizationService.require_active_membership(
                db,
                conversation_id=conversation_id,
                user_id=user_id,
            )
        except ConversationAccessError as exc:
            raise CallNotFoundError(
                "Conversation not found."
            ) from exc

        # 2. Verify that the conversation exists and is a group.
        conversation = await ConversationRepository.get_by_id(
            db,
            conversation_id,
        )

        if conversation is None:
            raise CallNotFoundError("Conversation not found.")

        if conversation.type != "group":
            raise CallNotAllowedError(
                "Active group calls require a group conversation."
            )

        # 3. Find the ongoing call, if one exists.
        return await CallRepository.get_active_call_for_conversation(
            db,
            conversation_id,
        )


    
    @staticmethod
    async def authorize_livekit_access(
        db: AsyncSession,
        *,
        call_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> Call:
        # 1. Find the call.
        call = await CallRepository.get_by_id(db, call_id)

        if call is None:
            raise CallNotFoundError("Call not found.")

        # 2. Verify active conversation membership.
        try:
            await ConversationAuthorizationService.require_active_membership(
                db,
                conversation_id=call.conversation_id,
                user_id=user_id,
            )
        except ConversationAccessError as exc:
            raise CallNotFoundError("Call not found.") from exc

        # 3. Verify the conversation is a group.
        conversation = await ConversationRepository.get_by_id(
            db,
            call.conversation_id,
        )

        if conversation is None:
            raise CallNotFoundError("Call not found.")

        if conversation.type != "group":
            raise CallNotAllowedError(
                "LiveKit access requires a group call."
            )

        # 4. Verify that the call is still ongoing.
        if call.status != "ongoing":
            raise CallStateError(
                "This call is no longer active."
            )

        # 5. Verify that this user has joined the call.
        participants = await CallRepository.get_participants(
            db,
            call_id,
        )

        participant = next(
            (
                item
                for item in participants
                if item.user_id == user_id
            ),
            None,
        )

        if participant is None or participant.status != "joined":
            raise CallStateError(
                "You must join the call before connecting to LiveKit."
            )

        return call


