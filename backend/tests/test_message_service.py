import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from app.models.attachment import Attachment
from app.models.conversation import Conversation
from app.models.conversation_member import ConversationMember
from app.models.message import Message
from app.models.message_attachment import MessageAttachment
from app.models.user import User
from app.models.user_block import UserBlock
from app.repositories.conversation_member_repository import (
    ConversationMemberRepository,
)
from app.services.conversation_service import BlockedUserError
from app.services.message_service import (
    ConversationAccessError,
    InvalidMessageError,
    MessageNotFoundError,
    MessageOwnershipError,
    MessageService,
)
from app.services.user_block_service import UserBlockService
from tests.helpers import register_and_login, register_user


async def create_test_attachment(
    db_session,
    *,
    owner_id: uuid.UUID,
    status: str = "ready",
    file_name: str = "photo.jpg",
) -> Attachment:
    attachment = Attachment(
        uploaded_by_user_id=owner_id,
        storage_provider="supabase",
        bucket="nextext-media",
        storage_key=f"test/{uuid.uuid4()}.jpg",
        file_name=file_name,
        mime_type="image/jpeg",
        media_type="image",
        size_bytes=1024,
        status=status,
    )

    db_session.add(attachment)
    await db_session.flush()

    return attachment


async def create_forwarding_test_setup(
    api_client,
    db_session,
    *,
    suffix: str,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone=f"+237699300{int(suffix):03d}",
        bob_phone=f"+237699301{int(suffix):03d}",
        alice_username=f"forward_alice_{suffix}",
        bob_username=f"forward_bob_{suffix}",
    )

    charlie_phone = f"+237699302{int(suffix):03d}"

    charlie_data = await register_user(
        api_client,
        charlie_phone,
        f"forward_charlie_{suffix}",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": charlie_phone},
    )
    assert contact_response.status_code == 201

    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )
    assert alice is not None

    return alice, conversation_id, uuid.UUID(charlie_data["id"])

async def test_active_member_can_send_message(api_client, db_session):
    # 1. Create Alice and authenticate her.
    alice_data = await register_and_login(
        api_client,
        "+237699300041",
        "service_alice",
    )

    # 2. Register Bob.
    bob_data = await register_user(
        api_client,
        "+237699300042",
        "service_bob",
    )

    # 3. Alice adds Bob as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300042"},
    )

    assert contact_response.status_code == 201

    # 4. Alice creates a direct conversation with Bob.
    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob_data["id"]},
    )

    assert conversation_response.status_code == 200

    conversation_id = uuid.UUID(conversation_response.json()["id"])

    # 5. Retrieve Alice's database user object.
    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )

    assert alice is not None

    # 6. Call the service directly.
    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="  Hello Bob!  ",
    )

    # 7. Verify the returned message.
    assert isinstance(message, Message)
    assert message.conversation_id == conversation_id
    assert message.sender_id == alice.id
    assert message.content == "Hello Bob!"
    assert message.id is not None
    assert message.created_at is not None

async def test_recipient_can_mark_message_as_delivered(
    api_client,
    db_session,
):
    # 1. Create Alice and authenticate her.
    alice_data = await register_and_login(
        api_client,
        "+237699300051",
        "delivery_alice",
    )

    # 2. Register Bob.
    bob_data = await register_user(
        api_client,
        "+237699300052",
        "delivery_bob",
    )

    # 3. Alice adds Bob as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300052"},
    )
    assert contact_response.status_code == 201

    # 4. Create their direct conversation.
    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob_data["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = uuid.UUID(conversation_response.json()["id"])

    # 5. Retrieve both database users.
    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )
    bob = await db_session.get(
        User,
        uuid.UUID(bob_data["id"]),
    )

    assert alice is not None
    assert bob is not None

    # 6. Alice sends Bob a message.
    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Hello Bob!",
    )

    # 7. Bob acknowledges delivery.
    receipt = await MessageService.mark_message_delivered(
        db_session,
        message_id=message.id,
        user=bob,
    )

    assert receipt is not None
    assert receipt.message_id == message.id
    assert receipt.user_id == bob.id
    assert receipt.delivered_at is not None
    assert receipt.read_at is None

    original_delivery_time = receipt.delivered_at

    # 8. Repeated acknowledgement must preserve the timestamp.
    receipt = await MessageService.mark_message_delivered(
        db_session,
        message_id=message.id,
        user=bob,
    )

    assert receipt.delivered_at == original_delivery_time

async def test_active_member_can_reply_to_message(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300301",
        bob_phone="+237699300302",
        alice_username="reply_alice",
        bob_username="reply_bob",
    )

    alice = await db_session.get(User, uuid.UUID(alice_data["id"]))
    assert alice is not None

    # Create the original message.
    original_message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Are you coming to the meeting?",
    )

    # Reply to the original message.
    reply = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Yes, I'll be there.",
        reply_to_message_id=original_message.id,
    )

    # Verify the reply reference.
    assert reply.reply_to_message_id == original_message.id

    # Verify the original message was loaded.
    assert reply.reply_to_message is not None
    assert reply.reply_to_message.id == original_message.id
    assert reply.reply_to_message.content == (
        "Are you coming to the meeting?"
    )


async def test_cannot_reply_to_message_in_another_conversation(
    api_client,
    db_session,
):
    # Create Alice's first conversation.
    alice_data, first_conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300311",
        bob_phone="+237699300312",
        alice_username="cross_reply_alice",
        bob_username="cross_reply_bob",
    )

    # Create Alice's second conversation.
    # Register Charlie.
    charlie_data = await register_user(
        api_client,
        "+237699300313",
        "cross_reply_charlie",
    )

    # Alice adds Charlie as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300313"},
    )

    assert contact_response.status_code == 201

    # Alice creates a second direct conversation.
    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": charlie_data["id"]},
    )

    assert conversation_response.status_code == 200

    second_conversation_id = uuid.UUID(
        conversation_response.json()["id"]
    )

    alice = await db_session.get(User, uuid.UUID(alice_data["id"]))
    assert alice is not None

    # Create a message in the first conversation.
    original_message = await MessageService.send_message(
        db_session,
        conversation_id=first_conversation_id,
        sender=alice,
        content="This belongs to another conversation.",
    )

    # Attempt to reply to it from the second conversation.
    with pytest.raises(MessageNotFoundError):
        await MessageService.send_message(
            db_session,
            conversation_id=second_conversation_id,
            sender=alice,
            content="Trying to reply across conversations.",
            reply_to_message_id=original_message.id,
        )



