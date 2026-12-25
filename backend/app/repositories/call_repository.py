
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.call import Call
from app.models.call_participant import CallParticipant
from app.models.conversation import Conversation
from app.models.user import User


class CallRepository:

    @staticmethod
    async def create(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        initiator_id: uuid.UUID,
        recipient_id: uuid.UUID,
        call_type: str,
    ) -> Call:
        call = Call(
            conversation_id=conversation_id,
            initiator_id=initiator_id,
            call_type=call_type,
            status="ringing",
        )

        db.add(call)
        await db.flush()

        participants = [
            CallParticipant(
                call_id=call.id,
                user_id=initiator_id,
                status="joined",
                joined_at=datetime.now(UTC),
            ),
            CallParticipant(
                call_id=call.id,
                user_id=recipient_id,
                status="ringing",
            ),
        ]

        db.add_all(participants)
        await db.flush()

        return call
    
    @staticmethod
    async def create_group_call(
        db: AsyncSession,
        *,
        conversation_id: uuid.UUID,
        initiator_id: uuid.UUID,
        invited_user_ids: list[uuid.UUID],
        call_type: str,
    ) -> Call:
        now = datetime.now(UTC)

        call = Call(
            conversation_id=conversation_id,
            initiator_id=initiator_id,
            call_type=call_type,
            status="ongoing",
            started_at=now,
        )

        db.add(call)
        await db.flush()

        participants = [
            CallParticipant(
                call_id=call.id,
                user_id=initiator_id,
                status="joined",
                joined_at=now,
            )
        ]

        unique_invitee_ids = dict.fromkeys(
            user_id
            for user_id in invited_user_ids
            if user_id != initiator_id
        )

        participants.extend(
            CallParticipant(
                call_id=call.id,
                user_id=user_id,
                status="ringing",
            )
            for user_id in unique_invitee_ids
        )

        db.add_all(participants)
        await db.flush()

        return call

    @staticmethod
    async def get_by_id_for_update(
        db: AsyncSession,
        call_id: uuid.UUID,
    ) -> Call | None:
        result = await db.execute(
            select(Call)
            .where(Call.id == call_id)
            .with_for_update()
        )

        return result.scalar_one_or_none()

    @staticmethod
    async def get_participants_for_update(
        db: AsyncSession,
        call_id: uuid.UUID,
    ) -> list[CallParticipant]:
        result = await db.execute(
            select(CallParticipant)
            .where(CallParticipant.call_id == call_id)
            .order_by(CallParticipant.user_id)
            .with_for_update()
        )

        return list(result.scalars().all())
    
    @staticmethod
    async def create_participant(
        db: AsyncSession,
        *,
        call_id: uuid.UUID,
        user_id: uuid.UUID,
        status: str = "joined",
        joined_at: datetime | None = None,
    ) -> CallParticipant:
        participant = CallParticipant(
            call_id=call_id,
            user_id=user_id,
            status=status,
            joined_at=joined_at,
        )
        db.add(participant)
        await db.flush()
        return participant

    @staticmethod
    async def has_active_call(
        db: AsyncSession,
        user_ids: list[uuid.UUID],
    ) -> bool:
        result = await db.execute(
            select(Call.id)
            .join(
                CallParticipant,
                CallParticipant.call_id == Call.id,
            )
            .where(
                CallParticipant.user_id.in_(user_ids),
                CallParticipant.status.in_(
                    ["invited", "ringing", "joined"]
                ),
                Call.status.in_(["ringing", "ongoing"]),
            )
            .limit(1)
        )

        return result.scalar_one_or_none() is not None
    
    @staticmethod
    async def get_users_with_active_calls(
        db: AsyncSession,
        user_ids: list[uuid.UUID],
        *,
        exclude_call_id: uuid.UUID | None = None,
    ) -> set[uuid.UUID]:
        if not user_ids:
            return set()

        query = (
            select(CallParticipant.user_id)
            .join(
                Call,
                Call.id == CallParticipant.call_id,
            )
            .where(
                CallParticipant.user_id.in_(user_ids),
                CallParticipant.status.in_(
                    ["invited", "ringing", "joined"]
                ),
                Call.status.in_(["ringing", "ongoing"]),
            )
        )

        if exclude_call_id is not None:
            query = query.where(Call.id != exclude_call_id)

        result = await db.execute(query.distinct())

        return set(result.scalars().all())
    
    @staticmethod
    async def get_active_call_for_conversation(
        db: AsyncSession,
        conversation_id: uuid.UUID,
    ) -> Call | None:
        result = await db.execute(
            select(Call)
            .where(
                Call.conversation_id == conversation_id,
                Call.status == "ongoing",
            )
            .order_by(Call.created_at.desc())
            .limit(1)
        )

        return result.scalar_one_or_none()

    
    @staticmethod
    async def get_by_id(
        db: AsyncSession,
        call_id: uuid.UUID,
    ) -> Call | None:
        result = await db.execute(
            select(Call).where(Call.id == call_id)
        )

        return result.scalar_one_or_none()

    @staticmethod
    async def get_participants(
        db: AsyncSession,
        call_id: uuid.UUID,
    ) -> list[CallParticipant]:
        result = await db.execute(
            select(CallParticipant)
            .where(CallParticipant.call_id == call_id)
            .order_by(CallParticipant.user_id)
        )

        return list(result.scalars().all())
    
    @staticmethod
    async def get_expired_ringing_calls(
        db: AsyncSession,
        *,
        timeout_seconds: int,
        batch_size: int = 50,
    ) -> list[Call]:
        cutoff = datetime.now(UTC) - timedelta(
            seconds=timeout_seconds
        )

        result = await db.execute(
            select(Call)
            .where(
                Call.status == "ringing",
                Call.created_at <= cutoff,
            )
            .order_by(Call.created_at)
            .limit(batch_size)
            .with_for_update(skip_locked=True)
        )

        return list(result.scalars().all())

    
    @staticmethod
    async def get_expired_group_invites(
        db: AsyncSession,
        *,
        timeout_seconds: int,
        batch_size: int = 50,
    ) -> list[CallParticipant]:
        cutoff = datetime.now(UTC) - timedelta(
            seconds=timeout_seconds
        )

        result = await db.execute(
            select(CallParticipant)
            .join(
                Call,
                Call.id == CallParticipant.call_id,
            )
            .join(
                Conversation,
                Conversation.id == Call.conversation_id,
            )
            .where(
                CallParticipant.status == "ringing",
                CallParticipant.created_at <= cutoff,
                Call.status == "ongoing",
                Conversation.type == "group",
            )
            .order_by(
                CallParticipant.created_at,
                CallParticipant.id,
            )
            .limit(batch_size)
            .with_for_update(
                skip_locked=True,
                of=CallParticipant,
            )
        )

        return list(result.scalars().all())

    
    
    @staticmethod
    async def get_user_call_history(
        db: AsyncSession,
        *,
        user_id: uuid.UUID,
        limit: int,
        offset: int,
    ) -> tuple[
        list[
            tuple[
                Call,
                CallParticipant,
                Conversation,
                list[tuple[CallParticipant, User]],
            ]
        ],
        int,
    ]:
        """Retrieve a user's calls and their other participants."""

        count_result = await db.execute(
            select(func.count(Call.id))
            .join(
                CallParticipant,
                CallParticipant.call_id == Call.id,
            )
            .where(CallParticipant.user_id == user_id)
        )
        total = count_result.scalar_one()

        result = await db.execute(
            select(Call, CallParticipant, Conversation)
            .join(
                CallParticipant,
                CallParticipant.call_id == Call.id,
            )
            .join(
                Conversation,
                Conversation.id == Call.conversation_id,
            )
            .where(CallParticipant.user_id == user_id)
            .order_by(Call.created_at.desc(), Call.id.desc())
            .limit(limit)
            .offset(offset)
        )

        call_records = list(result.all())

        if not call_records:
            return [], total

        call_ids = [call.id for call, _, _ in call_records]

        participant_result = await db.execute(
            select(CallParticipant, User)
            .join(User, User.id == CallParticipant.user_id)
            .where(
                CallParticipant.call_id.in_(call_ids),
                CallParticipant.user_id != user_id,
            )
            .order_by(
                CallParticipant.call_id,
                CallParticipant.created_at,
                CallParticipant.id,
            )
        )

        participants_by_call: dict[
            uuid.UUID,
            list[tuple[CallParticipant, User]],
        ] = {}

        for participant, user in participant_result.all():
            participants_by_call.setdefault(
                participant.call_id,
                [],
            ).append((participant, user))

        records = [
            (
                call,
                own_participant,
                conversation,
                participants_by_call.get(call.id, []),
            )
            for call, own_participant, conversation in call_records
        ]

        return records, total
