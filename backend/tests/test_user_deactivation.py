from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.models.session import Session
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository
from app.services.user_service import UserService


async def test_deactivation_revokes_active_session(db_session):
    user = await UserRepository.create(
        db_session,
        username="user_deactivation_test",
        phone_number="+237699999993",
    )

    test_session = Session(
        user_id=user.id,
        token_hash=uuid4().hex + uuid4().hex,
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )

    db_session.add(test_session)
    await db_session.flush()

    # Deactivate the user.
    deactivated_user = await UserService.deactivate_user(
        db_session,
        user.id,
    )

    assert deactivated_user.is_active is False

    # Confirm the session was revoked.
    await db_session.refresh(
        test_session,
        attribute_names=["revoked_at"],
    )

    assert test_session.revoked_at is not None

    # Confirm no unrevoked session remains.
    remaining_session = (
        await SessionRepository.get_unrevoked_by_user_id(
            db_session,
            user.id,
        )
    )

    assert remaining_session is None