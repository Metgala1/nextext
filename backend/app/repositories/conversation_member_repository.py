import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation_member import ConversationMember
from app.models.user import User


class ConversationMemberRepository:

    @staticmethod
    async def create(
    db: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
    role: str = "member",
    start_fresh: bool = False,
    ) -> ConversationMember:
        member = ConversationMember(
            conversation_id=conversation_id,
            user_id=user_id,
            role=role,
        )

        # A member who joins an existing group should not see
        # messages sent before they joined.
        if start_fresh:
            member.cleared_at = func.statement_timestamp()

        db.add(member)
        await db.flush()

        return member
    
    
    @staticmethod
    async def mark_as_left(
        db: AsyncSession,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> bool:
        result = await db.execute(
            select(ConversationMember).where(
                ConversationMember.conversation_id == conversation_id,
                ConversationMember.user_id == user_id,
                ConversationMember.left_at.is_(None),
            )
        )

        membership = result.scalar_one_or_none()

        if membership is None:
            return False

        membership.left_at = func.now()

        await db.flush()

        return True
    
    
    @staticmethod
    async def mark_group_as_left(
        db: AsyncSession,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> bool:
        result = await db.execute(
            select(ConversationMember).where(
                ConversationMember.conversation_id == conversation_id,
                ConversationMember.user_id == user_id,
                ConversationMember.left_at.is_(None),
            )
        )

        membership = result.scalar_one_or_none()

        if membership is None:
            return False

        departure_time = func.statement_timestamp()

        membership.left_at = departure_time
        membership.cleared_at = departure_time

        await db.flush()

        return True
    
    @staticmethod
    async def get_oldest_active_member(
        db: AsyncSession,
        conversation_id: uuid.UUID,
        *,
        exclude_user_id: uuid.UUID,
    ) -> ConversationMember | None:
        result = await db.execute(
            select(ConversationMember)
            .where(
                ConversationMember.conversation_id == conversation_id,
                ConversationMember.left_at.is_(None),
                ConversationMember.user_id != exclude_user_id,
            )
            .order_by(
                ConversationMember.joined_at.asc(),
                ConversationMember.id.asc(),
            )
            .limit(1)
        )

        return result.scalar_one_or_none()
    
    @staticmethod
    async def has_other_active_admin(
        db: AsyncSession,
        conversation_id: uuid.UUID,
        *,
        exclude_user_id: uuid.UUID,
    ) -> bool:
        result = await db.execute(
            select(ConversationMember.id)
            .where(
                ConversationMember.conversation_id == conversation_id,
                ConversationMember.user_id != exclude_user_id,
                ConversationMember.role == "admin",
                ConversationMember.left_at.is_(None),
            )
            .limit(1)
        )

        return result.scalar_one_or_none() is not None
    
    @staticmethod
    async def promote_to_admin(
        db: AsyncSession,
        membership: ConversationMember,
        promoted_by_id: uuid.UUID | None = None,
    ) -> None:
        membership.role = "admin"
        membership.promoted_by_id = promoted_by_id

        await db.flush()
        
    @staticmethod
    async def demote_to_member(
        db: AsyncSession,
        membership: ConversationMember,
    ) -> None:
        membership.role = "member"
        membership.promoted_by_id = None

        await db.flush()
        
   
    @staticmethod
    async def restore_membership(
        db: AsyncSession,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> bool:
        result = await db.execute(
            select(ConversationMember).where(
                ConversationMember.conversation_id == conversation_id,
                ConversationMember.user_id == user_id,
            )
        )

        membership = result.scalar_one_or_none()

        if membership is None:
            return False

        # Do nothing if the participant is already active.
        if membership.left_at is None:
            return True

        # Restore the participant as a regular member.
        # A current admin must explicitly promote them again.
        membership.left_at = None
        membership.role = "member"
        
        membership.promoted_by_id = None
        membership.cleared_at = func.statement_timestamp()

        # Rejoining starts a fresh visible message history.

        await db.flush()

        return True



    @staticmethod
    async def advance_last_read_at(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        read_at: datetime,
    ) -> ConversationMember | None:
        result = await db.execute(
            select(ConversationMember).where(
                ConversationMember.conversation_id == conversation_id,
                ConversationMember.user_id == user_id,
                ConversationMember.left_at.is_(None),
            )
        )

        membership = result.scalar_one_or_none()

        if membership is None:
            return None

        if (
            membership.last_read_at is None
            or read_at > membership.last_read_at
        ):
            membership.last_read_at = read_at
            await db.flush()

        return membership
    
    @staticmethod
    async def get_participants_for_conversations(
        db: AsyncSession,
        conversation_ids: list[uuid.UUID],
        *,
        include_left: bool = False,
    ):
        if not conversation_ids:
            return []

        query = (
            select(
                ConversationMember.conversation_id,
                User.id,
                User.username,
                User.display_name,
                ConversationMember.role,
            )
            .join(
                User,
                User.id == ConversationMember.user_id,
            )
            .where(
                ConversationMember.conversation_id.in_(conversation_ids),
                User.is_active.is_(True),
            )
            .order_by(User.username)
        )

        if not include_left:
            query = query.where(
                ConversationMember.left_at.is_(None),
            )

        result = await db.execute(query)

        return result.all()
    
    @staticmethod
    async def get_membership(
        db: AsyncSession,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ConversationMember | None:
        result = await db.execute(
            select(ConversationMember).where(
                ConversationMember.conversation_id == conversation_id,
                ConversationMember.user_id == user_id,
            )
        )

        return result.scalar_one_or_none()

    @staticmethod
    async def set_mute_status(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        is_muted: bool,
    ) -> ConversationMember | None:
        membership = await ConversationMemberRepository.get_membership(
            db,
            conversation_id,
            user_id,
        )

        if membership is None or membership.left_at is not None:
            return None

        membership.is_muted = is_muted
        await db.flush()

        return membership
    
    @staticmethod
    async def clear_conversation(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID
    ) -> ConversationMember | None:
        result = await db.execute(
            select(ConversationMember).where(
                ConversationMember.conversation_id == conversation_id,
                ConversationMember.user_id == user_id,
                ConversationMember.left_at.is_(None)
            )
        )
        
        membership = result.scalar_one_or_none()
        
        if membership is None:
            return None
        
        membership.cleared_at = func.statement_timestamp()
    
        await db.flush()
        
        return membership
    
    @staticmethod
    async def get_mute_statuses(
        db: AsyncSession,
        user_id: uuid.UUID,
       conversation_ids: list[uuid.UUID],
    ) -> dict[uuid.UUID, bool]:
        if not conversation_ids:
            return {}
        
        result = await db.execute(
            select(
                ConversationMember.conversation_id,
                ConversationMember.is_muted
            ).where(
                ConversationMember.user_id == user_id,
                ConversationMember.conversation_id.in_(conversation_ids),
                ConversationMember.left_at.is_(None)
            )
        )
        
        return {
            conversation_id: is_muted
            for conversation_id, is_muted in result.all()
        }
        
    @staticmethod
    async def get_clear_timestamps(
        db: AsyncSession,
        user_id: uuid.UUID,
        conversation_ids: list[uuid.UUID],
    ) -> dict[uuid.UUID, datetime | None]:
        if not conversation_ids:
            return {}

        result = await db.execute(
            select(
                ConversationMember.conversation_id,
                ConversationMember.cleared_at,
            ).where(
                ConversationMember.user_id == user_id,
                ConversationMember.conversation_id.in_(conversation_ids),
                ConversationMember.left_at.is_(None),
            )
        )

        return {
            conversation_id: cleared_at
            for conversation_id, cleared_at in result.all()
        }