from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.models.session import Session
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository


async def test_get_and_revoke_session(db_session):
    user = await UserRepository.create(
        db_session,
        username="session_test_user",
        phone_number="+237699999992",
    )

    test_session = Session(
        user_id=user.id,
        token_hash=uuid4().hex + uuid4().hex,
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )

    db_session.add(test_session)
    await db_session.flush()

    # Retrieve the user's active session.
    found = await SessionRepository.get_unrevoked_by_user_id(
        db_session,
        user.id,
    )

    assert found is not None
    assert found.id == test_session.id
    assert found.revoked_at is None

    # Revoke the session.
    await SessionRepository.revoke(db_session, found)

    await db_session.refresh(
        found,
        attribute_names=["revoked_at"],
    )

    assert found.revoked_at is not None

    # A revoked session should no longer be returned.
    result = await SessionRepository.get_unrevoked_by_user_id(
        db_session,
        user.id,
    )

    assert result is None