async def test_non_member_cannot_send_message(api_client, db_session):
    # 1. Alice creates a conversation with Bob.
    await register_and_login(
        api_client,
        "+237699300051",
        "service_alice2",
    )

    bob_data = await register_user(
        api_client,
        "+237699300052",
        "service_bob2",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300052"},
    )

    assert contact_response.status_code == 201

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob_data["id"]},
    )

    assert conversation_response.status_code == 200

    conversation_id = uuid.UUID(conversation_response.json()["id"])

    # 2. Register Charlie and authenticate him.
    charlie_data = await register_and_login(
        api_client,
        "+237699300053",
        "service_charlie",
    )

    charlie = await db_session.get(
        User,
        uuid.UUID(charlie_data["id"]),
    )

    assert charlie is not None

    # 3. Charlie attempts to send a message.
    with pytest.raises(ConversationAccessError):
        await MessageService.send_message(
            db_session,
            conversation_id=conversation_id,
            sender=charlie,
            content="I am not a member.",
        )

async def test_former_member_can_send_message(api_client, db_session):
    # 1. Alice creates a conversation with Bob.
    alice_data = await register_and_login(
        api_client,
        "+237699300061",
        "service_alice3",
    )

    bob_data = await register_user(
        api_client,
        "+237699300062",
        "service_bob3",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300062"},
    )

    assert contact_response.status_code == 201

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob_data["id"]},
    )

    assert conversation_response.status_code == 200

    conversation_id = uuid.UUID(conversation_response.json()["id"])

    # 2. Alice leaves the conversation by deleting it.
    delete_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}"
    )

    assert delete_response.status_code == 204

    # 3. Retrieve Alice's database user object.
    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )

    assert alice is not None

    # 4. Alice sends a message after leaving.
    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="I'm back!",
    )

    # 5. Sending should succeed.
    assert message.content == "I'm back!"
    assert message.sender_id == alice.id
    assert message.conversation_id == conversation_id
    alice_membership = (
        await ConversationMemberRepository.get_membership(
            db_session,
            conversation_id,
            alice.id,
        )
    )

    bob_membership = (
        await ConversationMemberRepository.get_membership(
            db_session,
            conversation_id,
            uuid.UUID(bob_data["id"]),
        )
    )

    assert alice_membership is not None
    assert alice_membership.left_at is None

    assert bob_membership is not None
    assert bob_membership.left_at is None

@pytest.mark.parametrize(
    "content",
    [None, "", "   "],
)
async def test_invalid_message_content_is_rejected(
    api_client,
    db_session,
    content,
):
    # 1. Create Alice and authenticate her.
    alice_data = await register_and_login(
        api_client,
        "+237699300071",
        "service_alice4",
    )

    # 2. Register Bob.
    bob_data = await register_user(
        api_client,
        "+237699300072",
        "service_bob4",
    )

    # 3. Alice adds Bob as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300072"},
    )

    assert contact_response.status_code == 201

    # 4. Create their direct conversation.
    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob_data["id"]},
    )

    assert conversation_response.status_code == 200

    conversation_id = uuid.UUID(conversation_response.json()["id"])

    # 5. Retrieve Alice's database user object.
    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )

    assert alice is not None

    # 6. Attempt to send invalid content.
    with pytest.raises(InvalidMessageError):
        await MessageService.send_message(
            db_session,
            conversation_id=conversation_id,
            sender=alice,
            content=content,
        )

async def create_test_conversation(
    api_client,
    *,
    alice_phone: str,
    bob_phone: str,
    alice_username: str,
    bob_username: str,
):
    alice_data = await register_and_login(
        api_client,
        alice_phone,
        alice_username,
    )

    bob_data = await register_user(
        api_client,
        bob_phone,
        bob_username,
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": bob_phone},
    )

    assert contact_response.status_code == 201

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob_data["id"]},
    )

    assert conversation_response.status_code == 200

    return (
        alice_data,
        uuid.UUID(conversation_response.json()["id"]),
    )


async def test_active_member_can_add_message_reaction(
    api_client,
    db_session,
):
    # 1. Create Alice and a direct conversation with Bob.
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300091",
        bob_phone="+237699300092",
        alice_username="reaction_alice",
        bob_username="reaction_bob",
    )

    # 2. Retrieve Alice's database user.
    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )

    assert alice is not None

    # 3. Alice sends a message.
    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Hello Bob!",
    )

    # 4. Alice reacts to her message.
    returned_message, reactions = (
        await MessageService.toggle_message_reaction(
            db_session,
            conversation_id=conversation_id,
            message_id=message.id,
            user=alice,
            emoji="❤️",
        )
    )

    # 5. Verify the message.
    assert returned_message.id == message.id

    # 6. Verify the reaction.
    assert len(reactions) == 1
    assert reactions[0].message_id == message.id
    assert reactions[0].user_id == alice.id
    assert reactions[0].emoji == "❤️"

async def test_message_history_only_returns_messages_from_requested_conversation(
    api_client,
    db_session,
):
    # 1. Create Alice's direct conversation with Bob.
    alice_data, bob_conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300701",
        bob_phone="+237699300702",
        alice_username="history_isolation_alice",
        bob_username="history_isolation_bob",
    )

    # 2. Register Charlie.
    charlie_data = await register_user(
        api_client,
        "+237699300703",
        "history_isolation_charlie",
    )

    # 3. Alice adds Charlie as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300703"},
    )
    assert contact_response.status_code == 201

    # 4. Create Alice's separate direct conversation with Charlie.
    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": charlie_data["id"]},
    )
    assert conversation_response.status_code == 200

    charlie_conversation_id = uuid.UUID(
        conversation_response.json()["id"]
    )

    assert bob_conversation_id != charlie_conversation_id

    # 5. Retrieve Alice.
    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )
    assert alice is not None

    # 6. Send different messages in both conversations.
    bob_message = await MessageService.send_message(
        db_session,
        conversation_id=bob_conversation_id,
        sender=alice,
        content="Private message for Bob",
    )

    charlie_message = await MessageService.send_message(
        db_session,
        conversation_id=charlie_conversation_id,
        sender=alice,
        content="Private message for Charlie",
    )

    # 7. Retrieve Bob's conversation history.
    bob_history = await MessageService.get_message_history(
        db_session,
        conversation_id=bob_conversation_id,
        sender=alice,
    )

    # 8. Retrieve Charlie's conversation history.
    charlie_history = await MessageService.get_message_history(
        db_session,
        conversation_id=charlie_conversation_id,
        sender=alice,
    )

    # 9. Each conversation must contain only its own messages.
    assert [message.id for message in bob_history.messages] == [
        bob_message.id,
    ]

    assert [message.id for message in charlie_history.messages] == [
        charlie_message.id,
    ]


