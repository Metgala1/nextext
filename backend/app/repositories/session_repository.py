from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.session import Session


class SessionRepository:

    @staticmethod
    async def get_unrevoked_by_user_id(
        db: AsyncSession,
        user_id: UUID,
    ) -> Session | None:
        result = await db.execute(
            select(Session).where(
                Session.user_id == user_id,
                Session.revoked_at.is_(None),
            )
        )

        return result.scalar_one_or_none()
    
    @staticmethod
    async def revoke(
        db: AsyncSession,
        session: Session,
    ) -> None:
        session.revoked_at = datetime.now(timezone.utc)

        await db.flush()
    
    @staticmethod
    async def get_by_token_hash(
        db: AsyncSession,
        token_hash: str,
    ) -> Session | None:
        result = await db.execute(
            select(Session).where(
                Session.token_hash == token_hash,
            )
        )

        return result.scalar_one_or_none()
    
    @staticmethod
    async def create(
        db: AsyncSession,
        *,
        user_id: UUID,
        token_hash: str,
        expires_at: datetime,
    ) -> Session:
        session = Session(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )

        db.add(session)
        await db.flush()

        return session