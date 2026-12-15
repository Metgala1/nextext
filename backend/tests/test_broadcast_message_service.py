import uuid

import pytest
from sqlalchemy import select

from app.models.broadcast_message import BroadcastMessage
from app.models.conversation import Conversation
from app.models.message import Message
from app.models.message_receipt import MessageReceipt
from app.models.user import User
from app.repositories.broadcast_recipient_repository import (
    BroadcastRecipientRepository,
)
from app.repositories.conversation_repository import (
    ConversationRepository,
)
from app.services.broadcast_list_service import (
    BroadcastListNotFoundError,
    BroadcastListService,
)
from app.services.broadcast_message_service import (
    BroadcastMessageService,
    EmptyBroadcastListError,
)
from app.services.message_service import InvalidMessageError
from tests.helpers import login_user, register_and_login, register_user


async def get_user(db_session, user_id: uuid.UUID) -> User:
    result = await db_session.execute(
        select(User).where(User.id == user_id)
    )

    return result.scalar_one()


async def add_contact(api_client, phone_number: str) -> None:
    response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": phone_number},
    )
    assert response.status_code == 201


async def test_broadcast_delivers_private_individual_messages(
    api_client,
    db_session,
):
    alice = await register_and_login(
        api_client,
        "+237699300471",
        "broadcast_send_alice",
    )
    bob = await register_user(
        api_client,
        "+237699300472",
        "broadcast_send_bob",
    )
    carol = await register_user(
        api_client,
        "+237699300473",
        "broadcast_send_carol",
    )

    alice_id = uuid.UUID(alice["id"])
    bob_id = uuid.UUID(bob["id"])
    carol_id = uuid.UUID(carol["id"])

    await add_contact(api_client, "+237699300472")
    await add_contact(api_client, "+237699300473")

    owner = await get_user(db_session, alice_id)

    created = await BroadcastListService.create_list(
        db_session,
        owner=owner,
        name="Everyone",
        recipient_ids=[bob_id, carol_id],
    )

    result = await BroadcastMessageService.send_broadcast(
        db_session,
        owner=owner,
        broadcast_list_id=created["broadcast_list"].id,
        content="  Hello everyone  ",
    )

    assert result["skipped_user_ids"] == []
    assert {rid for rid, _ in result["deliveries"]} == {
        bob_id,
        carol_id,
    }

    conversation_ids = set()

    for recipient_id, message in result["deliveries"]:
        # Each copy is an ordinary message from Alice.
        assert message.content == "Hello everyone"
        assert message.sender_id == alice_id
        assert message.is_forwarded is False

        # It lives in a direct conversation containing only
        # Alice and that one recipient.
        conversation = (
            await db_session.execute(
                select(Conversation).where(
                    Conversation.id == message.conversation_id
                )
            )
        ).scalar_one()

        assert conversation.type == "direct"
        assert {
            conversation.user_low_id,
            conversation.user_high_id,
        } == {alice_id, recipient_id}

        conversation_ids.add(conversation.id)

        # The recipient has a delivery receipt for it.
        receipt = (
            await db_session.execute(
                select(MessageReceipt).where(
                    MessageReceipt.message_id == message.id,
                    MessageReceipt.user_id == recipient_id,
                )
            )
        ).scalar_one_or_none()

        assert receipt is not None

    # Recipients do not share a conversation, so they cannot see
    # each other or the list.
    assert len(conversation_ids) == 2

    # One send produces one shared send id across all rows.
    rows = (
        await db_session.execute(
            select(BroadcastMessage).where(
                BroadcastMessage.send_id == result["send_id"]
            )
        )
    ).scalars().all()

    assert len(rows) == 2
    assert {row.recipient_id for row in rows} == {bob_id, carol_id}
    assert {row.message_id for row in rows} == {
        message.id for _, message in result["deliveries"]
    }
    assert {row.broadcast_list_id for row in rows} == {
        created["broadcast_list"].id
    }


