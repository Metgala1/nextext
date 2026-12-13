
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

class GroupCreationError(Exception):
    pass

class GroupNotFoundError(Exception):
    pass


class GroupPermissionError(Exception):
    pass


class GroupUpdateError(Exception):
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
    async def create_group(
        db: AsyncSession,
        requester: User,
        title: str,
        description: str | None,
        participant_ids: list[uuid.UUID],
    ) -> tuple[Conversation, list[tuple[User, str]]]:

        # 1. Validate and normalize the group title.
        if not isinstance(title, str) or not title.strip():
            raise GroupCreationError(
                "Group title cannot be empty."
            )

        title = title.strip()
        
        if description is not None:
            description = description.strip() or None

        # 2. Ensure at least one participant is selected.
        if not participant_ids:
            raise GroupCreationError(
                "A group must have at least one participant."
            )

        # 3. Prevent the creator from being added as a selected member.
        if requester.id in participant_ids:
            raise GroupCreationError(
                "You cannot add yourself as a group participant."
            )
        
        participant_ids = list(dict.fromkeys(participant_ids))

        # 5. Retrieve the requester's active contacts.
        contact_rows = await ContactRepository.get_by_owner(
            db,
            requester.id,
        )

        # 6. Build a lookup of eligible contact users.
        contacts_by_id = {
            user.id: user
            for _, user in contact_rows
        }

        # 7. Ensure every selected participant is an active contact.
        invalid_ids = [
            user_id
            for user_id in participant_ids
            if user_id not in contacts_by_id
        ]

        if invalid_ids:
            raise GroupCreationError(
                "All group participants must be active contacts."
            )

        # 8. Create the group and memberships atomically.
        async with db.begin_nested():
            conversation = await ConversationRepository.create_group(
                db,
                created_by_id=requester.id,
                title=title,
                description=description,
            )

            # The creator automatically becomes the first admin.
            await ConversationMemberRepository.create(
                db,
                conversation_id=conversation.id,
                user_id=requester.id,
                role="admin",
            )

            # Add selected contacts as regular members.
            for participant_id in participant_ids:
                await ConversationMemberRepository.create(
                    db,
                    conversation_id=conversation.id,
                    user_id=participant_id,
                    role="member",
                )

        # 9. Prepare participants and their roles for the response.
        participants = [
            (requester, "admin"),
            *[
                (contacts_by_id[participant_id], "member")
                for participant_id in participant_ids
            ],
        ]

        return conversation, participants
    
    @staticmethod
    async def edit_group(
        db: AsyncSession,
        conversation_id: uuid.UUID,
        requester_id: uuid.UUID,
        updates: dict,
    ) -> Conversation:
        updates = updates.copy()


        if not updates:
            raise GroupUpdateError(
                "At least one group field must be provided."
            )

        allowed_fields = {"title", "description"}

        if not set(updates).issubset(allowed_fields):
            raise GroupUpdateError(
                "Only the group title and description can be updated."
            )

        if "title" in updates:
            title = updates["title"]

            if not isinstance(title, str) or not title.strip():
                raise GroupUpdateError(
                    "Group title cannot be empty."
                )
                

            updates["title"] = title.strip()

        if "description" in updates:
            description = updates["description"]

            if description is not None:
                updates["description"] = description.strip() or None

        conversation = await ConversationRepository.get_by_id_for_update(
            db,
            conversation_id,
        )

        if conversation is None or conversation.type != "group":
            raise GroupNotFoundError(
                "Group conversation not found."
            )

        membership = await ConversationMemberRepository.get_membership(
            db,
            conversation_id,
            requester_id,
        )

        if membership is None or membership.left_at is not None:
            raise GroupPermissionError(
                "You are not an active member of this group."
            )

        if membership.role != "admin":
            raise GroupPermissionError(
                "Only group admins can edit group details."
            )

        updated_group = await ConversationRepository.update_group(
            db,
            conversation_id,
            updates,
        )

        if updated_group is None:
            raise GroupNotFoundError(
                "Group conversation not found."
            )

        return updated_group
    
    @staticmethod
    async def leave_group(
        db: AsyncSession,
        conversation_id: uuid.UUID,
        requester_id: uuid.UUID,
    ) -> bool:

        # 1. Lock the group before checking its membership.
        conversation = await ConversationRepository.get_by_id_for_update(
            db,
            conversation_id,
        )

        if conversation is None or conversation.type != "group":
            raise GroupNotFoundError(
                "Group conversation not found."
            )

        # 2. Confirm the requester is an active member.
        membership = await ConversationMemberRepository.get_membership(
            db,
            conversation_id,
            requester_id,
        )

        if membership is None or membership.left_at is not None:
            raise GroupPermissionError(
                "You are not an active member of this group."
            )

        # 3. Find the oldest remaining active member.
        oldest_member = (
            await ConversationMemberRepository.get_oldest_active_member(
                db,
                conversation_id,
                exclude_user_id=requester_id,
            )
        )

        # 4. If nobody else remains, delete the entire group.
        if oldest_member is None:
            deleted = await ConversationRepository.delete_group(
                db,
                conversation_id,
            )

            if not deleted:
                raise GroupNotFoundError(
                    "Group conversation not found."
                )

            return True

        # 5. If the requester is the last active admin,
        # promote the longest-serving remaining member.
        if membership.role == "admin":
            has_other_admin = (
                await ConversationMemberRepository.has_other_active_admin(
                    db,
                    conversation_id,
                    exclude_user_id=requester_id,
                )
            )

            if not has_other_admin:
                await ConversationMemberRepository.promote_to_admin(
                    db,
                    oldest_member,
                )

        # 6. Mark the requester as having left.
        left = await ConversationMemberRepository.mark_group_as_left(
            db,
            conversation_id,
            requester_id,
        )

        if not left:
            raise GroupPermissionError(
                "You are no longer an active member of this group."
            )

        return True
    
    @staticmethod
    async def add_group_members(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        requester_id: uuid.UUID,
        user_ids: list[uuid.UUID],
    ) -> dict[str, list[uuid.UUID]]:

        # 1. Lock the group before checking permissions or changing membership.
        conversation = await ConversationRepository.get_by_id_for_update(
            db,
            conversation_id,
        )

        if conversation is None or conversation.type != "group":
            raise GroupNotFoundError(
                "Group conversation not found."
            )

        # 2. Verify the requester is an active group admin.
        requester_membership = (
            await ConversationMemberRepository.get_membership(
                db,
                conversation_id,
                requester_id,
            )
        )

        if (
            requester_membership is None
            or requester_membership.left_at is not None
            or requester_membership.role != "admin"
        ):
            raise GroupPermissionError(
                "Only active group admins can add members."
            )

        # 3. Retrieve the requester's active contacts.
        contact_rows = await ContactRepository.get_by_owner(
            db,
            requester_id,
        )

        contacts_by_id = {
            user.id: user
            for _, user in contact_rows
        }

        # 4. Prepare the result categories.
        added_user_ids = []
        restored_user_ids = []
        skipped_user_ids = []

        # 5. Avoid processing the same user more than once.
        for user_id in dict.fromkeys(user_ids):

            # 6. Skip users who are not active contacts.
            if user_id not in contacts_by_id:
                skipped_user_ids.append(user_id)
                continue

            # 7. Check whether a membership already exists.
            membership = (
                await ConversationMemberRepository.get_membership(
                    db,
                    conversation_id,
                    user_id,
                )
            )

            # 8. Skip users who are already active members.
            if membership is not None and membership.left_at is None:
                skipped_user_ids.append(user_id)
                continue

            # 9. Restore former members. restore_membership stamps a fresh
            # cleared_at, so they do not see messages sent while away.
            if membership is not None:
                restored = (
                    await ConversationMemberRepository.restore_membership(
                        db,
                        conversation_id,
                        user_id,
                    )
                )

                if restored:
                    added_user_ids.append(user_id)
                    restored_user_ids.append(user_id)

                continue

            # 10. Create a new membership. A newly added member starts
            #with a fresh history, like a returning member does.
            await ConversationMemberRepository.create(
                db,
                conversation_id=conversation_id,
                user_id=user_id,
                role="member",
                start_fresh=True,
            )

            added_user_ids.append(user_id)

        return {
            "added_user_ids": added_user_ids,
            "restored_user_ids": restored_user_ids,
            "skipped_user_ids": skipped_user_ids,
        }
    
    @staticmethod
    async def remove_group_member(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        requester_id: uuid.UUID,
        target_user_id: uuid.UUID,
    ) -> None:

        # 1. Lock the group before checking permissions or changing membership.
        conversation = await ConversationRepository.get_by_id_for_update(
            db,
            conversation_id,
        )

        if conversation is None or conversation.type != "group":
            raise GroupNotFoundError(
                "Group conversation not found."
            )

        # 2. Verify that the requester is an active admin.
        requester_membership = (
            await ConversationMemberRepository.get_membership(
                db,
                conversation_id,
                requester_id,
            )
        )

        if (
            requester_membership is None
            or requester_membership.left_at is not None
            or requester_membership.role != "admin"
        ):
            raise GroupPermissionError(
                "Only active group admins can remove members."
            )

        # 3. A requester must use the leave-group endpoint to leave.
        if requester_id == target_user_id:
            raise GroupPermissionError(
                "You cannot remove yourself. Use the leave-group endpoint."
            )

        # 4. Retrieve the target's membership.
        target_membership = (
            await ConversationMemberRepository.get_membership(
                db,
                conversation_id,
                target_user_id,
            )
        )

        if (
            target_membership is None
            or target_membership.left_at is not None
        ):
            raise GroupPermissionError(
                "The user is not an active member of this group."
            )

        # 5. Only the original creator can remove another admin.
        if (
            target_membership.role == "admin"
            and requester_id != conversation.created_by_id
        ):
            raise GroupPermissionError(
                "Only the original group creator can remove another admin."
            )

        # 6. Mark the target as having left.
        removed = await ConversationMemberRepository.mark_group_as_left(
            db,
            conversation_id,
            target_user_id,
        )

        if not removed:
            raise GroupPermissionError(
                "The user is no longer an active member of this group."
            )
    
    
    @staticmethod
    async def promote_group_member(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        requester_id: uuid.UUID,
        target_user_id: uuid.UUID,
    ) -> None:

        # 1. Lock the group before checking permissions or changing roles.
        conversation = await ConversationRepository.get_by_id_for_update(
            db,
            conversation_id,
        )

        if conversation is None or conversation.type != "group":
            raise GroupNotFoundError(
                "Group conversation not found."
            )

        # 2. Verify that the requester is an active admin.
        requester_membership = (
            await ConversationMemberRepository.get_membership(
                db,
                conversation_id,
                requester_id,
            )
        )

        if (
            requester_membership is None
            or requester_membership.left_at is not None
            or requester_membership.role != "admin"
        ):
            raise GroupPermissionError(
                "Only active group admins can promote members."
            )

        # 3. Retrieve the target's membership.
        target_membership = (
            await ConversationMemberRepository.get_membership(
                db,
                conversation_id,
                target_user_id,
            )
        )

        if (
            target_membership is None
            or target_membership.left_at is not None
        ):
            raise GroupPermissionError(
                "The user is not an active member of this group."
            )

        # 4. Prevent promoting someone who is already an admin.
        if target_membership.role == "admin":
            raise GroupPermissionError(
                "The user is already a group admin."
            )

        # 5. Promote the active member.
        await ConversationMemberRepository.promote_to_admin(
            db,
            target_membership,
            promoted_by_id=requester_id,
        )
        
    @staticmethod
    async def demote_group_admin(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        requester_id: uuid.UUID,
        target_user_id: uuid.UUID,
    ) -> None:

        # 1. Lock the group before checking permissions or changing roles.
        conversation = await ConversationRepository.get_by_id_for_update(
            db,
            conversation_id,
        )

        if conversation is None or conversation.type != "group":
            raise GroupNotFoundError(
                "Group conversation not found."
            )

        # 2. Verify that the requester is an active admin.
        requester_membership = (
            await ConversationMemberRepository.get_membership(
                db,
                conversation_id,
                requester_id,
            )
        )

        if (
            requester_membership is None
            or requester_membership.left_at is not None
            or requester_membership.role != "admin"
        ):
            raise GroupPermissionError(
                "Only active group admins can demote admins."
            )

        # 3. Prevent self-demotion.
        if requester_id == target_user_id:
            raise GroupPermissionError(
                "You cannot demote yourself. Leave the group instead."
            )

        # 4. Retrieve the target's membership.
        target_membership = (
            await ConversationMemberRepository.get_membership(
                db,
                conversation_id,
                target_user_id,
            )
        )

        if (
            target_membership is None
            or target_membership.left_at is not None
            or target_membership.role != "admin"
        ):
            raise GroupPermissionError(
                "The user is not an active group admin."
            )

        # 5. Check whether the requester has demotion authority.
        is_creator = conversation.created_by_id == requester_id

        is_personal_promoter = (
            target_membership.promoted_by_id == requester_id
        )

        if not (is_creator or is_personal_promoter):
            raise GroupPermissionError(
                "You are not authorized to demote this admin."
            )

        # 6. Demote the target.
        await ConversationMemberRepository.demote_to_member(
            db,
            target_membership,
        )
    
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
            "description": conversation.description,
            "created_by_id": conversation.created_by_id,
            "created_at": conversation.created_at,
            "updated_at": conversation.updated_at,
            "is_muted": mute_statuses.get(conversation_id, False),
            "participants": [
                {
                    "id": row.id,
                    "username": row.username,
                    "display_name": row.display_name,
                    "role": row.role,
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
                "role": row.role,
            })

        # 12. Combine conversation records, participants,
        # latest messages, and unread counts.
        return [
            {
                "id": conversation.id,
                "type": conversation.type,
                "title": conversation.title,
                "description": conversation.description,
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