async def test_selecting_same_emoji_removes_message_reaction(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300093",
        bob_phone="+237699300094",
        alice_username="remove_reaction_alice",
        bob_username="remove_reaction_bob",
    )

    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )

    assert alice is not None

    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Testing reaction removal",
    )

    # First selection: add the reaction.
    await MessageService.toggle_message_reaction(
        db_session,
        conversation_id=conversation_id,
        message_id=message.id,
        user=alice,
        emoji="❤️",
    )

    # Second selection: remove the same reaction.
    _, reactions = await MessageService.toggle_message_reaction(
        db_session,
        conversation_id=conversation_id,
        message_id=message.id,
        user=alice,
        emoji="❤️",
    )

    assert reactions == []



async def test_selecting_different_emoji_updates_message_reaction(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300095",
        bob_phone="+237699300096",
        alice_username="update_reaction_alice",
        bob_username="update_reaction_bob",
    )

    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )

    assert alice is not None

    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Testing reaction updates",
    )

    # First selection: add a heart.
    await MessageService.toggle_message_reaction(
        db_session,
        conversation_id=conversation_id,
        message_id=message.id,
        user=alice,
        emoji="❤️",
    )

    # Second selection: change the heart to a laughing emoji.
    _, reactions = await MessageService.toggle_message_reaction(
        db_session,
        conversation_id=conversation_id,
        message_id=message.id,
        user=alice,
        emoji="😂",
    )

    assert len(reactions) == 1
    assert reactions[0].emoji == "😂"
    assert reactions[0].user_id == alice.id



async def test_different_users_can_react_to_same_message(
    api_client,
    db_session,
):
    alice_data = await register_and_login(
        api_client,
        "+237699300097",
        "multiple_reaction_alice",
    )

    bob_data = await register_user(
        api_client,
        "+237699300098",
        "multiple_reaction_bob",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300098"},
    )
    assert contact_response.status_code == 201

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob_data["id"]},
    )
    assert conversation_response.status_code == 200

    conversation_id = uuid.UUID(
        conversation_response.json()["id"]
    )

    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )

    bob = await db_session.get(
        User,
        uuid.UUID(bob_data["id"]),
    )

    assert alice is not None
    assert bob is not None

    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Both users can react!",
    )

    await MessageService.toggle_message_reaction(
        db_session,
        conversation_id=conversation_id,
        message_id=message.id,
        user=alice,
        emoji="❤️",
    )

    _, reactions = await MessageService.toggle_message_reaction(
        db_session,
        conversation_id=conversation_id,
        message_id=message.id,
        user=bob,
        emoji="😂",
    )

    assert len(reactions) == 2

    reactions_by_user = {
        reaction.user_id: reaction.emoji
        for reaction in reactions
    }

    assert reactions_by_user[alice.id] == "❤️"
    assert reactions_by_user[bob.id] == "😂"


async def test_non_member_cannot_react_to_message(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300099",
        bob_phone="+237699300100",
        alice_username="access_alice",
        bob_username="access_bob",
    )

    charlie_data = await register_and_login(
        api_client,
        "+237699300101",
        "access_charlie",
    )

    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )

    charlie = await db_session.get(
        User,
        uuid.UUID(charlie_data["id"]),
    )

    assert alice is not None
    assert charlie is not None

    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Private conversation",
    )

    with pytest.raises(ConversationAccessError):
        await MessageService.toggle_message_reaction(
            db_session,
            conversation_id=conversation_id,
            message_id=message.id,
            user=charlie,
            emoji="😂",
        )


async def test_cannot_react_to_deleted_message(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300102",
        bob_phone="+237699300103",
        alice_username="deleted_reaction_alice",
        bob_username="deleted_reaction_bob",
    )

    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )

    assert alice is not None

    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="This message will be deleted",
    )

    # Delete the message first.
    await MessageService.delete_message(
        db_session,
        conversation_id=conversation_id,
        message_id=message.id,
        sender=alice,
    )

    # Attempting to react should fail.
    with pytest.raises(MessageNotFoundError):
        await MessageService.toggle_message_reaction(
            db_session,
            conversation_id=conversation_id,
            message_id=message.id,
            user=alice,
            emoji="❤️",
        )


async def test_active_member_can_retrieve_message_history(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300081",
        bob_phone="+237699300082",
        alice_username="history_alice",
        bob_username="history_bob",
    )

    alice = await db_session.get(User, uuid.UUID(alice_data["id"]))
    assert alice is not None

    first_message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="First message",
    )

    second_message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Second message",
    )

    first_message.created_at = datetime(
        2026, 12, 5, 10, 30, 1, tzinfo=UTC
    )
    second_message.created_at = datetime(
        2026, 12, 5, 10, 30, 2, tzinfo=UTC
    )

    await db_session.flush()

    # Alice reacts to the first message.
    await MessageService.toggle_message_reaction(
        db_session,
        conversation_id=conversation_id,
        message_id=first_message.id,
        user=alice,
        emoji="❤️",
    )

    # Retrieve message history.
    history = await MessageService.get_message_history(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
    )

    assert len(history.messages) == 2
    assert [message.content for message in history.messages] == [
        "First message",
        "Second message",
    ]
        # The first message should include its reaction.
    assert len(history.messages[0].reactions) == 1
    assert history.messages[0].reactions[0].user_id == alice.id
    assert history.messages[0].reactions[0].emoji == "❤️"

    # The second message should have no reactions.
    assert history.messages[1].reactions == []
    
