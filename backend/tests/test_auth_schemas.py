import uuid
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    RegisterRequest,
)
from app.schemas.phone_verification import (
    PhoneVerificationConfirm,
    PhoneVerificationConfirmResponse,
    PhoneVerificationRequest,
    PhoneVerificationResponse,
)


def test_registration_request():
    verification_id = uuid.uuid4()

    request = RegisterRequest(
        verification_id=verification_id,
        username="roger",
        display_name="Roger",
    )

    assert request.verification_id == verification_id
    assert request.username == "roger"


def test_registration_rejects_short_username():
    with pytest.raises(ValidationError):
        RegisterRequest(
            verification_id=uuid.uuid4(),
            username="ab",
        )


def test_login_request():
    verification_id = uuid.uuid4()

    request = LoginRequest(verification_id=verification_id)

    assert request.verification_id == verification_id


def test_otp_request():
    request = PhoneVerificationRequest(
        phone_number="+237600000000",
        purpose="registration",
    )

    assert request.purpose == "registration"


def test_otp_request_rejects_invalid_purpose():
    with pytest.raises(ValidationError):
        PhoneVerificationRequest(
            phone_number="+237600000000",
            purpose="password_reset",
        )


def test_otp_confirmation():
    verification_id = uuid.uuid4()

    request = PhoneVerificationConfirm(
        verification_id=verification_id,
        code="123456",
    )

    assert request.code == "123456"


def test_otp_confirmation_rejects_invalid_code():
    with pytest.raises(ValidationError):
        PhoneVerificationConfirm(
            verification_id=uuid.uuid4(),
            code="123",
        )


def test_otp_responses():
    response = PhoneVerificationResponse(
        verification_id=uuid.uuid4(),
        message="Verification code generated.",
        expires_in_seconds=300,
        development_code="123456",
    )

    confirmation = PhoneVerificationConfirmResponse(
        verified=True,
        message="Phone number verified.",
        attempts_remaining=5,
    )

    assert response.expires_in_seconds == 300
    assert confirmation.verified is True



def test_auth_response():
    response = AuthResponse(
        expires_at=datetime.now(timezone.utc),
        user={
            "id": uuid.uuid4(),
            "username": "roger",
            "phone_number": "+237600000000",
            "display_name": "Roger",
            "is_active": True,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        },
    )

    assert response.user.username == "roger"
    assert response.user.phone_number == "+237600000000"
    assert response.expires_at is not None

    # Session credentials must not be exposed in the response body.
    response_data = response.model_dump()

    assert "access_token" not in response_data
    assert "token_type" not in response_data
