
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
        "id": "test-object-id",
        "name": "photo.jpg",
        "size": 2048,
        "content_type": "image/jpeg",
        "metadata": {},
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


@pytest.mark.asyncio
async def test_create_signed_download_url_returns_valid_url(
    monkeypatch,
    mock_supabase_settings,
):
    response = MagicMock()
    response.json.return_value = {
        "signedURL": (
            "/storage/v1/object/sign/nextext-media/"
            "users/test/photo.jpg?token=test-token"
        )
    }

    client = MagicMock()
    client.post = AsyncMock(return_value=response)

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

    result = await StorageService.create_signed_download_url(
        bucket="nextext-media",
        storage_key="users/test/photo.jpg",
    )

    assert result == (
        "https://testproject.supabase.co"
        "/storage/v1/object/sign/nextext-media/"
        "users/test/photo.jpg?token=test-token"
    )

    client.post.assert_awaited_once()
    assert client.post.await_args.kwargs["json"] == {
        "expiresIn": 3600,
    }


@pytest.mark.asyncio
async def test_create_signed_download_url_accepts_short_relative_url(
    monkeypatch,
    mock_supabase_settings,
):
    response = MagicMock()
    response.json.return_value = {
        "signedURL": (
            "/object/sign/nextext-media/"
            "users/test/photo.jpg?token=test-token"
        )
    }

    client = MagicMock()
    client.post = AsyncMock(return_value=response)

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

    result = await StorageService.create_signed_download_url(
        bucket="nextext-media",
        storage_key="users/test/photo.jpg",
        expires_in=1800,
    )

    assert result.startswith(
        "https://testproject.supabase.co/storage/v1/object/sign/"
    )
    assert "token=test-token" in result


@pytest.mark.asyncio
async def test_create_signed_download_url_raises_on_supabase_error(
    monkeypatch,
    mock_supabase_settings,
):
    request = httpx.Request(
        "POST",
        "https://testproject.supabase.co",
    )
    response = httpx.Response(500, request=request)

    client = MagicMock()
    client.post = AsyncMock(return_value=response)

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
        await StorageService.create_signed_download_url(
            bucket="nextext-media",
            storage_key="users/test/photo.jpg",
        )


@pytest.mark.asyncio
async def test_create_signed_download_url_rejects_invalid_storage_path():
    with pytest.raises(StorageServiceError):
        await StorageService.create_signed_download_url(
            bucket="nextext-media",
            storage_key="../private/photo.jpg",
        )


@pytest.mark.asyncio
async def test_create_signed_download_url_rejects_invalid_response(
    monkeypatch,
    mock_supabase_settings,
):
    response = MagicMock()
    response.json.return_value = {
        "signedURL": "https://evil.example/malicious?token=test",
    }

    client = MagicMock()
    client.post = AsyncMock(return_value=response)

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
        await StorageService.create_signed_download_url(
            bucket="nextext-media",
            storage_key="users/test/photo.jpg",
        )


@pytest.mark.parametrize(
    "returned_url",
    [
        "https://testproject.supabase.co/storage/v1/object/sign/"
        "another-bucket/users/test/photo.jpg?token=test",
        "https://testproject.supabase.co/storage/v1/object/sign/"
        "nextext-media/users/another/photo.jpg?token=test",
        "https://testproject.supabase.co:8443/storage/v1/object/sign/"
        "nextext-media/users/test/photo.jpg?token=test",
        "https://user@testproject.supabase.co/storage/v1/object/sign/"
        "nextext-media/users/test/photo.jpg?token=test",
        "https://testproject.supabase.co/storage/v1/object/sign/"
        "nextext-media/users/test/photo.jpg?token=test#fragment",
    ],
)
@pytest.mark.asyncio
async def test_create_signed_download_url_rejects_tampered_urls(
    monkeypatch,
    mock_supabase_settings,
    returned_url,
):
    response = MagicMock()
    response.json.return_value = {"signedURL": returned_url}

    client = MagicMock()
    client.post = AsyncMock(return_value=response)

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
        await StorageService.create_signed_download_url(
            bucket="nextext-media",
            storage_key="users/test/photo.jpg",
        )



