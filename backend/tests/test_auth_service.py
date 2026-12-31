from app.core.config import settings
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from app.core.security import hash_session_token
from app.repositories.phone_verification_repository import (
    PhoneVerificationRepository,
)
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository
from app.services.auth_service import MAX_OTP_ATTEMPTS, AuthService


async def test_successful_confirmation(db_session):
    phone_number = "+237699999999"

    response = await AuthService.request_otp(
        db_session,
        phone_number,
        "registration",
    )

    verification_id = UUID(response["verification_id"])
    code = response["development_code"]

    result = await AuthService.confirm_otp(
        db_session,
        verification_id,
        code,
    )

    assert result["verified"] is True

    verification = await PhoneVerificationRepository.get_by_id(
        db_session,
        verification_id,
    )

    assert verification.consumed_at is not None

    try:
        await AuthService.confirm_otp(
            db_session,
            verification_id,
            code,
        )
        raise AssertionError("A consumed OTP was accepted.")
    except ValueError:
        pass

async def test_failed_attempt_limit(db_session):
    phone_number = "+237699999995"

    response = await AuthService.request_otp(
        db_session,
        phone_number,
        "registration",
    )

    verification_id = UUID(response["verification_id"])

    # Choose a code that is guaranteed to differ from the real OTP.
    real_code = response["development_code"]
    wrong_code = "000000" if real_code != "000000" else "000001"

    for attempt in range(1, MAX_OTP_ATTEMPTS + 1):
        result = await AuthService.confirm_otp(
            db_session,
            verification_id,
            wrong_code,
        )

        assert result["verified"] is False
        assert result["attempts_remaining"] == MAX_OTP_ATTEMPTS - attempt

    verification = await PhoneVerificationRepository.get_by_id(
        db_session,
        verification_id,
    )

    assert verification.attempts == MAX_OTP_ATTEMPTS
    assert verification.invalidated_at is not None


async def test_registration_requires_verified_phone(db_session):
    phone_number = "+237699999997"

    response = await AuthService.request_otp(
        db_session,
        phone_number,
        "registration",
    )

    verification_id = UUID(response["verification_id"])

    try:
        await AuthService.register_user(
            db_session,
            verification_id,
            username="unverified_user",
        )
        raise AssertionError("Registration accepted an unverified phone.")

    except ValueError as error:
        assert str(error) == (
            "A valid, unused registration verification is required."
        )


async def test_successful_registration(db_session):
    phone_number = "+237699999994"
    username = "auth_test_user_2"

    response = await AuthService.request_otp(
        db_session,
        phone_number,
        "registration",
    )

    verification_id = UUID(response["verification_id"])
    code = response["development_code"]

    confirmation = await AuthService.confirm_otp(
        db_session,
        verification_id,
        code,
    )

    assert confirmation["verified"] is True

    user = await AuthService.register_user(
        db_session,
        verification_id,
        username=username,
        display_name="Auth Test User",
    )

    assert user.phone_number == phone_number
    assert user.username == username
    assert user.display_name == "Auth Test User"
    assert user.is_active is True

    verification = await PhoneVerificationRepository.get_by_id(
        db_session,
        verification_id,
    )

    assert verification.registered_at is not None

    try:
        await AuthService.register_user(
            db_session,
            verification_id,
            username="auth_test_user_3",
        )
        raise AssertionError("A registration verification was reused.")

    except ValueError as error:
        assert str(error) == (
            "A valid, unused registration verification is required."
        )

async def test_successful_login(db_session):
    phone_number = "+237688888881"

    # 1. Create an existing user.
    user = await UserRepository.create(
        db_session,
        username="login_test_user",
        phone_number=phone_number,
    )

    # 2. Create a login verification.
    response = await AuthService.request_otp(
        db_session,
        phone_number,
        "login",
    )

    verification_id = UUID(response["verification_id"])
    code = response["development_code"]

    # 3. Confirm the OTP.
    confirmation = await AuthService.confirm_otp(
        db_session,
        verification_id,
        code,
    )

    assert confirmation["verified"] is True

    # 4. Complete login.
    result = await AuthService.login(
        db_session,
        verification_id,
    )

    assert result["access_token"]
    assert result["token_type"] == "bearer"
    assert result["user"].id == user.id

    # 5. Confirm that the raw token was not stored.
    session = await SessionRepository.get_by_token_hash(
        db_session,
        hash_session_token(result["access_token"]),
    )

    assert session is not None
    assert session.user_id == user.id
    assert session.token_hash != result["access_token"]

    # 6. Confirm that login was marked completed.
    verification = await PhoneVerificationRepository.get_by_id(
        db_session,
        verification_id,
    )

    assert verification.login_completed_at is not None

    # 7. The same verification must not create another session.
    with pytest.raises(ValueError):
        await AuthService.login(db_session, verification_id)