async def test_message_history_pagination(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300091",
        bob_phone="+237699300092",
        alice_username="pagination_alice",
        bob_username="pagination_bob",
    )

    alice = await db_session.get(User, uuid.UUID(alice_data["id"]))
    assert alice is not None

    created_messages = []

    # Create five messages with distinct timestamps.
    for number in range(1, 6):
        message = await MessageService.send_message(
            db_session,
            conversation_id=conversation_id,
            sender=alice,
            content=f"Message {number}",
        )

        message.created_at = datetime(
            2026, 12, 5, 10, 30, number, tzinfo=UTC
        )

        await db_session.flush()
        created_messages.append(message)

    # Retrieve the newest two messages.
    first_page = await MessageService.get_message_history(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        limit=2,
    )

    assert [message.id for message in first_page.messages] == [
        created_messages[3].id,
        created_messages[4].id,
    ]
    assert first_page.has_more is True
    assert first_page.next_cursor is not None

    # Retrieve the next two older messages.
    second_page = await MessageService.get_message_history(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        limit=2,
        cursor=first_page.next_cursor,
    )

    assert [message.id for message in second_page.messages] == [
        created_messages[1].id,
        created_messages[2].id,
    ]
    assert second_page.has_more is True
    assert second_page.next_cursor is not None

    # Retrieve the final remaining message.
    third_page = await MessageService.get_message_history(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        limit=2,
        cursor=second_page.next_cursor,
    )

    assert [message.id for message in third_page.messages] == [
        created_messages[0].id,
    ]
    assert third_page.has_more is False
    assert third_page.next_cursor is None

async def test_message_history_handles_identical_timestamps(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300101",
        bob_phone="+237699300102",
        alice_username="timestamp_alice",
        bob_username="timestamp_bob",
    )

    alice = await db_session.get(User, uuid.UUID(alice_data["id"]))
    assert alice is not None

    timestamp = datetime(2026, 12, 5, 10, 30, tzinfo=UTC)

    messages = []

    for number in range(1, 5):
        message = Message(
            id=uuid.UUID(int=number),
            conversation_id=conversation_id,
            sender_id=alice.id,
            content=f"Message {number}",
            created_at=timestamp,
        )

        db_session.add(message)
        messages.append(message)

    await db_session.flush()

    first_page = await MessageService.get_message_history(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        limit=2,
    )

    assert [message.id for message in first_page.messages] == [
        messages[2].id,
        messages[3].id,
    ]

    assert first_page.has_more is True

    second_page = await MessageService.get_message_history(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        limit=2,
        cursor=first_page.next_cursor,
    )

    assert [message.id for message in second_page.messages] == [
        messages[0].id,
        messages[1].id,
    ]

    assert second_page.has_more is False
    
async def test_invalid_message_history_cursor_is_rejected(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300111",
        bob_phone="+237699300112",
        alice_username="cursor_alice",
        bob_username="cursor_bob",
    )

    alice = await db_session.get(User, uuid.UUID(alice_data["id"]))
    assert alice is not None

    with pytest.raises(InvalidMessageError, match="Invalid message cursor"):
        await MessageService.get_message_history(
            db_session,
            conversation_id=conversation_id,
            sender=alice,
            cursor="invalid-cursor",
        )

async def test_non_member_cannot_retrieve_message_history(
    api_client,
    db_session,
):
    _, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300121",
        bob_phone="+237699300122",
        alice_username="history_owner",
        bob_username="history_bob2",
    )

    charlie_data = await register_and_login(
        api_client,
        "+237699300123",
        "history_charlie",
    )

    charlie = await db_session.get(
        User,
        uuid.UUID(charlie_data["id"]),
    )

    assert charlie is not None

    with pytest.raises(ConversationAccessError):
        await MessageService.get_message_history(
            db_session,
            conversation_id=conversation_id,
            sender=charlie,
        )

async def test_former_member_cannot_retrieve_message_history(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300131",
        bob_phone="+237699300132",
        alice_username="former_alice",
        bob_username="former_bob",
    )

    delete_response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}"
    )

    assert delete_response.status_code == 204

    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )

    assert alice is not None

    with pytest.raises(ConversationAccessError):
        await MessageService.get_message_history(
            db_session,
            conversation_id=conversation_id,
            sender=alice,
        )


async def test_active_member_can_delete_own_message(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300201",
        bob_phone="+237699300202",
        alice_username="delete_alice",
        bob_username="delete_bob",
    )

    alice = await db_session.get(User, uuid.UUID(alice_data["id"]))
    assert alice is not None

    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="This message will be deleted.",
    )

    deleted_message = await MessageService.delete_message(
        db_session,
        conversation_id=conversation_id,
        message_id=message.id,
        sender=alice,
    )

    assert deleted_message.id == message.id
    assert deleted_message.deleted_at is not None

    # Confirm the record still exists in PostgreSQL.
    stored_message = await db_session.get(Message, message.id)

    assert stored_message is not None
    assert stored_message.deleted_at is not None


async def test_member_cannot_delete_another_users_message(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300211",
        bob_phone="+237699300212",
        alice_username="owner_alice",
        bob_username="owner_bob",
    )

    alice = await db_session.get(User, uuid.UUID(alice_data["id"]))
    assert alice is not None

    # Retrieve Bob using the username created by the helper.
    from sqlalchemy import select

    result = await db_session.execute(
        select(User).where(User.username == "owner_bob")
    )
    bob = result.scalar_one()

    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Alice's private message.",
    )

    with pytest.raises(MessageOwnershipError):
        await MessageService.delete_message(
            db_session,
            conversation_id=conversation_id,
            message_id=message.id,
            sender=bob,
        )


async def test_non_member_cannot_delete_message(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300221",
        bob_phone="+237699300222",
        alice_username="delete_owner",
        bob_username="delete_bob2",
    )

    alice = await db_session.get(User, uuid.UUID(alice_data["id"]))
    assert alice is not None

    charlie_data = await register_and_login(
        api_client,
        "+237699300223",
        "delete_charlie",
    )

    charlie = await db_session.get(
        User,
        uuid.UUID(charlie_data["id"]),
    )
    assert charlie is not None

    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="A message in Alice's conversation.",
    )

    with pytest.raises(ConversationAccessError):
        await MessageService.delete_message(
            db_session,
            conversation_id=conversation_id,
            message_id=message.id,
            sender=charlie,
        )


