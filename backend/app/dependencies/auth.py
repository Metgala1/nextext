
from datetime import UTC, datetime
from uuid import UUID

from fastapi import Cookie, Depends, HTTPException, WebSocket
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

    if session.expires_at <= datetime.now(UTC):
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

async def get_current_websocket_user(
    websocket: WebSocket,
    db: AsyncSession,
) -> User | None:
    authentication = await get_current_websocket_auth(
        websocket=websocket,
        db=db,
    )

    if authentication is None:
        return None

    user, _session = authentication

    return user
    
async def get_current_websocket_auth(
    websocket: WebSocket,
    db: AsyncSession
) -> tuple[User, Session] | None:
    try:
        session = await get_current_session(
            nextext_session=websocket.cookies.get("nextext_session"),
            db=db
        )
        
        user = await get_current_user(
            session=session,
            db=db
        )
        
        return user, session
    
    except HTTPException:
        return None
    
async def is_websocket_session_valid(
    db: AsyncSession,
    user_id: UUID,
    session_id: UUID,
) -> bool:
    active_session = await SessionRepository.get_unrevoked_by_user_id(
        db,
        user_id,
    )

    if active_session is None:
        return False

    if active_session.id != session_id:
        return False

    if active_session.expires_at <= datetime.now(UTC):
        return False

    user = await UserRepository.get_by_id(
        db,
        user_id,
    )

    return user is not None and user.is_active