async def test_login_requires_confirmed_otp(db_session):
    phone_number = "+237688888882"

    await UserRepository.create(
        db_session,
        username="unconfirmed_login_user",
        phone_number=phone_number,
    )

    response = await AuthService.request_otp(
        db_session,
        phone_number,
        "login",
    )

    verification_id = UUID(response["verification_id"])

    with pytest.raises(ValueError):
        await AuthService.login(
            db_session,
            verification_id,
        )

async def test_login_revokes_previous_session(db_session):
    phone_number = "+237688888883"

    # 1. Create an existing user.
    user = await UserRepository.create(
        db_session,
        username="session_replacement_user",
        phone_number=phone_number,
    )

    # 2. Simulate an existing active session.
    old_session = await SessionRepository.create(
        db_session,
        user_id=user.id,
        token_hash=hash_session_token("old-session-token"),
        expires_at=datetime.now(UTC) + timedelta(days=30),
    )

    # 3. Request and confirm a new login OTP.
    response = await AuthService.request_otp(
        db_session,
        phone_number,
        "login",
    )

    verification_id = UUID(response["verification_id"])

    confirmation = await AuthService.confirm_otp(
        db_session,
        verification_id,
        response["development_code"],
    )

    assert confirmation["verified"] is True

    # 4. Complete login.
    result = await AuthService.login(
        db_session,
        verification_id,
    )

    # 5. Verify the old session was revoked.
    await db_session.refresh(old_session)

    assert old_session.revoked_at is not None

    # 6. Verify the new session is active.
    new_session = await SessionRepository.get_unrevoked_by_user_id(
        db_session,
        user.id,
    )

    assert new_session is not None
    assert new_session.token_hash == hash_session_token(
        result["access_token"]
    )
    assert new_session.id != old_session.id
    
async def test_login_rejects_inactive_user(db_session):
    phone_number = "+237688888884"

    user = await UserRepository.create(
        db_session,
        username="inactive_login_user",
        phone_number=phone_number,
    )

    response = await AuthService.request_otp(
        db_session,
        phone_number,
        "login",
    )

    verification_id = UUID(response["verification_id"])

    confirmation = await AuthService.confirm_otp(
        db_session,
        verification_id,
        response["development_code"],
    )

    assert confirmation["verified"] is True

    # Deactivate the account after OTP confirmation.
    user.is_active = False
    await db_session.flush()

    with pytest.raises(ValueError, match="Unable to complete login"):
        await AuthService.login(
            db_session,
            verification_id,
        )

    # No session should have been created.
    session = await SessionRepository.get_unrevoked_by_user_id(
        db_session,
        user.id,
    )

    assert session is None
    
async def test_production_otp_testing_logs_code_for_approved_number(
    db_session,
    monkeypatch,
    caplog,
):
    phone_number = "+237699999991"

    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "OTP_TESTING_MODE", True)
    monkeypatch.setattr(
        settings,
        "OTP_TEST_PHONE_NUMBERS",
        [phone_number],
    )

    caplog.set_level("WARNING", logger="app.services.auth_service")

    response = await AuthService.request_otp(
        db_session,
        phone_number,
        "registration",
    )

    assert "development_code" not in response
    assert "OTP_TEST_CODE" in caplog.text
    assert phone_number in caplog.text
    assert response["verification_id"] in caplog.text


async def test_production_otp_testing_does_not_log_unapproved_number(
    db_session,
    monkeypatch,
    caplog,
):
    phone_number = "+237699999992"

    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "OTP_TESTING_MODE", True)
    monkeypatch.setattr(
        settings,
        "OTP_TEST_PHONE_NUMBERS",
        ["+237699999991"],
    )

    caplog.set_level("WARNING", logger="app.services.auth_service")

    response = await AuthService.request_otp(
        db_session,
        phone_number,
        "registration",
    )

    assert "development_code" not in response
    assert "OTP_TEST_CODE" not in caplog.text