
from datetime import datetime, timezone

from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_session_token
from app.db.database import get_db
from app.models.session import Session
from app.models.user import User
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository


async def get_current_session(
    nextext_session: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> Session:
    if nextext_session is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required.",
        )

    token_hash = hash_session_token(nextext_session)

    session = await SessionRepository.get_by_token_hash(
        db,
        token_hash,
    )

    if session is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication credentials.",
        )

    if session.revoked_at is not None:
        raise HTTPException(
            status_code=401,
            detail="Session has been revoked.",
        )

    if session.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=401,
            detail="Session has expired.",
        )

    return session


async def get_current_user(
    session: Session = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> User:
    user = await UserRepository.get_by_id(
        db,
        session.user_id,
    )

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=401,
            detail="User account is unavailable.",
        )

    return user
