
from urllib.parse import quote, urlparse

import httpx

from app.core.config import settings


class StorageServiceError(Exception):
    """Raised when communication with Supabase Storage fails."""

class StorageObjectNotFoundError(StorageServiceError):
    """Raised when the uploaded object does not exist."""

class StorageService:
   
    @staticmethod
    async def create_signed_upload_url(
        *,
        bucket: str,
        storage_key: str,
    ) -> dict[str, str]:
        """Create a short-lived URL for a direct file upload."""

        # 1. Validate the storage location.
        if not bucket or not storage_key:
            raise StorageServiceError(
                "Bucket and storage path are required."
            )

        if storage_key.startswith("/") or any(
            part in {".", ".."}
            for part in storage_key.split("/")
        ):
            raise StorageServiceError("Invalid storage path.")

        # 2. Verify Supabase configuration.
        if not settings.SUPABASE_URL or not settings.SUPABASE_SECRET_KEY:
            raise StorageServiceError(
                "Supabase Storage is not configured."
            )

        # 3. Encode the storage location safely.
        encoded_bucket = quote(bucket, safe="")
        encoded_storage_key = quote(storage_key, safe="/")

        request_url = (
            f"{settings.SUPABASE_URL.rstrip('/')}"
            f"/storage/v1/object/upload/sign/"
            f"{encoded_bucket}/{encoded_storage_key}"
        )

        headers = {
            "apikey": settings.SUPABASE_SECRET_KEY,
        }

        # 4. Ask Supabase to create a signed upload URL.
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    request_url,
                    headers=headers,
                    json={},
                )
                response.raise_for_status()

        except httpx.HTTPError as error:
            raise StorageServiceError(
                "Could not create a signed upload URL."
            ) from error

        # 5. Extract and validate the URL returned by Supabase.
        try:
            data = response.json()
            returned_url = data["url"]

            if not isinstance(returned_url, str) or not returned_url:
                raise ValueError("Invalid signed upload URL.")

            project_url = settings.SUPABASE_URL.rstrip("/")

            if returned_url.startswith("/storage/v1/"):
                upload_url = f"{project_url}{returned_url}"

            elif returned_url.startswith("/"):
                upload_url = f"{project_url}/storage/v1{returned_url}"

            else:
                upload_url = returned_url

            parsed_upload_url = urlparse(upload_url)
            parsed_project_url = urlparse(project_url)

            if (
                parsed_upload_url.scheme != "https"
                or parsed_upload_url.hostname
                != parsed_project_url.hostname
                or not parsed_upload_url.path.startswith(
                    "/storage/v1/object/upload/sign/"
                )
                or not parsed_upload_url.query
            ):
                raise ValueError("Unexpected signed upload URL.")

            return {
                "upload_url": upload_url,
            }

        except (ValueError, KeyError, TypeError) as error:
            raise StorageServiceError(
                "Supabase returned an invalid signed upload URL."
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
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(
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
            data = response.json()

            size_bytes = int(data["size"])
            mime_type = data["content_type"].split(";")[0].strip().lower()

            if size_bytes <= 0 or not mime_type:
                raise ValueError("Invalid object metadata.")

            return {
                "size_bytes": size_bytes,
                "mime_type": mime_type,
            }

        except (ValueError, KeyError, TypeError, AttributeError) as error:
            raise StorageServiceError(
                "Supabase returned invalid object metadata."
            ) from error
            
        
    
    @staticmethod
    async def create_signed_download_url(
        *,
        bucket: str,
        storage_key: str,
        expires_in: int = 3600,
    ) -> str:
        """Create a temporary URL for downloading a private file."""

        # 1. Validate the storage location and expiry.
        if not bucket or not storage_key:
            raise StorageServiceError(
                "Bucket and storage path are required."
            )

        if storage_key.startswith("/") or any(
            part in {".", ".."}
            for part in storage_key.split("/")
        ):
            raise StorageServiceError("Invalid storage path.")

        if not isinstance(expires_in, int) or expires_in <= 0:
            raise StorageServiceError("Invalid download URL expiry.")

        # 2. Verify Supabase configuration.
        if not settings.SUPABASE_URL or not settings.SUPABASE_SECRET_KEY:
            raise StorageServiceError(
                "Supabase Storage is not configured."
            )

        # 3. Encode the storage location safely.
        encoded_bucket = quote(bucket, safe="")
        encoded_storage_key = quote(storage_key, safe="/")

        request_url = (
            f"{settings.SUPABASE_URL.rstrip('/')}"
            f"/storage/v1/object/sign/"
            f"{encoded_bucket}/{encoded_storage_key}"
        )

        headers = {
            "apikey": settings.SUPABASE_SECRET_KEY,
        }

        # 4. Ask Supabase to create a signed download URL.
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    request_url,
                    headers=headers,
                    json={"expiresIn": expires_in},
                )
                response.raise_for_status()

        except httpx.HTTPError as error:
            raise StorageServiceError(
                "Could not create a signed download URL."
            ) from error

        # 5. Extract and validate the returned URL.
        try:
            data = response.json()
            returned_url = data["signedURL"]

            if not isinstance(returned_url, str) or not returned_url:
                raise ValueError("Invalid signed download URL.")

            project_url = settings.SUPABASE_URL.rstrip("/")

            if returned_url.startswith("/storage/v1/"):
                download_url = f"{project_url}{returned_url}"

            elif returned_url.startswith("/"):
                download_url = f"{project_url}/storage/v1{returned_url}"

            else:
                download_url = returned_url

            parsed_download_url = urlparse(download_url)
            parsed_project_url = urlparse(project_url)

            if (
                parsed_download_url.scheme != "https"
                or parsed_download_url.hostname
                != parsed_project_url.hostname
                or not parsed_download_url.path.startswith(
                    "/storage/v1/object/sign/"
                )
                or not parsed_download_url.query
            ):
                raise ValueError("Unexpected signed download URL.")

            return download_url

        except (ValueError, KeyError, TypeError) as error:
            raise StorageServiceError(
                "Supabase returned an invalid signed download URL."
            ) from error
