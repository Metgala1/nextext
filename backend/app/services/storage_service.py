
from urllib.parse import quote, urlparse

import httpx

from app.core.config import settings


class StorageServiceError(Exception):
    """Raised when communication with Supabase Storage fails."""

class StorageObjectNotFoundError(StorageServiceError):
    """Raised when the uploaded object does not exist."""

class StorageService:

    @staticmethod
    def _get_tus_endpoint() -> str:
        """Build the Supabase TUS resumable upload endpoint."""

        if not settings.SUPABASE_URL:
            raise StorageServiceError(
                "Supabase Storage is not configured."
            )

        parsed_url = urlparse(settings.SUPABASE_URL)
        hostname = parsed_url.hostname

        if (
            parsed_url.scheme != "https"
            or not hostname
            or not hostname.endswith(".supabase.co")
        ):
            raise StorageServiceError(
                "Invalid Supabase project URL."
            )

        project_ref = hostname.removesuffix(".supabase.co")

        if not project_ref:
            raise StorageServiceError(
                "Invalid Supabase project URL."
            )

        storage_hostname = f"{project_ref}.storage.supabase.co"

        return (
            f"https://{storage_hostname}"
            "/storage/v1/upload/resumable"
        )

    @staticmethod
    async def create_signed_upload_token(
        *,
        bucket: str,
        storage_key: str,
    ) -> dict[str, str]:

        # 1. Validate the storage location.
        if not bucket or not storage_key:
            raise StorageServiceError(
                "Bucket and storage path are required."
            )

        if storage_key.startswith("/"):
            raise StorageServiceError(
                "Storage path must not start with a slash."
            )

        if any(
            part in {".", ".."}
            for part in storage_key.split("/")
        ):
            raise StorageServiceError(
                "Invalid storage path."
            )

        # 2. Verify Supabase configuration.
        if not settings.SUPABASE_URL or not settings.SUPABASE_SECRET_KEY:
            raise StorageServiceError(
                "Supabase Storage is not configured."
            )

        # 3. Safely encode the bucket and storage path.
        encoded_bucket = quote(bucket, safe="")
        encoded_storage_key = quote(storage_key, safe="/")

        url = (
            f"{settings.SUPABASE_URL.rstrip('/')}"
            f"/storage/v1/object/upload/sign/"
            f"{encoded_bucket}/{encoded_storage_key}"
        )

        # 4. Authenticate with Supabase.
        headers = {
            "apikey": settings.SUPABASE_SECRET_KEY,
            "Authorization": f"Bearer {settings.SUPABASE_SECRET_KEY}",
        }

        # 5. Request a signed upload token.
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    url,
                    headers=headers,
                    json={},
                )

                response.raise_for_status()

        except httpx.HTTPError as error:
            raise StorageServiceError(
                "Could not create a signed upload token."
            ) from error

        # 6. Extract the token and construct the TUS endpoint.
        try:
            data = response.json()
            token = data["token"]

            if not isinstance(token, str) or not token:
                raise ValueError("Invalid upload token.")

            return {
                "token": token,
                "upload_endpoint": StorageService._get_tus_endpoint(),
            }

        except (ValueError, KeyError, TypeError) as error:
            raise StorageServiceError(
                "Supabase returned an invalid upload response."
            ) from error

    
    @staticmethod
    async def get_object_metadata(
        *,
        bucket: str,
        storage_key: str,
    ) -> dict[str, str | int]:
        """Retrieve metadata for an uploaded Supabase object."""

        if not bucket or not storage_key:
            raise StorageServiceError(
                "Bucket and storage path are required."
            )

        if storage_key.startswith("/") or any(
            part in {".", ".."}
            for part in storage_key.split("/")
        ):
            raise StorageServiceError(
                "Invalid storage path."
            )

        if not settings.SUPABASE_URL or not settings.SUPABASE_SECRET_KEY:
            raise StorageServiceError(
                "Supabase Storage is not configured."
            )

        encoded_bucket = quote(bucket, safe="")
        encoded_storage_key = quote(storage_key, safe="/")

        url = (
            f"{settings.SUPABASE_URL.rstrip('/')}"
            f"/storage/v1/object/info/"
            f"{encoded_bucket}/{encoded_storage_key}"
        )

        headers = {
            "apikey": settings.SUPABASE_SECRET_KEY,
            "Authorization": (
                f"Bearer {settings.SUPABASE_SECRET_KEY}"
            ),
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.head(
                    url,
                    headers=headers,
                )

            if response.status_code == 404:
                raise StorageObjectNotFoundError(
                    "Uploaded file was not found."
                )

            response.raise_for_status()

        except StorageObjectNotFoundError:
            raise

        except httpx.HTTPError as error:
            raise StorageServiceError(
                "Could not verify the uploaded file."
            ) from error

        try:
            size_bytes = int(response.headers["content-length"])
            mime_type = response.headers["content-type"].split(";")[0].strip().lower()

            if size_bytes <= 0 or not mime_type:
                raise ValueError("Invalid object metadata.")

            return {
                "size_bytes": size_bytes,
                "mime_type": mime_type,
            }

        except (KeyError, ValueError, TypeError) as error:
            raise StorageServiceError(
                "Supabase returned invalid object metadata."
            ) from error
