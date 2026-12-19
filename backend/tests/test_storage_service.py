
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from app.services.storage_service import (
    StorageObjectNotFoundError,
    StorageService,
    StorageServiceError,
)


@pytest.fixture
def mock_supabase_settings(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(
        settings,
        "SUPABASE_URL",
        "https://testproject.supabase.co",
    )
    monkeypatch.setattr(
        settings,
        "SUPABASE_SECRET_KEY",
        "test-secret",
    )


@pytest.mark.asyncio
async def test_get_object_metadata_returns_file_metadata(
    monkeypatch,
    mock_supabase_settings,
):
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "metadata": {
            "size": 2048,
            "mimetype": "image/jpeg",
        }
    }

    client = MagicMock()
    client.get = AsyncMock(return_value=response)

    class MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return client

        async def __aexit__(self, *args):
            return None

    monkeypatch.setattr(
        "app.services.storage_service.httpx.AsyncClient",
        MockAsyncClient,
    )

    result = await StorageService.get_object_metadata(
        bucket="nextext-media",
        storage_key="users/test/photo.jpg",
    )

    assert result == {
        "size_bytes": 2048,
        "mime_type": "image/jpeg",
    }

    client.get.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_object_metadata_raises_when_object_is_missing(
    monkeypatch,
    mock_supabase_settings,
):
    response = MagicMock()
    response.status_code = 404

    client = MagicMock()
    client.get = AsyncMock(return_value=response)

    class MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return client

        async def __aexit__(self, *args):
            return None

    monkeypatch.setattr(
        "app.services.storage_service.httpx.AsyncClient",
        MockAsyncClient,
    )

    with pytest.raises(StorageObjectNotFoundError):
        await StorageService.get_object_metadata(
            bucket="nextext-media",
            storage_key="users/test/missing.jpg",
        )


@pytest.mark.asyncio
async def test_get_object_metadata_raises_on_supabase_server_error(
    monkeypatch,
    mock_supabase_settings,
):
    request = httpx.Request(
        "GET",
        "https://testproject.supabase.co",
    )
    response = httpx.Response(
        500,
        request=request,
    )

    client = MagicMock()
    client.get = AsyncMock(return_value=response)

    class MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return client

        async def __aexit__(self, *args):
            return None

    monkeypatch.setattr(
        "app.services.storage_service.httpx.AsyncClient",
        MockAsyncClient,
    )

    with pytest.raises(StorageServiceError):
        await StorageService.get_object_metadata(
            bucket="nextext-media",
            storage_key="users/test/photo.jpg",
        )


@pytest.mark.asyncio
async def test_get_object_metadata_rejects_invalid_storage_path():
    with pytest.raises(StorageServiceError):
        await StorageService.get_object_metadata(
            bucket="nextext-media",
            storage_key="../private/photo.jpg",
        )


@pytest.mark.asyncio
async def test_get_object_metadata_rejects_invalid_metadata(
    monkeypatch,
    mock_supabase_settings,
):
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "metadata": {
            "size": "invalid",
            "mimetype": "image/jpeg",
        }
    }

    client = MagicMock()
    client.get = AsyncMock(return_value=response)

    class MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return client

        async def __aexit__(self, *args):
            return None

    monkeypatch.setattr(
        "app.services.storage_service.httpx.AsyncClient",
        MockAsyncClient,
    )

    with pytest.raises(StorageServiceError):
        await StorageService.get_object_metadata(
            bucket="nextext-media",
            storage_key="users/test/photo.jpg",
        )
