
from datetime import timedelta
from uuid import UUID

from livekit import api

from app.core.config import settings


class LiveKitConfigurationError(Exception):
    """Raised when LiveKit credentials are missing or invalid."""


class LiveKitService:
    TOKEN_TTL = timedelta(minutes=15)

    @staticmethod
    def get_room_name(call_id: UUID) -> str:
        """Generate a stable LiveKit room name for a NexText call."""

        return f"nextext-call-{call_id}"

    @staticmethod
    def _validate_configuration() -> None:
        """Ensure all required LiveKit settings are available."""

        credentials = (
            settings.LIVEKIT_URL,
            settings.LIVEKIT_API_KEY,
            settings.LIVEKIT_API_SECRET,
        )

        if not all(
            value and value.strip()
            for value in credentials
        ):
            raise LiveKitConfigurationError(
                "LiveKit is not properly configured."
            )

    @staticmethod
    def _create_client() -> api.LiveKitAPI:
        """Create an authenticated LiveKit API client."""

        LiveKitService._validate_configuration()

        return api.LiveKitAPI(
            url=settings.LIVEKIT_URL,
            api_key=settings.LIVEKIT_API_KEY,
            api_secret=settings.LIVEKIT_API_SECRET,
        )

    @staticmethod
    def create_participant_token(
        *,
        call_id: UUID,
        user_id: UUID,
    ) -> str:
        """Generate a signed LiveKit token for an authorized participant."""

        LiveKitService._validate_configuration()

        room_name = LiveKitService.get_room_name(call_id)

        token = (
            api.AccessToken(
                api_key=settings.LIVEKIT_API_KEY,
                api_secret=settings.LIVEKIT_API_SECRET,
            )
            .with_identity(str(user_id))
            .with_ttl(LiveKitService.TOKEN_TTL)
            .with_grants(
                api.VideoGrants(
                    room_join=True,
                    room=room_name,
                    can_publish=True,
                    can_subscribe=True,
                    can_publish_data=True,
                )
            )
        )

        return token.to_jwt()

    @staticmethod
    async def remove_participant(
        *,
        call_id: UUID,
        user_id: UUID,
    ) -> None:
        """Remove a participant from their LiveKit room."""

        client = LiveKitService._create_client()

        try:
            await client.room.remove_participant(
                api.RoomParticipantIdentity(
                    room=LiveKitService.get_room_name(call_id),
                    identity=str(user_id),
                )
            )
        finally:
            await client.aclose()

    @staticmethod
    async def delete_room(
        *,
        call_id: UUID,
    ) -> None:
        """Delete the LiveKit room associated with a NexText call."""

        client = LiveKitService._create_client()

        try:
            await client.room.delete_room(
                api.DeleteRoomRequest(
                    room=LiveKitService.get_room_name(call_id),
                )
            )
        finally:
            await client.aclose()
