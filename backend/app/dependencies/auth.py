from datetime import datetime, timezone

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_session_token
from app.db.database import get_db
from app.models.session import Session
from app.models.user import User
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository


bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_session(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> Session:
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token_hash = hash_session_token(credentials.credentials)

    session = await SessionRepository.get_by_token_hash(
        db,
        token_hash,
    )

    if session is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if session.revoked_at is not None:
        raise HTTPException(
            status_code=401,
            detail="Session has been revoked.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if session.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=401,
            detail="Session has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return session


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    session = await get_current_session(
        credentials=credentials,
        db=db,
    )

    user = await UserRepository.get_by_id(
        db,
        session.user_id,
    )

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=401,
            detail="User account is unavailable.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user