
import uuid
from datetime import UTC, datetime

import pytest

from app.utils.message_cursor import (
    MessageCursor,
    decode_cursor,
    encode_cursor,
)


def test_cursor_can_be_encoded_and_decoded():
    original = MessageCursor(
        created_at=datetime(2026, 12, 4, 10, 30, tzinfo=UTC),
        id=uuid.uuid4(),
    )

    encoded = encode_cursor(original)
    decoded = decode_cursor(encoded)

    assert decoded == original


def test_encoded_cursor_is_url_safe():
    cursor = MessageCursor(
        created_at=datetime(2026, 12, 4, 10, 30, tzinfo=UTC),
        id=uuid.uuid4(),
    )

    encoded = encode_cursor(cursor)

    assert "+" not in encoded
    assert "/" not in encoded
    assert "=" not in encoded


@pytest.mark.parametrize(
    "invalid_cursor",
    [
        "",
        "not-a-valid-cursor",
        "!!!!",
        "e30",
    ],
)
def test_invalid_cursor_raises_value_error(invalid_cursor):
    with pytest.raises(ValueError, match=r"Invalid message cursor\."):
        decode_cursor(invalid_cursor)
