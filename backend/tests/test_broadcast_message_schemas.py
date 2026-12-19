
import uuid

import pytest
from pydantic import ValidationError

from app.schemas.broadcast_message import BroadcastMessageSendRequest


def test_broadcast_accepts_text_only():
    request = BroadcastMessageSendRequest(
        content="Hello everyone",
    )

    assert request.content == "Hello everyone"
    assert request.attachment_ids == []


def test_broadcast_accepts_attachments_only():
    attachment_id = uuid.uuid4()

    request = BroadcastMessageSendRequest(
        attachment_ids=[attachment_id],
    )

    assert request.content is None
    assert request.attachment_ids == [attachment_id]


def test_broadcast_accepts_text_and_attachments():
    attachment_id = uuid.uuid4()

    request = BroadcastMessageSendRequest(
        content="Check this photo",
        attachment_ids=[attachment_id],
    )

    assert request.content == "Check this photo"
    assert request.attachment_ids == [attachment_id]


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"content": ""},
        {"content": "   "},
    ],
)
def test_broadcast_rejects_empty_messages(payload):
    with pytest.raises(ValidationError):
        BroadcastMessageSendRequest(**payload)


def test_broadcast_rejects_duplicate_attachment_ids():
    attachment_id = uuid.uuid4()

    with pytest.raises(ValidationError):
        BroadcastMessageSendRequest(
            content="Hello",
            attachment_ids=[attachment_id, attachment_id],
        )
