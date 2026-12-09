
import uuid

from sqlalchemy import select

from app.models.message_receipt import MessageReceipt
from app.models.user import User
from app.repositories.message_receipt_repository import (
    MessageReceiptRepository,
)
from app.services.message_service import MessageService
from tests.helpers import register_and_login, register_user


async def test_create_receipts_for_message_recipients(
    api_client,
    db_session,
):
    # Create Alice and Bob.
    alice_data = await register_and_login(
        api_client,
        "+237699300401",
        "receipt_alice",
    )

    bob_data = await register_user(
        api_client,
        "+237699300402",
        "receipt_bob",
    )

    # Alice adds Bob as a contact.
    response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300402"},
    )
    assert response.status_code == 201

    # Create their direct conversation.
    response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob_data["id"]},
    )
    assert response.status_code == 200

    conversation_id = uuid.UUID(response.json()["id"])

    alice = await db_session.get(
        User,
        uuid.UUID(alice_data["id"]),
    )
    assert alice is not None

    # Create Alice's message.
    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Hello Bob!",
    )

    # Create a receipt for Bob.
   # The service should have created Bob's receipt automatically.
    result = await db_session.execute(
        select(MessageReceipt).where(
            MessageReceipt.message_id == message.id,
            MessageReceipt.user_id == uuid.UUID(bob_data["id"]),
        )
    )

    receipt = result.scalar_one_or_none()

    assert receipt is not None
    assert receipt.message_id == message.id
    assert receipt.user_id == uuid.UUID(bob_data["id"])
    assert receipt.delivered_at is None
    assert receipt.read_at is None


    # Verify that the receipt was inserted into the database.
    result = await db_session.execute(
        select(MessageReceipt).where(
            MessageReceipt.message_id == message.id,
        )
    )

    stored_receipts = list(result.scalars().all())

    assert len(stored_receipts) == 1

    # Mark Bob's message as delivered.
    delivered_receipt = await MessageReceiptRepository.mark_delivered(
        db_session,
        message_id=message.id,
        user_id=uuid.UUID(bob_data["id"]),
    )

    assert delivered_receipt is not None
    assert delivered_receipt.delivered_at is not None
    assert delivered_receipt.read_at is None

    # Repeating the acknowledgement must preserve the timestamp.
    original_delivery_time = delivered_receipt.delivered_at

    delivered_again = await MessageReceiptRepository.mark_delivered(
        db_session,
        message_id=message.id,
        user_id=uuid.UUID(bob_data["id"]),
    )

    assert delivered_again is not None
    assert delivered_again.delivered_at == original_delivery_time
    
        # Mark Bob's message as read.
    read_receipt = await MessageReceiptRepository.mark_read(
        db_session,
        message_id=message.id,
        user_id=uuid.UUID(bob_data["id"]),
    )

    assert read_receipt is not None
    assert read_receipt.delivered_at is not None
    assert read_receipt.read_at is not None

    # Repeating the read acknowledgement must preserve the timestamp.
    original_read_time = read_receipt.read_at

    read_again = await MessageReceiptRepository.mark_read(
        db_session,
        message_id=message.id,
        user_id=uuid.UUID(bob_data["id"]),
    )

    assert read_again is not None
    assert read_again.read_at == original_read_time
    
        # Retrieve all receipts belonging to this message.
    message_receipts = await MessageReceiptRepository.get_for_message(
        db_session,
        message_id=message.id,
    )

    assert len(message_receipts) == 1
    assert message_receipts[0].message_id == message.id
    assert message_receipts[0].user_id == uuid.UUID(bob_data["id"])
    assert message_receipts[0].delivered_at is not None
    assert message_receipts[0].read_at is not None
    

async def test_message_cannot_be_read_before_delivery(api_client, db_session):
    alice_data = await register_and_login(
        api_client, "+237699300411", "receipt_alice2"
    )
    bob_data = await register_user(
        api_client, "+237699300412", "receipt_bob2"
    )

    response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300412"},
    )
    assert response.status_code == 201

    response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": bob_data["id"]},
    )
    assert response.status_code == 200

    conversation_id = uuid.UUID(response.json()["id"])
    alice = await db_session.get(User, uuid.UUID(alice_data["id"]))

    message = await MessageService.send_message(
        db_session,
        conversation_id=conversation_id,
        sender=alice,
        content="Testing read before delivery",
    )
    # Retrieve the receipt automatically created by MessageService.
    receipts = await MessageReceiptRepository.get_for_message(
        db_session,
        message_id=message.id,
    )

    assert len(receipts) == 1

    receipt = await MessageReceiptRepository.mark_read(
        db_session,
        message_id=message.id,
        user_id=uuid.UUID(bob_data["id"]),
    )

    assert receipt is not None
    assert receipt.delivered_at is not None
    assert receipt.read_at is not None