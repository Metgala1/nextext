from datetime import datetime, timedelta, timezone

from app.repositories.phone_verification_repository import (
    PhoneVerificationRepository,
)


async def test_phone_verification_repository(db_session):
    phone_number = "+237699999999"
    purpose = "registration"

    # 1. Create a verification record.
    verification = await PhoneVerificationRepository.create(
        db_session,
        phone_number=phone_number,
        code_hash="a" * 64,
        purpose=purpose,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
    )

    assert verification.id is not None
    assert verification.attempts == 0

    # 2. Retrieve it by ID.
    found = await PhoneVerificationRepository.get_by_id(
        db_session,
        verification.id,
    )

    assert found is not None
    assert found.id == verification.id

    # 3. Find the latest pending verification.
    latest = await PhoneVerificationRepository.get_latest_pending(
        db_session,
        phone_number,
        purpose,
    )

    assert latest is not None
    assert latest.id == verification.id

    # 4. Increment failed attempts.
    attempts = await PhoneVerificationRepository.increment_attempts(
        db_session,
        verification.id,
    )

    assert attempts == 1

    # 5. Consume the verification.
    await PhoneVerificationRepository.consume(db_session, verification)

    await db_session.refresh(
        verification,
        attribute_names=["consumed_at"],
    )

    assert verification.consumed_at is not None

    latest = await PhoneVerificationRepository.get_latest_pending(
        db_session,
        phone_number,
        purpose,
    )

    assert latest is None

    # 6. Create two more pending verifications.
    first = await PhoneVerificationRepository.create(
        db_session,
        phone_number=phone_number,
        code_hash="b" * 64,
        purpose=purpose,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
    )

    second = await PhoneVerificationRepository.create(
        db_session,
        phone_number=phone_number,
        code_hash="c" * 64,
        purpose=purpose,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
    )

    # 7. Invalidate all pending verifications.
    invalidated_count = (
        await PhoneVerificationRepository.invalidate_pending(
            db_session,
            phone_number,
            purpose,
        )
    )

    assert invalidated_count == 2

    await db_session.refresh(first, attribute_names=["invalidated_at"])
    await db_session.refresh(second, attribute_names=["invalidated_at"])

    assert first.invalidated_at is not None
    assert second.invalidated_at is not None

    # 8. No pending verification should remain.
    latest = await PhoneVerificationRepository.get_latest_pending(
        db_session,
        phone_number,
        purpose,
    )

    assert latest is None

    # 9. Test individual invalidation.
    another = await PhoneVerificationRepository.create(
        db_session,
        phone_number=phone_number,
        code_hash="d" * 64,
        purpose=purpose,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
    )

    await PhoneVerificationRepository.invalidate(db_session, another)

    await db_session.refresh(
        another,
        attribute_names=["invalidated_at"],
    )

    assert another.invalidated_at is not None
    
async def test_complete_login(db_session):
    verification = await PhoneVerificationRepository.create(
        db_session,
        phone_number="+237688888888",
        code_hash="e" * 64,
        purpose="login",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
    )

    # Complete the OTP verification first.
    await PhoneVerificationRepository.consume(
        db_session,
        verification,
    )

    # Mark the login process as completed.
    await PhoneVerificationRepository.complete_login(
        db_session,
        verification,
    )

    # Reload the value from the database.
    await db_session.refresh(
        verification,
        attribute_names=["login_completed_at"],
    )

    assert verification.login_completed_at is not None
    assert verification.consumed_at is not None