async def test_former_member_cannot_delete_message(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300231",
        bob_phone="+237699300232",
        alice_username="former_delete_alice",
        bob_username="former_delete_bob",
    )

    alice = await db_session.get(User, uuid.UUID(alice_data["id"]))
    assert alice is not None

    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="A message before leaving.",
    )

    response = await api_client.delete(
        f"/api/v1/conversations/{conversation_id}"
    )
    assert response.status_code == 204

    with pytest.raises(ConversationAccessError):
        await MessageService.delete_message(
            db_session,
            conversation_id=conversation_id,
            message_id=message.id,
            sender=alice,
        )


async def test_message_cannot_be_deleted_twice(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300241",
        bob_phone="+237699300242",
        alice_username="double_delete_alice",
        bob_username="double_delete_bob",
    )

    alice = await db_session.get(User, uuid.UUID(alice_data["id"]))
    assert alice is not None

    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Delete me once.",
    )

    await MessageService.delete_message(
        db_session,
        conversation_id=conversation_id,
        message_id=message.id,
        sender=alice,
    )

    with pytest.raises(MessageNotFoundError):
        await MessageService.delete_message(
            db_session,
            conversation_id=conversation_id,
            message_id=message.id,
            sender=alice,
        )


async def test_cannot_reply_to_deleted_message(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300321",
        bob_phone="+237699300322",
        alice_username="deleted_reply_alice",
        bob_username="deleted_reply_bob",
    )

    alice = await db_session.get(User, uuid.UUID(alice_data["id"]))
    assert alice is not None

    # Create the original message.
    original_message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="This message will be deleted.",
    )

    # Delete the original message.
    await MessageService.delete_message(
        db_session,
        conversation_id=conversation_id,
        message_id=original_message.id,
        sender=alice,
    )

    # Attempt to reply to the deleted message.
    with pytest.raises(MessageNotFoundError):
        await MessageService.send_message(
            db_session,
            conversation_id=conversation_id,
            sender=alice,
            content="I am trying to reply to a deleted message.",
            reply_to_message_id=original_message.id,
        )


async def test_existing_reply_hides_original_content_after_deletion(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300331",
        bob_phone="+237699300332",
        alice_username="reply_delete_alice",
        bob_username="reply_delete_bob",
    )

    alice = await db_session.get(User, uuid.UUID(alice_data["id"]))
    assert alice is not None

    # Create the original message.
    original_message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="This original message will be deleted.",
    )

    # Create a reply to the original message.
    reply = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="This reply should remain visible.",
        reply_to_message_id=original_message.id,
    )

    # Delete the original message after the reply exists.
    await MessageService.delete_message(
        db_session,
        conversation_id=conversation_id,
        message_id=original_message.id,
        sender=alice,
    )

    # Retrieve conversation history.
    history = await MessageService.get_message_history(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
    )

    # The original message should be excluded.
    assert all(
        message.id != original_message.id
        for message in history.messages
    )

    # The reply should remain in history.
    stored_reply = next(
        message
        for message in history.messages
        if message.id == reply.id
    )

    assert stored_reply.content == "This reply should remain visible."

    # The original message preview should be redacted.
    assert stored_reply.reply_to_message is not None
    assert stored_reply.reply_to_message.deleted_at is not None
    assert stored_reply.reply_to_message.content is None

async def test_non_member_cannot_mark_message_as_delivered(
    api_client,
    db_session,
):
    # 1. Create Alice's conversation with Bob.
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300561",
        bob_phone="+237699300562",
        alice_username="delivery_owner",
        bob_username="delivery_bob2",
    )

    # 2. Register Charlie, who isn't a conversation member.
    charlie_data = await register_user(
        api_client,
        "+237699300563",
        "delivery_charlie",
    )

    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )
    charlie = await db_session.get(
        User,
        uuid.UUID(charlie_data["id"]),
    )

    assert alice is not None
    assert charlie is not None

    # 3. Alice sends Bob a message.
    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="This message is for Bob.",
    )

    # 4. Charlie attempts to acknowledge it.
    with pytest.raises(ConversationAccessError):
        await MessageService.mark_message_delivered(
            db_session,
            message_id=message.id,
            user=charlie,
        )
async def test_sender_cannot_mark_own_message_as_delivered(
    api_client,
    db_session,
):
    # 1. Create Alice's conversation with Bob.
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300571",
        bob_phone="+237699300572",
        alice_username="sender_delivery_alice",
        bob_username="sender_delivery_bob",
    )

    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )
    assert alice is not None

    # 2. Alice sends a message.
    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="My own message.",
    )

    # 3. Alice attempts to acknowledge her own message.
    with pytest.raises(MessageNotFoundError):
        await MessageService.mark_message_delivered(
            db_session,
            message_id=message.id,
            user=alice,
        )
async def test_recipient_can_mark_message_as_read(
    api_client,
    db_session,
):
    from sqlalchemy import select

    from app.models.conversation_member import ConversationMember

    # 1. Create Alice and authenticate her.
    alice_data = await register_and_login(
        api_client,
        "+237699300061",
        "read_alice",
    )

    # 2. Register Bob.
    bob_data = await register_user(
        api_client,
        "+237699300062",
        "read_bob",
    )

    # 3. Alice adds Bob as a contact.
    response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300062"},
    )
    assert response.status_code == 201

    # 4. Create their direct conversation.
    response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob_data["id"]},
    )
    assert response.status_code == 200

    conversation_id = uuid.UUID(response.json()["id"])

    # 5. Retrieve both users.
    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )
    bob = await db_session.get(
        User,
        uuid.UUID(bob_data["id"]),
    )

    assert alice is not None
    assert bob is not None

    # 6. Alice sends Bob a message.
    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Hello Bob!",
    )

    # 7. Bob acknowledges delivery first.
    delivered_receipt = await MessageService.mark_message_delivered(
        db_session,
        message_id=message.id,
        user=bob,
    )

    assert delivered_receipt.delivered_at is not None

    # 8. Bob marks the message as read.
    receipt = await MessageService.mark_message_read(
        db_session,
        message_id=message.id,
        user=bob,
    )

    assert receipt.read_at is not None
    assert receipt.delivered_at is not None

    original_read_time = receipt.read_at

    # 9. Verify the conversation-level read position.
    result = await db_session.execute(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conversation_id,
            ConversationMember.user_id == bob.id,
        )
    )

    membership = result.scalar_one()

    assert membership.last_read_at == receipt.read_at

    # 10. Repeated acknowledgement must preserve the timestamp.
    receipt = await MessageService.mark_message_read(
        db_session,
        message_id=message.id,
        user=bob,
    )

    assert receipt.read_at == original_read_time
    assert membership.last_read_at == original_read_time
    
