import uuid

from sqlalchemy import select

from app.models.broadcast_message import BroadcastMessage
from app.repositories.broadcast_list_repository import (
    BroadcastListRepository,
)
from app.repositories.broadcast_message_repository import (
    BroadcastMessageRepository,
)
from tests.helpers import register_and_login, register_user


async def test_record_deliveries_shares_one_send_id(
    api_client,
    db_session,
):
    alice = await register_and_login(
        api_client,
        "+237699300461",
        "broadcast_msg_alice",
    )
    bob = await register_user(
        api_client,
        "+237699300462",
        "broadcast_msg_bob",
    )

    alice_id = uuid.UUID(alice["id"])
    bob_id = uuid.UUID(bob["id"])

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300462"},
    )
    assert contact_response.status_code == 201

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = conversation_response.json()["id"]

    message_response = await api_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Hello from a broadcast"},
    )
    assert message_response.status_code == 201

    message_id = uuid.UUID(message_response.json()["id"])

    broadcast_list = await BroadcastListRepository.create(
        db_session,
        owner_id=alice_id,
        name="Test list",
    )

    send_id = uuid.uuid4()

    rows = await BroadcastMessageRepository.record_deliveries(
        db_session,
        broadcast_list_id=broadcast_list.id,
        send_id=send_id,
        deliveries=[(bob_id, message_id)],
    )

    assert len(rows) == 1

    stored = (
        await db_session.execute(
            select(BroadcastMessage).where(
                BroadcastMessage.send_id == send_id
            )
        )
    ).scalars().all()

    assert len(stored) == 1
    assert stored[0].broadcast_list_id == broadcast_list.id
    assert stored[0].recipient_id == bob_id
    assert stored[0].message_id == message_id

    # An empty send stores nothing and does not fail.
    empty = await BroadcastMessageRepository.record_deliveries(
        db_session,
        broadcast_list_id=broadcast_list.id,
        send_id=uuid.uuid4(),
        deliveries=[],
    )
    assert empty == []