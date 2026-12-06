
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException, WebSocket

from app.core.security import hash_session_token
from app.dependencies.auth import (
    get_current_session,
    get_current_user,
    get_current_websocket_auth,
    get_current_websocket_user,
    is_websocket_session_valid,
)
from app.models.session import Session
from app.models.user import User


@pytest.fixture
async def test_user(db_session):
    user = User(
        username="auth_test_user",
        phone_number="+237699000010",
        display_name="Auth Test User",
        is_active=True,
    )

    db_session.add(user)
    await db_session.flush()

    return user


async def create_session(db_session, user, token, expires_at, revoked_at=None):
    session = Session(
        user_id=user.id,
        token_hash=hash_session_token(token),
        expires_at=expires_at,
        revoked_at=revoked_at,
    )

    db_session.add(session)
    await db_session.flush()

    return session


async def test_missing_cookie_is_rejected(db_session):
    with pytest.raises(HTTPException) as error:
        await get_current_session(
            nextext_session=None,
            db=db_session,
        )

    assert error.value.status_code == 401


async def test_invalid_cookie_is_rejected(db_session):
    with pytest.raises(HTTPException) as error:
        await get_current_session(
            nextext_session="invalid-token",
            db=db_session,
        )

    assert error.value.status_code == 401


async def test_valid_cookie_returns_authenticated_user(
    db_session,
    test_user,
):
    token = "valid-test-session-token"

    await create_session(
        db_session,
        test_user,
        token,
        datetime.now(UTC) + timedelta(days=1),
    )

    authenticated_session = await get_current_session(
        nextext_session=token,
        db=db_session,
    )

    authenticated_user = await get_current_user(
        session=authenticated_session,
        db=db_session,
    )

    assert authenticated_user.id == test_user.id
    assert authenticated_user.username == "auth_test_user"


async def test_revoked_session_is_rejected(db_session, test_user):
    token = "revoked-test-session-token"

    await create_session(
        db_session,
        test_user,
        token,
        datetime.now(UTC) + timedelta(days=1),
        revoked_at=datetime.now(UTC),
    )

    with pytest.raises(HTTPException) as error:
        await get_current_session(
            nextext_session=token,
            db=db_session,
        )

    assert error.value.status_code == 401


async def test_expired_session_is_rejected(db_session, test_user):
    token = "expired-test-session-token"

    await create_session(
        db_session,
        test_user,
        token,
        datetime.now(UTC) - timedelta(days=1),
    )

    with pytest.raises(HTTPException) as error:
        await get_current_session(
            nextext_session=token,
            db=db_session,
        )

    assert error.value.status_code == 401


async def test_inactive_user_is_rejected(db_session, test_user):
    test_user.is_active = False

    token = "inactive-user-session-token"

    session = await create_session(
        db_session,
        test_user,
        token,
        datetime.now(UTC) + timedelta(days=1),
    )

    with pytest.raises(HTTPException) as error:
        await get_current_user(
            session=session,
            db=db_session,
        )

    assert error.value.status_code == 401

async def test_websocket_valid_cookie_returns_authenticated_user(
    db_session,
    test_user,
):
    token = "valid-websocket-session-token"

    await create_session(
        db_session,
        test_user,
        token,
        datetime.now(UTC) + timedelta(days=1),
    )

    websocket = MagicMock(spec=WebSocket)
    websocket.cookies = {"nextext_session": token}

    user = await get_current_websocket_user(
        websocket=websocket,
        db=db_session,
    )

    assert user is not None
    assert user.id == test_user.id
    
async def test_websocket_missing_cookie_returns_none(db_session):
    websocket = MagicMock(spec=WebSocket)
    websocket.cookies = {}

    user = await get_current_websocket_user(
        websocket=websocket,
        db=db_session,
    )

    assert user is None
    
async def test_websocket_invalid_cookie_returns_none(db_session):
    websocket = MagicMock(spec=WebSocket)
    websocket.cookies = {"nextext_session": "invalid-token"}

    user = await get_current_websocket_user(
        websocket=websocket,
        db=db_session,
    )

    assert user is None
    
@pytest.mark.parametrize(
    ("expires_delta", "revoked"),
    [
        (timedelta(days=1), True),
        (timedelta(days=-1), False),
    ],
)
async def test_websocket_revoked_or_expired_session_returns_none(
    db_session,
    test_user,
    expires_delta,
    revoked,
):
    token = f"websocket-session-{revoked}-{expires_delta.days}"

    await create_session(
        db_session,
        test_user,
        token,
        datetime.now(UTC) + expires_delta,
        revoked_at=datetime.now(UTC) if revoked else None,
    )

    websocket = MagicMock(spec=WebSocket)
    websocket.cookies = {"nextext_session": token}

    user = await get_current_websocket_user(
        websocket=websocket,
        db=db_session,
    )

    assert user is None
    
@pytest.mark.asyncio
async def test_websocket_auth_returns_user_and_session(
    db_session,
    test_user,
):
    token = "valid-websocket-session-token"

    session = await create_session(
    db_session,
    test_user,
    token,
    expires_at=datetime.now(UTC) + timedelta(days=1),
    )

    websocket = MagicMock(spec=WebSocket)
    websocket.cookies = {"nextext_session": token}

    result = await get_current_websocket_auth(
        websocket=websocket,
        db=db_session,
    )

    assert result is not None

    user, authenticated_session = result

    assert user.id == test_user.id
    assert authenticated_session.id == session.id


@pytest.mark.asyncio
async def test_websocket_auth_returns_none_for_missing_cookie(
    db_session,
):
    websocket = MagicMock(spec=WebSocket)
    websocket.cookies = {}

    result = await get_current_websocket_auth(
        websocket=websocket,
        db=db_session,
    )

    assert result is None
    
@pytest.mark.asyncio
async def test_valid_websocket_session_returns_true(
    db_session,
    test_user,
):
    token = "valid-periodic-session-token"

    session = await create_session(
        db_session,
        test_user,
        token,
        expires_at=datetime.now(UTC) + timedelta(days=1),
    )

    result = await is_websocket_session_valid(
        db=db_session,
        user_id=test_user.id,
        session_id=session.id,
    )

    assert result is True


@pytest.mark.asyncio
async def test_rejects_replaced_websocket_session(
    db_session,
    test_user,
):
    token = "valid-periodic-session-token"

    await create_session(
        db_session,
        test_user,
        token,
        expires_at=datetime.now(UTC) + timedelta(days=1),
    )

    result = await is_websocket_session_valid(
        db=db_session,
        user_id=test_user.id,
        session_id=uuid4(),
    )

    assert result is False