async def test_message_read_before_delivery_also_marks_it_delivered(
    api_client,
    db_session,
):
    # 1. Create Alice and Bob with a direct conversation.
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300071",
        bob_phone="+237699300072",
        alice_username="read_before_delivery_alice",
        bob_username="read_before_delivery_bob",
    )

    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )

    from sqlalchemy import select

    result = await db_session.execute(
        select(User).where(
            User.username == "read_before_delivery_bob"
        )
    )

    bob = result.scalar_one_or_none()

    assert alice is not None
    assert bob is not None

    # 2. Alice sends Bob a message.
    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="This message has not been delivered yet.",
    )

    # 3. Bob reads the message without a prior delivery acknowledgement.
    receipt = await MessageService.mark_message_read(
        db_session,
        message_id=message.id,
        user=bob,
    )

    # 4. Reading must automatically record both delivery and reading.
    assert receipt is not None
    assert receipt.delivered_at is not None
    assert receipt.read_at is not None

async def test_non_member_cannot_mark_message_as_read(
    api_client,
    db_session,
):
    import pytest

    from app.services.message_service import ConversationAccessError

    # 1. Create Alice and Bob's direct conversation.
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300081",
        bob_phone="+237699300082",
        alice_username="read_auth_alice",
        bob_username="read_auth_bob",
    )

    # 2. Register Charlie, who is not part of their conversation.
    charlie_data = await register_user(
        api_client,
        "+237699300083",
        "read_auth_charlie",
    )

    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )
    charlie = await db_session.get(
        User,
        uuid.UUID(charlie_data["id"]),
    )

    assert alice is not None
    assert charlie is not None

    # 3. Alice sends Bob a message.
    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="This message is private.",
    )

    # 4. Charlie attempts to mark it as read.
    with pytest.raises(ConversationAccessError):
        await MessageService.mark_message_read(
            db_session,
            message_id=message.id,
            user=charlie,
        )

async def test_sender_cannot_mark_own_message_as_read(
    api_client,
    db_session,
):
    import pytest

    from app.services.message_service import MessageNotFoundError

    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300091",
        bob_phone="+237699300092",
        alice_username="read_sender_alice",
        bob_username="read_sender_bob",
    )

    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )

    assert alice is not None

    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="My own message.",
    )

    with pytest.raises(MessageNotFoundError):
        await MessageService.mark_message_read(
            db_session,
            message_id=message.id,
            user=alice,
        )

async def test_users_cannot_message_each_other_when_either_has_blocked(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300101",
        bob_phone="+237699300102",
        alice_username="block_alice",
        bob_username="block_bob",
    )

    alice = await db_session.get(User, uuid.UUID(alice_data["id"]))
    conversation = await db_session.get(Conversation, conversation_id)

    assert alice is not None
    assert conversation is not None

    bob_id = (
        conversation.user_high_id
        if conversation.user_low_id == alice.id
        else conversation.user_low_id
    )

    # Create an original message before blocking.
    original_message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="This message must survive blocking.",
    )

    # Alice blocks Bob.
    alice_block = UserBlock(
        blocker_id=alice.id,
        blocked_user_id=bob_id,
    )
    db_session.add(alice_block)
    await db_session.flush()

    # Alice cannot send a message to Bob.
    with pytest.raises(BlockedUserError):
        await MessageService.send_message(
            db_session,
            conversation_id=conversation_id,
            sender=alice,
            content="This should be rejected.",
        )

    # Remove Alice's block.
    await db_session.delete(alice_block)
    await db_session.flush()

    # Bob blocks Alice instead.
    bob_block = UserBlock(
        blocker_id=bob_id,
        blocked_user_id=alice.id,
    )
    db_session.add(bob_block)
    await db_session.flush()

    # Alice still cannot send a message to Bob.
    with pytest.raises(BlockedUserError):
        await MessageService.send_message(
            db_session,
            conversation_id=conversation_id,
            sender=alice,
            content="This should also be rejected.",
        )

    # Bob unblocks Alice using the actual service.
    await UserBlockService.unblock_user(
        db_session,
        blocker_id=bob_id,
        blocked_user_id=alice.id,
    )

    # Alice can send a message again.
    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Messaging works again after unblocking.",
    )

    assert message.content == "Messaging works again after unblocking."

    # The original message still exists after blocking and unblocking.
    preserved_message = await db_session.get(
        Message,
        original_message.id,
    )

    assert preserved_message is not None
    assert preserved_message.conversation_id == conversation_id
    assert preserved_message.content == "This message must survive blocking."

    # Both users remain active members after blocking and unblocking.
    memberships_result = await db_session.execute(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conversation_id,
        )
    )

    memberships = list(memberships_result.scalars().all())

    assert len(memberships) == 2

    for membership in memberships:
        assert membership.left_at is None

    assert {membership.user_id for membership in memberships} == {
        alice.id,
        bob_id,
    }

