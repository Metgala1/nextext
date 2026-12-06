from app.core.config import settings


def is_allowed_websocket_origin(origin: str | None) -> bool:
    if origin is None:
        return False

    return origin in settings.FRONTEND_ORIGINS