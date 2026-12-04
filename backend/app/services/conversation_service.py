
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
from app.repositories.user_repository import UserRepository


class ContactRequiredError(Exception):
    pass


class ConversationCreationError(Exception):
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

        # 3. Retrieve the recipient and verify that the account is active.
        contact_user = await UserRepository.get_by_id(
            db,
            contact_user_id,
        )

        if contact_user is None or not contact_user.is_active:
            raise ContactRequiredError(
                "This contact's account is unavailable."
            )

        # 4. Store the two UUIDs in a consistent order.
        user_low_id, user_high_id = sorted(
            [requester.id, contact_user.id]
        )

        # 5. Return the existing conversation if one already exists.
        existing = await ConversationRepository.get_direct_by_pair(
            db,
            user_low_id,
            user_high_id,
        )

        participants = [requester, contact_user]

        if existing is not None:
            await ConversationMemberRepository.restore_membership(
                db,
                existing.id,
                requester.id,
            )

            return existing, participants, False

        # 6. Create the conversation and both memberships atomically.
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

            # Another request may have created this same direct conversation.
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
    async def get_user_conversations(
        db: AsyncSession,
        user_id: uuid.UUID,
    ) -> list[dict]:
        # 1. Retrieve all active conversations for this user.
        conversations = (
            await ConversationRepository.get_user_conversations(
                db,
                user_id,
            )
        )

        # 2. Avoid an unnecessary participant query when empty.
        if not conversations:
            return []

        # 3. Collect conversation IDs.
        conversation_ids = [
            conversation.id
            for conversation in conversations
        ]

        # 4. Retrieve all participants in one query.
        participant_rows = (
            await ConversationMemberRepository
            .get_participants_for_conversations(
                db,
                conversation_ids,
            )
        )

        # 5. Group participants by conversation.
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

        # 6. Combine conversation records and participants.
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
            }
            for conversation in conversations
        ]
    @staticmethod
    async def get_user_conversation(
        db: AsyncSession,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> dict | None:
        # 1. Find the conversation only if the user is an active member.
        conversation = (
            await ConversationRepository.get_user_conversation(
                db,
                conversation_id,
                user_id,
            )
        )

        if conversation is None:
            return None

        # 2. Retrieve the conversation's active participants.
        participant_rows = (
            await ConversationMemberRepository
            .get_participants_for_conversations(
                db,
                [conversation.id],
            )
        )

        # 3. Prepare participant data.
        participants = [
            {
                "id": row.id,
                "username": row.username,
                "display_name": row.display_name,
            }
            for row in participant_rows
        ]

        # 4. Return the complete conversation.
        return {
            "id": conversation.id,
            "type": conversation.type,
            "title": conversation.title,
            "created_by_id": conversation.created_by_id,
            "created_at": conversation.created_at,
            "updated_at": conversation.updated_at,
            "participants": participants,
        }
        
    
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
