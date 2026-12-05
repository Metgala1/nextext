
import base64
import json
import uuid
from datetime import datetime

from pydantic import BaseModel, ValidationError


class MessageCursor(BaseModel):
    created_at: datetime
    id: uuid.UUID


def encode_cursor(message: MessageCursor) -> str:
    payload = message.model_dump(mode="json")

    serialized = json.dumps(payload).encode("utf-8")

    return base64.urlsafe_b64encode(serialized).decode("utf-8").rstrip("=")


def decode_cursor(cursor: str) -> MessageCursor:
    try:
        padding = "=" * (-len(cursor) % 4)

        decoded = base64.urlsafe_b64decode(cursor + padding)

        payload = json.loads(decoded)

        return MessageCursor.model_validate(payload)

    except (
        ValueError,
        TypeError,
        json.JSONDecodeError,
        ValidationError,
    ) as error:
        raise ValueError("Invalid message cursor.") from error
