
import logging

import httpx

from app.core.config import settings
from app.schemas.call import IceServer

logger = logging.getLogger(__name__)


class TurnServiceError(Exception):
    """Base exception for TURN configuration and provider errors."""


class TurnConfigurationError(TurnServiceError):
    """Raised when Metered configuration is missing."""


class TurnProviderError(TurnServiceError):
    """Raised when Metered cannot provide valid ICE servers."""


class TurnService:
    @staticmethod
    async def get_ice_servers() -> list[IceServer]:
        if not settings.METERED_DOMAIN or not settings.METERED_TURN_API_KEY:
            raise TurnConfigurationError("TURN provider is not configured.")

        url = (
            f"https://{settings.METERED_DOMAIN}"
            "/api/v1/turn/credentials"
        )

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    url,
                    params={"apiKey": settings.METERED_TURN_API_KEY},
                )
                response.raise_for_status()
                data = response.json()

        except (httpx.HTTPError, ValueError) as error:
            logger.error(
                "Metered ICE server request failed (%s).",
                type(error).__name__,
            )
            raise TurnProviderError(
                "Unable to retrieve TURN credentials."
            ) from error

        if not isinstance(data, list) or not data:
            raise TurnProviderError("Metered returned invalid ICE servers.")

        try:
            return [IceServer.model_validate(item) for item in data]
        except (ValueError, TypeError) as error:
            raise TurnProviderError(
                "Metered returned an invalid ICE server configuration."
            ) from error
