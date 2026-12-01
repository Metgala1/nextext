
import asyncio
from uuid import UUID

from app.db.database import AsyncSessionLocal
from app.repositories.phone_verification_repository import (
    PhoneVerificationRepository,
)
from app.services.auth_service import AuthService, MAX_OTP_ATTEMPTS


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


if __name__ == "__main__":
    asyncio.run(test_successful_confirmation())
    asyncio.run(test_failed_attempt_limit())
    asyncio.run(test_registration_requires_verified_phone())
    asyncio.run(test_successful_registration())
