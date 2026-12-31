import logging
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.phone_numbers import normalize_phone_number
from app.core.security import (
    generate_otp,
    generate_session_token,
    hash_otp,
    hash_session_token,
    verify_otp,
)
from app.repositories.phone_verification_repository import (
    PhoneVerificationRepository,
)
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository
from app.services.user_service import UserService

OTP_EXPIRY_MINUTES = 5
MAX_OTP_ATTEMPTS = 5
SESSION_EXPIRY_DAYS = 30

logger = logging.getLogger(__name__)

VerificationPurpose = Literal["registration", "login"]


class AuthService:

    @staticmethod
    def validate_phone_number(phone_number: str) -> str:
        return normalize_phone_number(phone_number)

    
    @staticmethod
    async def request_otp(
        db: AsyncSession,
        phone_number: str,
        purpose: VerificationPurpose,
    ) -> dict:
        phone_number = AuthService.validate_phone_number(phone_number)

        # Check whether the phone number is eligible.
        user = await UserRepository.get_by_phone_number(
            db,
            phone_number,
        )

        if purpose == "registration" and user is not None:
            raise ValueError("This phone number is already registered.")

        if purpose == "login" and (user is None or not user.is_active):
            raise ValueError("Unable to send a verification code.")

        # Generate the OTP and its secure hash.
        code = generate_otp()

        code_hash = hash_otp(
            code,
            phone_number,
            purpose,
        )

        expires_at = datetime.now(UTC) + timedelta(
            minutes=OTP_EXPIRY_MINUTES
        )

        # Replace any previous pending codes and save the new one.
        async with db.begin_nested():
            await PhoneVerificationRepository.invalidate_pending(
                db,
                phone_number,
                purpose,
            )

            verification = await PhoneVerificationRepository.create(
                db,
                phone_number=phone_number,
                code_hash=code_hash,
                purpose=purpose,
                expires_at=expires_at,
            )

        response = {
            "message": "Verification code generated.",
            "verification_id": str(verification.id),
            "expires_in_seconds": OTP_EXPIRY_MINUTES * 60,
        }

        # Never expose the development OTP in production.
        # Development: return the OTP to the development login panel.
        if settings.ENVIRONMENT == "development":
            response["development_code"] = code

        # Production: log OTPs only for explicitly approved test numbers.
        elif (
            settings.ENVIRONMENT == "production"
            and settings.OTP_TESTING_MODE
            and phone_number in settings.OTP_TEST_PHONE_NUMBERS
        ):
            logger.warning(
                "OTP_TEST_CODE phone=%s purpose=%s verification_id=%s code=%s",
                phone_number,
                purpose,
                verification.id,
                code,
            )

        return response
    
    @staticmethod
    async def confirm_otp(
        db: AsyncSession,
        verification_id: UUID,
        code: str,
    ) -> dict:
        # 1. Lock and retrieve the verification record.
        verification = (
            await PhoneVerificationRepository.get_by_id_for_update(
                db,
                verification_id,
            )
        )

        if verification is None:
            raise ValueError("Invalid or expired verification code.")

        # 2. Reject codes that are no longer usable.
        now = datetime.now(UTC)

        if (
            verification.consumed_at is not None
            or verification.invalidated_at is not None
            or verification.expires_at <= now
            or verification.attempts >= MAX_OTP_ATTEMPTS
        ):
            raise ValueError("Invalid or expired verification code.")

        # 3. Verify the submitted code.
        is_valid = verify_otp(
            code,
            verification.phone_number,
            verification.purpose,
            verification.code_hash,
        )

        # 4. Handle an incorrect code.
        if not is_valid:
            attempts = (
                await PhoneVerificationRepository.increment_attempts(
                    db,
                    verification.id,
                )
            )

            attempts_remaining = max(
                0,
                MAX_OTP_ATTEMPTS - attempts,
            )

            # Invalidate the code once the attempt limit is reached.
            if attempts >= MAX_OTP_ATTEMPTS:
                await PhoneVerificationRepository.invalidate(
                    db,
                    verification,
                )

            return {
                "verified": False,
                "message": "Incorrect verification code.",
                "attempts_remaining": attempts_remaining,
            }

        # 5. Consume a successful code so it cannot be reused.
        await PhoneVerificationRepository.consume(
            db,
            verification,
        )

        return {
            "verified": True,
            "message": "Phone number verified successfully.",
            "attempts_remaining": MAX_OTP_ATTEMPTS - verification.attempts,
        }
    
    
    @staticmethod
    async def register_user(
        db: AsyncSession,
        verification_id: UUID,
        username: str,
        display_name: str | None = None,
    ):
        # 1. Lock the verification record.
        verification = (
            await PhoneVerificationRepository.get_by_id_for_update(
                db,
                verification_id,
            )
        )

        if verification is None:
            raise ValueError("Phone verification not found.")

        # 2. Validate the verification lifecycle.
        if (
            verification.purpose != "registration"
            or verification.consumed_at is None
            or verification.invalidated_at is not None
            or verification.registered_at is not None
        ):
            raise ValueError(
                "A valid, unused registration verification is required."
            )

        # 3. Create the account through UserService.
        user = await UserService.register_user(
            db,
            username=username,
            phone_number=verification.phone_number,
            display_name=display_name,
        )

        # 4. Mark this verification as used for registration.
        await PhoneVerificationRepository.complete_registration(
            db,
            verification,
        )

        return user
    
    @staticmethod
    async def login(
        db: AsyncSession,
        verification_id: UUID,
    ) -> dict:
        # 1. Lock the verification so it cannot be used twice.
        verification = (
            await PhoneVerificationRepository.get_by_id_for_update(
                db,
                verification_id,
            )
        )

        if verification is None:
            raise ValueError("Invalid login verification.")

        # 2. Ensure this is a confirmed, unused login verification.
        now = datetime.now(UTC)

        if (
            verification.purpose != "login"
            or verification.consumed_at is None
            or verification.invalidated_at is not None
            or verification.login_completed_at is not None
            or verification.expires_at <= now
        ):
            raise ValueError("A valid, unused login verification is required.")

        # 3. Lock the user to serialize simultaneous login requests.
        user = await UserRepository.get_by_phone_number_for_update(
            db,
            verification.phone_number,
        )

        if user is None or not user.is_active:
            raise ValueError("Unable to complete login.")

        # 4. Revoke the user's previous unrevoked session, if one exists.
        previous_session = await SessionRepository.get_unrevoked_by_user_id(
            db,
            user.id,
        )

        if previous_session is not None:
            await SessionRepository.revoke(
                db,
                previous_session,
            )

        # 5. Generate a new secure session token.
        token = generate_session_token()
        token_hash = hash_session_token(token)

        expires_at = now + timedelta(days=SESSION_EXPIRY_DAYS)

        # 6. Store only the hash of the token.
        await SessionRepository.create(
            db,
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
        )

        # 7. Mark this login verification as completed.
        await PhoneVerificationRepository.complete_login(
            db,
            verification,
        )

        # 8. Return the raw token once, to be delivered to the client.
        return {
            "access_token": token,
            "token_type": "bearer",
            "expires_at": expires_at,
            "user": user,
        }