async def test_broadcast_skips_recipient_who_is_no_longer_a_contact(
    api_client,
    db_session,
):
    alice = await register_and_login(
        api_client,
        "+237699300474",
        "broadcast_skip_alice",
    )
    bob = await register_user(
        api_client,
        "+237699300475",
        "broadcast_skip_bob",
    )
    carol = await register_user(
        api_client,
        "+237699300476",
        "broadcast_skip_carol",
    )

    alice_id = uuid.UUID(alice["id"])
    bob_id = uuid.UUID(bob["id"])
    carol_id = uuid.UUID(carol["id"])

    # Only Bob is Alice's contact.
    await add_contact(api_client, "+237699300475")

    owner = await get_user(db_session, alice_id)

    created = await BroadcastListService.create_list(
        db_session,
        owner=owner,
        name="Mixed",
        recipient_ids=[bob_id],
    )
    list_id = created["broadcast_list"].id

    # Put a non-contact on the list directly, as if Carol had been
    # a contact when she was added and was removed afterwards.
    await BroadcastRecipientRepository.add_many(
        db_session,
        broadcast_list_id=list_id,
        recipient_ids=[carol_id],
    )

    result = await BroadcastMessageService.send_broadcast(
        db_session,
        owner=owner,
        broadcast_list_id=list_id,
        content="Hello",
    )

    # Bob still receives it. Carol is skipped.
    assert [rid for rid, _ in result["deliveries"]] == [bob_id]
    assert result["skipped_user_ids"] == [carol_id]

    rows = (
        await db_session.execute(
            select(BroadcastMessage).where(
                BroadcastMessage.send_id == result["send_id"]
            )
        )
    ).scalars().all()

    assert [row.recipient_id for row in rows] == [bob_id]


async def test_broadcast_skips_blocked_recipient_without_stopping_others(
    api_client,
    db_session,
):
    alice = await register_and_login(
        api_client,
        "+237699300477",
        "broadcast_block_alice",
    )
    bob = await register_user(
        api_client,
        "+237699300478",
        "broadcast_block_bob",
    )
    carol = await register_user(
        api_client,
        "+237699300479",
        "broadcast_block_carol",
    )

    alice_id = uuid.UUID(alice["id"])
    bob_id = uuid.UUID(bob["id"])
    carol_id = uuid.UUID(carol["id"])

    await add_contact(api_client, "+237699300478")
    await add_contact(api_client, "+237699300479")

    # Bob blocks Alice, then Alice logs back in.
    await login_user(api_client, "+237699300478")

    block_response = await api_client.post(
        "/api/v1/blocks",
        json={"blocked_user_id": alice["id"]},
    )
    assert block_response.status_code == 201

    await login_user(api_client, "+237699300477")

    owner = await get_user(db_session, alice_id)

    created = await BroadcastListService.create_list(
        db_session,
        owner=owner,
        name="With a blocker",
        recipient_ids=[bob_id, carol_id],
    )

    result = await BroadcastMessageService.send_broadcast(
        db_session,
        owner=owner,
        broadcast_list_id=created["broadcast_list"].id,
        content="Hello",
    )

    # Carol still receives the message. Bob is skipped.
    assert [rid for rid, _ in result["deliveries"]] == [carol_id]
    assert result["skipped_user_ids"] == [bob_id]

    # Nothing was created for Bob: no conversation, no record.
    low_id, high_id = sorted([alice_id, bob_id])

    assert (
        await ConversationRepository.get_direct_by_pair(
            db_session,
            low_id,
            high_id,
        )
        is None
    )

    bob_rows = (
        await db_session.execute(
            select(BroadcastMessage).where(
                BroadcastMessage.recipient_id == bob_id
            )
        )
    ).scalars().all()

    assert bob_rows == []


async def test_broadcast_rejects_invalid_requests(
    api_client,
    db_session,
):
    alice = await register_and_login(
        api_client,
        "+237699300480",
        "broadcast_invalid_alice",
    )
    bob = await register_user(
        api_client,
        "+237699300481",
        "broadcast_invalid_bob",
    )

    alice_id = uuid.UUID(alice["id"])
    bob_id = uuid.UUID(bob["id"])

    await add_contact(api_client, "+237699300481")

    owner = await get_user(db_session, alice_id)
    intruder = await get_user(db_session, bob_id)

    empty_list = await BroadcastListService.create_list(
        db_session,
        owner=owner,
        name="Empty",
        recipient_ids=[],
    )

    full_list = await BroadcastListService.create_list(
        db_session,
        owner=owner,
        name="Full",
        recipient_ids=[bob_id],
    )

    # A list with no recipients cannot be sent to.
    with pytest.raises(EmptyBroadcastListError):
        await BroadcastMessageService.send_broadcast(
            db_session,
            owner=owner,
            broadcast_list_id=empty_list["broadcast_list"].id,
            content="Hello",
        )

    # Blank and overlong text are rejected before any delivery.
    for bad_content in ("", "   ", "x" * 10001):
        with pytest.raises(InvalidMessageError):
            await BroadcastMessageService.send_broadcast(
                db_session,
                owner=owner,
                broadcast_list_id=full_list["broadcast_list"].id,
                content=bad_content,
            )

    # Another user cannot send to Alice's list.
    with pytest.raises(BroadcastListNotFoundError):
        await BroadcastMessageService.send_broadcast(
            db_session,
            owner=intruder,
            broadcast_list_id=full_list["broadcast_list"].id,
            content="Hello",
        )

    # None of those attempts delivered anything.
    all_rows = (
        await db_session.execute(select(BroadcastMessage))
    ).scalars().all()

    assert all_rows == []