async def test_user_cannot_forward_message_to_contact_who_blocked_them(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300111",
        bob_phone="+237699300112",
        alice_username="forward_block_alice",
        bob_username="forward_block_bob",
    )

    # Register Charlie as Alice's forwarding destination.
    charlie_data = await register_user(
        api_client,
        "+237699300113",
        "forward_block_charlie",
    )

    # Alice adds Charlie as a contact.
    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300113"},
    )
    assert contact_response.status_code == 201

    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )

    assert alice is not None

    # Alice creates the original message.
    original_message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="This message must not be forwarded to Charlie.",
    )

    # Charlie blocks Alice.
    db_session.add(
        UserBlock(
            blocker_id=uuid.UUID(charlie_data["id"]),
            blocked_user_id=alice.id,
        )
    )
    await db_session.flush()

    # Alice cannot forward to Charlie.
    with pytest.raises(BlockedUserError):
        await MessageService.forward_message(
            db_session,
            source_conversation_id=conversation_id,
            message_id=original_message.id,
            sender=alice,
            destination_user_id=uuid.UUID(charlie_data["id"]),
        )
        

async def test_member_can_send_attachment_only_message(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300401",
        bob_phone="+237699300402",
        alice_username="media_only_alice",
        bob_username="media_only_bob",
    )

    alice = await db_session.get(User, uuid.UUID(alice_data["id"]))
    assert alice is not None

    attachment = await create_test_attachment(
        db_session,
        owner_id=alice.id,
    )

    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content=None,
        attachment_ids=[attachment.id],
    )

    assert message.content is None
    assert len(message.attachments) == 1
    assert message.attachments[0].attachment_id == attachment.id


async def test_member_can_send_text_with_multiple_attachments(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300411",
        bob_phone="+237699300412",
        alice_username="media_multi_alice",
        bob_username="media_multi_bob",
    )

    alice = await db_session.get(User, uuid.UUID(alice_data["id"]))
    assert alice is not None

    first = await create_test_attachment(
        db_session,
        owner_id=alice.id,
        file_name="first.jpg",
    )
    second = await create_test_attachment(
        db_session,
        owner_id=alice.id,
        file_name="second.jpg",
    )

    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Here are the photos.",
        attachment_ids=[first.id, second.id],
    )

    assert message.content == "Here are the photos."
    assert len(message.attachments) == 2


async def test_message_attachments_preserve_order(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300421",
        bob_phone="+237699300422",
        alice_username="media_order_alice",
        bob_username="media_order_bob",
    )

    alice = await db_session.get(User, uuid.UUID(alice_data["id"]))
    assert alice is not None

    first = await create_test_attachment(
        db_session,
        owner_id=alice.id,
        file_name="first.jpg",
    )
    second = await create_test_attachment(
        db_session,
        owner_id=alice.id,
        file_name="second.jpg",
    )

    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Ordered photos",
        attachment_ids=[second.id, first.id],
    )

    assert [
        link.attachment_id for link in message.attachments
    ] == [second.id, first.id]

    assert [
        link.position for link in message.attachments
    ] == [0, 1]




async def test_member_cannot_send_another_users_attachment(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300431",
        bob_phone="+237699300432",
        alice_username="media_owner_alice",
        bob_username="media_owner_bob",
    )

    alice = await db_session.get(User, uuid.UUID(alice_data["id"]))

    result = await db_session.execute(
        select(User).where(User.phone_number == "+237699300432")
    )
    bob = result.scalar_one_or_none()

    assert alice is not None
    assert bob is not None

    attachment = await create_test_attachment(
        db_session,
        owner_id=bob.id,
    )

    with pytest.raises(
        InvalidMessageError,
        match="attachments are unavailable",
    ):
        await MessageService.send_message(
            db_session,
            conversation_id=conversation_id,
            sender=alice,
            content="This isn't my file.",
            attachment_ids=[attachment.id],
        )




async def test_member_cannot_send_failed_attachment(
    api_client,
    db_session,
):
    alice_data, conversation_id = await create_test_conversation(
        api_client,
        alice_phone="+237699300441",
        bob_phone="+237699300442",
        alice_username="media_failed_alice",
        bob_username="media_failed_bob",
    )

    alice = await db_session.get(User, uuid.UUID(alice_data["id"]))
    assert alice is not None

    attachment = await create_test_attachment(
        db_session,
        owner_id=alice.id,
        status="failed",
    )

    with pytest.raises(
        InvalidMessageError,
        match="attachments are unavailable",
    ):
        await MessageService.send_message(
            db_session,
            conversation_id=conversation_id,
            sender=alice,
            content="Failed upload",
            attachment_ids=[attachment.id],
        )



async def test_forward_attachment_only_message(
    api_client,
    db_session,
):
    alice, conversation_id, charlie_id = (
        await create_forwarding_test_setup(
            api_client,
            db_session,
            suffix="601",
        )
    )

    attachment = await create_test_attachment(
        db_session,
        owner_id=alice.id,
    )

    original = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content=None,
        attachment_ids=[attachment.id],
    )

    forwarded = await MessageService.forward_message(
        db_session,
        source_conversation_id=conversation_id,
        message_id=original.id,
        sender=alice,
        destination_user_id=charlie_id,
    )

    assert forwarded.content is None
    assert forwarded.is_forwarded is True
    assert len(forwarded.attachments) == 1
    assert forwarded.attachments[0].attachment_id == attachment.id
    assert forwarded.attachments[0].attachment.file_name == "photo.jpg"


async def test_forward_message_with_multiple_attachments(
    api_client,
    db_session,
):
    alice, conversation_id, charlie_id = (
        await create_forwarding_test_setup(
            api_client,
            db_session,
            suffix="602",
        )
    )

    first = await create_test_attachment(
        db_session,
        owner_id=alice.id,
        file_name="first.jpg",
    )
    second = await create_test_attachment(
        db_session,
        owner_id=alice.id,
        file_name="second.jpg",
    )

    original = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Here are the photos.",
        attachment_ids=[first.id, second.id],
    )

    forwarded = await MessageService.forward_message(
        db_session,
        source_conversation_id=conversation_id,
        message_id=original.id,
        sender=alice,
        destination_user_id=charlie_id,
    )

    assert forwarded.content == "Here are the photos."
    assert len(forwarded.attachments) == 2
    assert {
        link.attachment_id for link in forwarded.attachments
    } == {first.id, second.id}


