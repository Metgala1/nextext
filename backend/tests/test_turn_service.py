
import httpx
import pytest
from unittest.mock import AsyncMock

from app.core.config import settings
from app.services.turn_service import (
    TurnConfigurationError,
    TurnProviderError,
    TurnService,
)


class MockResponse:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        return None

    def json(self):
        return self.data


class MockAsyncClient:
    def __init__(self, response=None, get_error=None):
        self.response = response
        self.get_error = get_error
        self.get = AsyncMock(side_effect=self._get)

    async def _get(self, url, params):
        if self.get_error:
            raise self.get_error
        return self.response

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None


@pytest.mark.asyncio
async def test_get_ice_servers_rejects_missing_configuration(monkeypatch):
    monkeypatch.setattr(settings, "METERED_DOMAIN", None)
    monkeypatch.setattr(settings, "METERED_TURN_API_KEY", None)

    with pytest.raises(TurnConfigurationError):
        await TurnService.get_ice_servers()


@pytest.mark.asyncio
async def test_get_ice_servers_returns_valid_provider_configuration(
    monkeypatch,
):
    monkeypatch.setattr(settings, "METERED_DOMAIN", "example.metered.live")
    monkeypatch.setattr(settings, "METERED_TURN_API_KEY", "test-api-key")

    response = MockResponse(
        [
            {"urls": "stun:relay.example.com:80"},
            {
                "urls": "turn:relay.example.com:443",
                "username": "temporary-user",
                "credential": "temporary-password",
            },
        ]
    )

    client = MockAsyncClient(response=response)

    monkeypatch.setattr(
        "app.services.turn_service.httpx.AsyncClient",
        lambda timeout: client,
    )

    result = await TurnService.get_ice_servers()

    assert len(result) == 2
    assert result[0].urls == "stun:relay.example.com:80"
    assert result[1].username == "temporary-user"
    assert result[1].credential == "temporary-password"

    client.get.assert_awaited_once_with(
        "https://example.metered.live/api/v1/turn/credentials",
        params={"apiKey": "test-api-key"},
    )


@pytest.mark.asyncio
async def test_get_ice_servers_handles_http_connection_failure(monkeypatch):
    monkeypatch.setattr(settings, "METERED_DOMAIN", "example.metered.live")
    monkeypatch.setattr(settings, "METERED_TURN_API_KEY", "test-api-key")

    client = MockAsyncClient(
        get_error=httpx.ConnectError("Connection failed.")
    )

    monkeypatch.setattr(
        "app.services.turn_service.httpx.AsyncClient",
        lambda timeout: client,
    )

    with pytest.raises(TurnProviderError):
        await TurnService.get_ice_servers()


@pytest.mark.asyncio
async def test_get_ice_servers_rejects_invalid_provider_response(
    monkeypatch,
):
    monkeypatch.setattr(settings, "METERED_DOMAIN", "example.metered.live")
    monkeypatch.setattr(settings, "METERED_TURN_API_KEY", "test-api-key")

    client = MockAsyncClient(
        response=MockResponse({"error": "Invalid API key"})
    )

    monkeypatch.setattr(
        "app.services.turn_service.httpx.AsyncClient",
        lambda timeout: client,
    )

    with pytest.raises(TurnProviderError):
        await TurnService.get_ice_servers()


@pytest.mark.asyncio
async def test_get_ice_servers_rejects_turn_server_without_credentials(
    monkeypatch,
):
    monkeypatch.setattr(settings, "METERED_DOMAIN", "example.metered.live")
    monkeypatch.setattr(settings, "METERED_TURN_API_KEY", "test-api-key")

    client = MockAsyncClient(
        response=MockResponse(
            [{"urls": "turn:relay.example.com:443"}]
        )
    )

    monkeypatch.setattr(
        "app.services.turn_service.httpx.AsyncClient",
        lambda timeout: client,
    )

    with pytest.raises(TurnProviderError):
        await TurnService.get_ice_servers()
