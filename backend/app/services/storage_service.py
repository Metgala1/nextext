
from urllib.parse import quote, urlparse

import httpx

from app.core.config import settings


class StorageServiceError(Exception):
    """Raised when communication with Supabase Storage fails."""

class StorageObjectNotFoundError(StorageServiceError):
    """Raised when the uploaded object does not exist."""

class StorageService:
    
    @staticmethod
    def _validate_signed_url(
        returned_url: str,
        *,
        bucket: str,
        storage_key: str,
        operation: str,
    ) -> str:
        """Validate that a signed URL belongs to the expected Supabase object."""

        if not isinstance(returned_url, str) or not returned_url:
            raise ValueError("Invalid signed URL.")

        if operation not in {"upload", "download"}:
            raise ValueError("Invalid storage operation.")

        project_url = settings.SUPABASE_URL

        if not project_url:
            raise ValueError("Supabase URL is not configured.")

        project = urlparse(project_url)

        if (
            project.scheme != "https"
            or not project.hostname
            or project.username
            or project.password
            or project.path not in {"", "/"}
            or project.query
            or project.fragment
        ):
            raise ValueError("Invalid Supabase project URL.")

        if returned_url.startswith("/storage/v1/"):
            upload_url = f"{project_url.rstrip('/')}{returned_url}"
        elif returned_url.startswith("/"):
            upload_url = (
                f"{project_url.rstrip('/')}/storage/v1{returned_url}"
            )
        else:
            upload_url = returned_url

        parsed = urlparse(upload_url)

        expected_path = (
            f"/storage/v1/object/{'upload/sign' if operation == 'upload' else 'sign'}"
            f"/{quote(bucket, safe='')}/{quote(storage_key, safe='/')}"
        )

        try:
            same_origin = (
                parsed.scheme == project.scheme
                and parsed.hostname == project.hostname
                and parsed.port == project.port
            )
        except ValueError as error:
            raise ValueError("Invalid signed URL port.") from error

        if (
            not same_origin
            or parsed.username
            or parsed.password
            or parsed.fragment
            or parsed.path != expected_path
            or not parsed.query
        ):
            raise ValueError("Unexpected signed URL.")

        return upload_url
   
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
                # 5. Extract and validate the URL returned by Supabase.
        try:
            data = response.json()

            upload_url = StorageService._validate_signed_url(
                data["url"],
                bucket=bucket,
                storage_key=storage_key,
                operation="upload",
            )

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
                # 5. Extract and validate the returned URL.
        try:
            data = response.json()

            return StorageService._validate_signed_url(
                data["signedURL"],
                bucket=bucket,
                storage_key=storage_key,
                operation="download",
            )

        except (ValueError, KeyError, TypeError) as error:
            raise StorageServiceError(
                "Supabase returned an invalid signed download URL."
            ) from error
            
    @staticmethod
    async def delete_object(
        *,
        bucket: str,
        storage_key: str,
    ) -> None:
        """Delete an object from Supabase Storage."""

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

        # 3. Build the Storage API request.
        encoded_bucket = quote(bucket, safe="")

        request_url = (
            f"{settings.SUPABASE_URL.rstrip('/')}"
            f"/storage/v1/object/{encoded_bucket}"
        )

        headers = {
            "apikey": settings.SUPABASE_SECRET_KEY,
        }

        # 4. Ask Supabase to delete the object.
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.request(
                    "DELETE",
                    request_url,
                    headers=headers,
                    json={"prefixes": [storage_key]},
                )

                response.raise_for_status()

        except httpx.HTTPStatusError as error:
            response = error.response

            if response.status_code == 404:
                try:
                    error_data = response.json()
                except ValueError:
                    error_data = {}

                if (
                    isinstance(error_data, dict)
                    and error_data.get("code") == "NoSuchKey"
                ):
                    return

            raise StorageServiceError(
                "Could not delete the storage object."
            ) from error

        except httpx.HTTPError as error:
            raise StorageServiceError(
                "Could not delete the storage object."
            ) from error