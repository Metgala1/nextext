
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.user import User
from app.repositories.contact_repository import ContactRepository
from app.repositories.conversation_member_repository import (
    ConversationMemberRepository,
)
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_receipt_repository import (
    MessageReceiptRepository,
)
from app.repositories.message_repository import MessageRepository
from app.repositories.user_block_repository import (
    UserBlockRepository,
)
from app.repositories.user_repository import UserRepository


class ContactRequiredError(Exception):
    pass


class ConversationCreationError(Exception):
    pass


class BlockedUserError(Exception):
    pass


class ConversationService:

    @staticmethod
    async def get_or_create_direct(
        db: AsyncSession,
        requester: User,
        contact_user_id: uuid.UUID,
    ) -> tuple[Conversation, list[User], bool]:

        # 1. Prevent users from starting conversations with themselves.
        if requester.id == contact_user_id:
            raise ContactRequiredError(
                "You cannot start a conversation with yourself."
            )

        # 2. Confirm the recipient is one of the requester's contacts.
        contact = await ContactRepository.get_by_owner_and_contact_user(
            db,
            requester.id,
            contact_user_id,
        )

        if contact is None:
            raise ContactRequiredError(
                "You must add this user as a contact before messaging them."
            )

        # 3. Retrieve recipient and verify account is active.
        contact_user = await UserRepository.get_by_id(
            db,
            contact_user_id,
        )

        if contact_user is None or not contact_user.is_active:
            raise ContactRequiredError(
                "This contact's account is unavailable."
            )

        # 4. Prevent conversations when either user has blocked the other.
        is_blocked = await UserBlockRepository.exists_between_users(
            db,
            requester.id,
            contact_user.id,
        )

        if is_blocked:
            raise BlockedUserError(
                "This conversation is unavailable."
            )

        # 5. Store the two UUIDs in consistent order.
        user_low_id, user_high_id = sorted(
            [requester.id, contact_user.id]
        )

        # 6. Find an existing direct conversation.
        existing = await ConversationRepository.get_direct_by_pair(
            db,
            user_low_id,
            user_high_id,
        )

        participants = [requester, contact_user]

        if existing is not None:
            # Restore only the requester's membership.
            await ConversationMemberRepository.restore_membership(
                db,
                existing.id,
                requester.id,
            )

            return existing, participants, False

        # 7. Create the conversation and both memberships atomically.
        try:
            async with db.begin_nested():
                conversation = await ConversationRepository.create_direct(
                    db,
                    created_by_id=requester.id,
                    user_low_id=user_low_id,
                    user_high_id=user_high_id,
                )

                await ConversationMemberRepository.create(
                    db,
                    conversation_id=conversation.id,
                    user_id=requester.id,
                )

                await ConversationMemberRepository.create(
                    db,
                    conversation_id=conversation.id,
                    user_id=contact_user.id,
                )

            return conversation, participants, True

        except IntegrityError as error:
            constraint_name = getattr(
                getattr(error.orig, "diag", None),
                "constraint_name",
                None,
            )

            if constraint_name == "uq_conversations_direct_pair":
                existing = await ConversationRepository.get_direct_by_pair(
                    db,
                    user_low_id,
                    user_high_id,
                )

                if existing is not None:
                    await ConversationMemberRepository.restore_membership(
                        db,
                        existing.id,
                        requester.id,
                    )

                    return existing, participants, False

            raise

    @staticmethod
    async def restore_direct_memberships(
        db: AsyncSession,
        conversation: Conversation,
    ) -> None:

        # 1. This operation is only valid for direct conversations.
        if conversation.type != "direct":
            raise ValueError(
                "Membership restoration is only supported "
                "for direct conversations."
            )

        # 2. Retrieve the two participants from the conversation.
        participant_ids = [
            conversation.user_low_id,
            conversation.user_high_id,
        ]

        # 3. Restore both existing membership records.
        for user_id in participant_ids:
            if user_id is None:
                raise RuntimeError(
                    "Direct conversation has an invalid participant."
                )

            restored = await ConversationMemberRepository.restore_membership(
                db,
                conversation.id,
                user_id,
            )

            if not restored:
                raise RuntimeError(
                    "A direct conversation participant "
                    "has no membership record."
                )

    @staticmethod
    async def get_user_conversation(
        db: AsyncSession,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> dict | None:
        # 1. Verify that the user is an active participant.
        conversation = await ConversationRepository.get_user_conversation(
            db,
            conversation_id,
            user_id,
        )

        if conversation is None:
            return None

        # 2. Retrieve participants.
        participant_rows = (
            await ConversationMemberRepository
            .get_participants_for_conversations(
                db,
                [conversation_id],
                include_left=conversation.type == "direct",
            )
        )
        
        mute_statuses = await ConversationMemberRepository.get_mute_statuses(
            db,
            user_id=user_id,
            conversation_ids=[conversation_id],
        )

        # 3. Return the structure expected by MessageService.
        return {
            "id": conversation.id,
            "type": conversation.type,
            "title": conversation.title,
            "created_by_id": conversation.created_by_id,
            "created_at": conversation.created_at,
            "updated_at": conversation.updated_at,
            "is_muted": mute_statuses.get(conversation_id, False),
            "participants": [
                {
                    "id": row.id,
                    "username": row.username,
                    "display_name": row.display_name,
                }
                for row in participant_rows
            ],
        }

    @staticmethod
    async def get_user_conversations(
        db: AsyncSession,
        user_id: uuid.UUID,
    ) -> list[dict]:

        # 1. Retrieve conversations where this user is still an active member.
        conversations = (
            await ConversationRepository.get_user_conversations(
                db,
                user_id,
            )
        )

        # 2. Avoid unnecessary queries when there are no conversations.
        if not conversations:
            return []

        # 3. Collect conversation IDs.
        conversation_ids = [
            conversation.id
            for conversation in conversations
        ]

        # 4. Retrieve this user's clear timestamps.
        clear_timestamps = (
            await ConversationMemberRepository.get_clear_timestamps(
                db,
                user_id,
                conversation_ids,
            )
        )

        # 5. Retrieve unread message counts for this user.
        unread_counts = (
            await MessageReceiptRepository
            .get_unread_counts_for_conversations(
                db,
                user_id=user_id,
                conversation_ids=conversation_ids,
                conversation_clear_timestamps=clear_timestamps,
            )
        )

        # 6. Retrieve mute settings for this user's active memberships.
        mute_statuses = (
            await ConversationMemberRepository.get_mute_statuses(
                db,
                user_id=user_id,
                conversation_ids=conversation_ids,
            )
        )

        # 7. Retrieve the latest visible message for each conversation.
        latest_message_rows = (
            await MessageRepository.get_latest_for_conversations(
                db,
                clear_timestamps,
            )
        )

        latest_messages_by_conversation = {
            row["conversation_id"]: row
            for row in latest_message_rows
        }

        # 8. Separate direct and group conversations.
        direct_ids = [
            conversation.id
            for conversation in conversations
            if conversation.type == "direct"
        ]

        group_ids = [
            conversation.id
            for conversation in conversations
            if conversation.type == "group"
        ]

        # 9. Direct conversations retain the identities of former members.
        direct_rows = (
            await ConversationMemberRepository
            .get_participants_for_conversations(
                db,
                direct_ids,
                include_left=True,
            )
        )

        # 10. Groups show only their currently active members.
        group_rows = (
            await ConversationMemberRepository
            .get_participants_for_conversations(
                db,
                group_ids,
            )
        )

        participant_rows = direct_rows + group_rows

        # 11. Group participants by conversation.
        participants_by_conversation = {
            conversation_id: []
            for conversation_id in conversation_ids
        }

        for row in participant_rows:
            participants_by_conversation[row.conversation_id].append({
                "id": row.id,
                "username": row.username,
                "display_name": row.display_name,
            })

        # 12. Combine conversation records, participants,
        # latest messages, and unread counts.
        return [
            {
                "id": conversation.id,
                "type": conversation.type,
                "title": conversation.title,
                "created_by_id": conversation.created_by_id,
                "created_at": conversation.created_at,
                "updated_at": conversation.updated_at,
                "participants": participants_by_conversation[
                    conversation.id
                ],
                "unread_count": unread_counts.get(
                    conversation.id,
                    0,
                ),
                "is_muted": mute_statuses.get(
                    conversation.id,
                    False,
                ),
                "last_message": (
                    {
                        "id": latest_message["id"],
                        "sender_id": latest_message["sender_id"],
                        "content": latest_message["content"],
                        "created_at": latest_message["created_at"],
                    }
                    if (
                        latest_message :=
                        latest_messages_by_conversation.get(
                            conversation.id
                        )
                    )
                    else None
                ),
            }
            for conversation in conversations
        ]

    @staticmethod
    async def delete_user_conversation(
        db: AsyncSession,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> bool:

        # 1. Verify that the user is an active participant.
        conversation = await ConversationRepository.get_user_conversation(
            db,
            conversation_id,
            user_id,
        )

        if conversation is None:
            return False

        # 2. Mark only this user's membership as inactive.
        return await ConversationMemberRepository.mark_as_left(
            db,
            conversation_id,
            user_id,
        )

    @staticmethod
    async def set_conversation_mute(
        db: AsyncSession,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        is_muted: bool,
    ) -> bool:
        membership = await ConversationMemberRepository.set_mute_status(
            db,
            conversation_id=conversation_id,
            user_id=user_id,
            is_muted=is_muted,
        )

        return membership is not None

    @staticmethod
    async def clear_user_conversation(
        db: AsyncSession,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> bool:

        # 1. Verify that the user is an active participant.
        conversation = await ConversationRepository.get_user_conversation(
            db,
            conversation_id,
            user_id,
        )

        if conversation is None:
            return False

        # 2. Record the clearing timestamp for this user's membership.
        membership = await ConversationMemberRepository.clear_conversation(
            db,
            conversation_id=conversation_id,
            user_id=user_id,
        )

        return membership is not None
