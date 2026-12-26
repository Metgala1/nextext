
from datetime import timedelta
from uuid import uuid4

import jwt
import pytest

from app.core.config import settings
from app.services.livekit_service import (
    LiveKitConfigurationError,
    LiveKitService,
)


def configure_livekit(monkeypatch):
    monkeypatch.setattr(
        settings,
        "LIVEKIT_URL",
        "wss://example.livekit.cloud",
    )
    monkeypatch.setattr(
        settings,
        "LIVEKIT_API_KEY",
        "test-api-key",
    )
    monkeypatch.setattr(
        settings,
        "LIVEKIT_API_SECRET",
        "test-api-secret",
    )


def decode_token(token: str) -> dict:
    return jwt.decode(
        token,
        options={"verify_signature": False},
        algorithms=["HS256"],
    )


def test_create_participant_token_contains_correct_identity_and_permissions(
    monkeypatch,
):
    configure_livekit(monkeypatch)

    call_id = uuid4()
    user_id = uuid4()

    token = LiveKitService.create_participant_token(
        call_id=call_id,
        user_id=user_id,
    )

    claims = decode_token(token)

    assert claims["sub"] == str(user_id)
    assert claims["iss"] == "test-api-key"

    video = claims["video"]

    assert video["roomJoin"] is True
    assert video["room"] == f"nextext-call-{call_id}"
    assert video["canPublish"] is True
    assert video["canSubscribe"] is True
    assert video["canPublishData"] is True


def test_create_participant_token_uses_different_rooms_for_different_calls(
    monkeypatch,
):
    configure_livekit(monkeypatch)

    user_id = uuid4()
    first_call_id = uuid4()
    second_call_id = uuid4()

    first_token = LiveKitService.create_participant_token(
        call_id=first_call_id,
        user_id=user_id,
    )

    second_token = LiveKitService.create_participant_token(
        call_id=second_call_id,
        user_id=user_id,
    )

    first_claims = decode_token(first_token)
    second_claims = decode_token(second_token)

    assert (
        first_claims["video"]["room"]
        != second_claims["video"]["room"]
    )


def test_create_participant_token_uses_user_uuid_as_identity(
    monkeypatch,
):
    configure_livekit(monkeypatch)

    call_id = uuid4()
    first_user_id = uuid4()
    second_user_id = uuid4()

    first_token = LiveKitService.create_participant_token(
        call_id=call_id,
        user_id=first_user_id,
    )

    second_token = LiveKitService.create_participant_token(
        call_id=call_id,
        user_id=second_user_id,
    )

    first_claims = decode_token(first_token)
    second_claims = decode_token(second_token)

    assert first_claims["sub"] == str(first_user_id)
    assert second_claims["sub"] == str(second_user_id)
    assert first_claims["sub"] != second_claims["sub"]


def test_create_participant_token_expires_after_fifteen_minutes(
    monkeypatch,
):
    configure_livekit(monkeypatch)

    token = LiveKitService.create_participant_token(
        call_id=uuid4(),
        user_id=uuid4(),
    )

    claims = decode_token(token)

    assert claims["exp"] - claims["nbf"] == int(
        LiveKitService.TOKEN_TTL.total_seconds()
    )

    assert LiveKitService.TOKEN_TTL == timedelta(minutes=15)


def test_create_participant_token_rejects_missing_configuration(
    monkeypatch,
):
    monkeypatch.setattr(
        settings,
        "LIVEKIT_URL",
        "wss://example.livekit.cloud",
    )
    monkeypatch.setattr(settings, "LIVEKIT_API_KEY", None)
    monkeypatch.setattr(
        settings,
        "LIVEKIT_API_SECRET",
        "test-api-secret",
    )

    with pytest.raises(LiveKitConfigurationError):
        LiveKitService.create_participant_token(
            call_id=uuid4(),
            user_id=uuid4(),
        )