async def test_forwarding_preserves_attachment_order(
    api_client,
    db_session,
):
    alice, conversation_id, charlie_id = (
        await create_forwarding_test_setup(
            api_client,
            db_session,
            suffix="603",
        )
    )

    first = await create_test_attachment(
        db_session,
        owner_id=alice.id,
        file_name="first.jpg",
    )
    second = await create_test_attachment(
        db_session,
        owner_id=alice.id,
        file_name="second.jpg",
    )
    third = await create_test_attachment(
        db_session,
        owner_id=alice.id,
        file_name="third.jpg",
    )

    original = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Three photos.",
        attachment_ids=[third.id, first.id, second.id],
    )

    forwarded = await MessageService.forward_message(
        db_session,
        source_conversation_id=conversation_id,
        message_id=original.id,
        sender=alice,
        destination_user_id=charlie_id,
    )

    assert [
        link.attachment_id for link in forwarded.attachments
    ] == [third.id, first.id, second.id]

    assert [
        link.position for link in forwarded.attachments
    ] == [0, 1, 2]


async def test_forwarding_reuses_existing_attachment_records(
    api_client,
    db_session,
):
    alice, conversation_id, charlie_id = (
        await create_forwarding_test_setup(
            api_client,
            db_session,
            suffix="604",
        )
    )

    first = await create_test_attachment(
        db_session,
        owner_id=alice.id,
    )
    second = await create_test_attachment(
        db_session,
        owner_id=alice.id,
    )

    original = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Forward these files.",
        attachment_ids=[first.id, second.id],
    )

    forwarded = await MessageService.forward_message(
        db_session,
        source_conversation_id=conversation_id,
        message_id=original.id,
        sender=alice,
        destination_user_id=charlie_id,
    )

    attachment_records = (
        await db_session.execute(
            select(Attachment).where(
                Attachment.uploaded_by_user_id == alice.id
            )
        )
    ).scalars().all()

    assert len(attachment_records) == 2
    assert {
        link.attachment_id for link in forwarded.attachments
    } == {first.id, second.id}

    original_links = (
        await db_session.execute(
            select(MessageAttachment).where(
                MessageAttachment.message_id == original.id
            )
        )
    ).scalars().all()

    forwarded_links = (
        await db_session.execute(
            select(MessageAttachment).where(
                MessageAttachment.message_id == forwarded.id
            )
        )
    ).scalars().all()

    assert len(original_links) == 2
    assert len(forwarded_links) == 2
    assert {
        link.attachment_id for link in original_links
    } == {
        link.attachment_id for link in forwarded_links
    }

    assert {
        link.id for link in original_links
    }.isdisjoint({
        link.id for link in forwarded_links
    })

@pytest.mark.asyncio
async def test_cannot_forward_failed_attachment(
    api_client,
    db_session,
):
    alice, conversation_id, charlie_id = (
        await create_forwarding_test_setup(
            api_client,
            db_session,
            suffix="605",
        )
    )

    attachment = await create_test_attachment(
        db_session,
        owner_id=alice.id,
    )

    original = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content=None,
        attachment_ids=[attachment.id],
    )

    attachment.status = "failed"
    await db_session.flush()

    with pytest.raises(
        InvalidMessageError,
        match="attachments are unavailable",
    ):
        await MessageService.forward_message(
            db_session,
            source_conversation_id=conversation_id,
            message_id=original.id,
            sender=alice,
            destination_user_id=charlie_id,
        )

@pytest.mark.asyncio
async def test_cannot_forward_pending_attachment(
    api_client,
    db_session,
):
    alice, conversation_id, charlie_id = (
        await create_forwarding_test_setup(
            api_client,
            db_session,
            suffix="606",
        )
    )

    attachment = await create_test_attachment(
        db_session,
        owner_id=alice.id,
    )

    original = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content=None,
        attachment_ids=[attachment.id],
    )

    attachment.status = "pending"
    await db_session.flush()

    with pytest.raises(
        InvalidMessageError,
        match="attachments are unavailable",
    ):
        await MessageService.forward_message(
            db_session,
            source_conversation_id=conversation_id,
            message_id=original.id,
            sender=alice,
            destination_user_id=charlie_id,
        )

@pytest.mark.asyncio
async def test_cannot_forward_mixed_ready_and_failed_attachments(
    api_client,
    db_session,
):
    alice, conversation_id, charlie_id = (
        await create_forwarding_test_setup(
            api_client,
            db_session,
            suffix="607",
        )
    )

    ready_attachment = await create_test_attachment(
        db_session,
        owner_id=alice.id,
        file_name="ready.jpg",
    )
    failed_attachment = await create_test_attachment(
        db_session,
        owner_id=alice.id,
        file_name="failed.jpg",
    )

    original = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Two files.",
        attachment_ids=[
            ready_attachment.id,
            failed_attachment.id,
        ],
    )

    failed_attachment.status = "failed"
    await db_session.flush()

    with pytest.raises(
        InvalidMessageError,
        match="attachments are unavailable",
    ):
        await MessageService.forward_message(
            db_session,
            source_conversation_id=conversation_id,
            message_id=original.id,
            sender=alice,
            destination_user_id=charlie_id,
        )
        
@pytest.mark.asyncio
async def test_can_forward_another_users_ready_attachment(
    api_client,
    db_session,
):
    alice, conversation_id, charlie_id = (
        await create_forwarding_test_setup(
            api_client,
            db_session,
            suffix="608",
        )
    )

    # Retrieve Bob, the other participant in Alice's conversation.
    conversation = await db_session.get(
        Conversation,
        conversation_id,
    )
    assert conversation is not None

    bob_id = (
        conversation.user_high_id
        if conversation.user_low_id == alice.id
        else conversation.user_low_id
    )

    bob = await db_session.get(User, bob_id)
    assert bob is not None

    # Bob uploads the attachment.
    attachment = await create_test_attachment(
        db_session,
        owner_id=bob.id,
    )

    # Bob sends Alice a message containing his attachment.
    original = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=bob,
        content=None,
        attachment_ids=[attachment.id],
    )

    # Alice forwards Bob's message to Charlie.
    forwarded = await MessageService.forward_message(
        db_session,
        source_conversation_id=conversation_id,
        message_id=original.id,
        sender=alice,
        destination_user_id=charlie_id,
    )

    assert len(forwarded.attachments) == 1
    assert forwarded.attachments[0].attachment_id == attachment.id
    assert forwarded.attachments[0].attachment.uploaded_by_user_id == bob.id