
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository


async def test_create_and_lookup_session(db_session):
    user = await UserRepository.create(
        db_session,
        username="session_test_user",
        phone_number="+237699999992",
    )

    token_hash = uuid4().hex + uuid4().hex
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)

    # Create a session.
    session = await SessionRepository.create(
        db_session,
        user_id=user.id,
        token_hash=token_hash,
        expires_at=expires_at,
    )

    assert session.id is not None
    assert session.user_id == user.id
    assert session.token_hash == token_hash

    # Find the session using its token hash.
    found = await SessionRepository.get_by_token_hash(
        db_session,
        token_hash,
    )

    assert found is not None
    assert found.id == session.id


async def test_revoke_session(db_session):
    user = await UserRepository.create(
        db_session,
        username="session_revoke_test",
        phone_number="+237699999993",
    )

    session = await SessionRepository.create(
        db_session,
        user_id=user.id,
        token_hash=uuid4().hex + uuid4().hex,
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )

    found = await SessionRepository.get_unrevoked_by_user_id(
        db_session,
        user.id,
    )

    assert found is not None

    await SessionRepository.revoke(db_session, found)

    await db_session.refresh(
        found,
        attribute_names=["revoked_at"],
    )

    assert found.revoked_at is not None

    remaining = await SessionRepository.get_unrevoked_by_user_id(
        db_session,
        user.id,
    )

    assert remaining is None