@pytest.mark.asyncio
async def test_delete_object_sends_correct_request(
    monkeypatch,
    mock_supabase_settings,
):
    response = MagicMock()
    response.status_code = 200

    client = MagicMock()
    client.request = AsyncMock(return_value=response)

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

    await StorageService.delete_object(
        bucket="nextext-media",
        storage_key="users/test/photo.jpg",
    )

    client.request.assert_awaited_once()

    call = client.request.await_args

    assert call.args[0] == "DELETE"

    assert call.args[1] == (
        "https://testproject.supabase.co"
        "/storage/v1/object/nextext-media"
    )
    assert call.kwargs["headers"] == {
        "apikey": "test-secret",
    }
    assert call.kwargs["json"] == {
        "prefixes": ["users/test/photo.jpg"],
    }


@pytest.mark.asyncio
async def test_delete_object_raises_on_supabase_error(
    monkeypatch,
    mock_supabase_settings,
):
    request = httpx.Request(
        "DELETE",
        "https://testproject.supabase.co",
    )
    response = httpx.Response(500, request=request)

    client = MagicMock()
    client.request = AsyncMock(return_value=response)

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
        await StorageService.delete_object(
            bucket="nextext-media",
            storage_key="users/test/photo.jpg",
        )


@pytest.mark.asyncio
async def test_delete_object_rejects_invalid_storage_path():
    with pytest.raises(StorageServiceError):
        await StorageService.delete_object(
            bucket="nextext-media",
            storage_key="../private/photo.jpg",
        )


@pytest.mark.asyncio
async def test_delete_object_rejects_empty_bucket():
    with pytest.raises(StorageServiceError):
        await StorageService.delete_object(
            bucket="",
            storage_key="users/test/photo.jpg",
        )


@pytest.mark.asyncio
async def test_delete_object_rejects_missing_configuration(
    monkeypatch,
):
    from app.core.config import settings

    monkeypatch.setattr(settings, "SUPABASE_URL", None)
    monkeypatch.setattr(settings, "SUPABASE_SECRET_KEY", None)

    with pytest.raises(StorageServiceError):
        await StorageService.delete_object(
            bucket="nextext-media",
            storage_key="users/test/photo.jpg",
        )


@pytest.mark.asyncio
async def test_delete_object_treats_no_such_key_as_success(
    monkeypatch,
    mock_supabase_settings,
):
    request = httpx.Request(
        "DELETE",
        "https://testproject.supabase.co",
    )
    response = httpx.Response(
        404,
        request=request,
        json={"code": "NoSuchKey"},
    )

    client = MagicMock()
    client.request = AsyncMock(return_value=response)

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

    await StorageService.delete_object(
        bucket="nextext-media",
        storage_key="users/test/photo.jpg",
    )


@pytest.mark.asyncio
async def test_delete_object_rejects_no_such_bucket(
    monkeypatch,
    mock_supabase_settings,
):
    request = httpx.Request(
        "DELETE",
        "https://testproject.supabase.co",
    )
    response = httpx.Response(
        404,
        request=request,
        json={"code": "NoSuchBucket"},
    )

    client = MagicMock()
    client.request = AsyncMock(return_value=response)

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
        await StorageService.delete_object(
            bucket="nextext-media",
            storage_key="users/test/photo.jpg",
        )


@pytest.mark.asyncio
async def test_delete_object_rejects_access_denied(
    monkeypatch,
    mock_supabase_settings,
):
    request = httpx.Request(
        "DELETE",
        "https://testproject.supabase.co",
    )
    response = httpx.Response(
        403,
        request=request,
        json={"code": "AccessDenied"},
    )

    client = MagicMock()
    client.request = AsyncMock(return_value=response)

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
        await StorageService.delete_object(
            bucket="nextext-media",
            storage_key="users/test/photo.jpg",
        )


@pytest.mark.asyncio
async def test_delete_object_rejects_malformed_404_response(
    monkeypatch,
    mock_supabase_settings,
):
    request = httpx.Request(
        "DELETE",
        "https://testproject.supabase.co",
    )
    response = httpx.Response(
        404,
        request=request,
        text="Not found",
    )

    client = MagicMock()
    client.request = AsyncMock(return_value=response)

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
        await StorageService.delete_object(
            bucket="nextext-media",
            storage_key="users/test/photo.jpg",
        )


@pytest.mark.asyncio
async def test_delete_object_rejects_unrelated_404_error(
    monkeypatch,
    mock_supabase_settings,
):
    request = httpx.Request(
        "DELETE",
        "https://testproject.supabase.co",
    )
    response = httpx.Response(
        404,
        request=request,
        json={"code": "SomeOtherError"},
    )

    client = MagicMock()
    client.request = AsyncMock(return_value=response)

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
        await StorageService.delete_object(
            bucket="nextext-media",
            storage_key="users/test/photo.jpg",
        )
