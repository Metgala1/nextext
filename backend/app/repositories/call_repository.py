
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.call import Call
from app.models.call_participant import CallParticipant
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
    async def get_user_call_history(
        db: AsyncSession,
        *,
        user_id: uuid.UUID,
        limit: int,
        offset: int,
    ) -> tuple[list[tuple[Call, CallParticipant, User | None]], int]:
        """Retrieve a user's calls with the other participant's profile."""

        other_participant = aliased(CallParticipant)
        other_user = aliased(User)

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
            select(Call, CallParticipant, other_user)
            .join(
                CallParticipant,
                CallParticipant.call_id == Call.id,
            )
            .outerjoin(
                other_participant,
                (other_participant.call_id == Call.id)
                & (other_participant.user_id != user_id),
            )
            .outerjoin(
                other_user,
                other_user.id == other_participant.user_id,
            )
            .where(CallParticipant.user_id == user_id)
            .order_by(Call.created_at.desc(), Call.id.desc())
            .limit(limit)
            .offset(offset)
        )

        return list(result.all()), total