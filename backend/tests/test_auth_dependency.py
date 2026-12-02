
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException

from app.core.security import hash_session_token
from app.dependencies.auth import get_current_session, get_current_user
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
        datetime.now(timezone.utc) + timedelta(days=1),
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
        datetime.now(timezone.utc) + timedelta(days=1),
        revoked_at=datetime.now(timezone.utc),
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
        datetime.now(timezone.utc) - timedelta(days=1),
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
        datetime.now(timezone.utc) + timedelta(days=1),
    )

    with pytest.raises(HTTPException) as error:
        await get_current_user(
            session=session,
            db=db_session,
        )

    assert error.value.status_code == 401
