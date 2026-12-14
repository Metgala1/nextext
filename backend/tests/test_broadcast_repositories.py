import uuid

from app.repositories.broadcast_list_repository import (
    BroadcastListRepository,
)
from app.repositories.broadcast_recipient_repository import (
    BroadcastRecipientRepository,
)
from tests.helpers import register_and_login, register_user


async def test_broadcast_list_create_rename_and_delete(
    api_client,
    db_session,
):
    alice = await register_and_login(
        api_client,
        "+237699300431",
        "broadcast_repo_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300432",
        "broadcast_repo_bob",
    )

    alice_id = uuid.UUID(alice["id"])
    bob_id = uuid.UUID(bob["id"])

    # Alice creates a list.
    broadcast_list = await BroadcastListRepository.create(
        db_session,
        owner_id=alice_id,
        name="Family",
    )

    assert broadcast_list.name == "Family"
    assert broadcast_list.owner_id == alice_id

    # The owner can load it, and it shows in her lists.
    owned = await BroadcastListRepository.get_owned(
        db_session,
        broadcast_list_id=broadcast_list.id,
        owner_id=alice_id,
    )
    assert owned is not None

    alice_lists = await BroadcastListRepository.list_owned(
        db_session,
        owner_id=alice_id,
    )
    assert [item.id for item in alice_lists] == [broadcast_list.id]

    # Another user cannot load it, and sees no lists.
    not_owned = await BroadcastListRepository.get_owned(
        db_session,
        broadcast_list_id=broadcast_list.id,
        owner_id=bob_id,
    )
    assert not_owned is None

    bob_lists = await BroadcastListRepository.list_owned(
        db_session,
        owner_id=bob_id,
    )
    assert bob_lists == []

    # Renaming changes the name.
    renamed = await BroadcastListRepository.rename(
        db_session,
        broadcast_list,
        name="Close family",
    )
    assert renamed.name == "Close family"

    # Deleting removes the list.
    await BroadcastListRepository.delete(db_session, broadcast_list)

    deleted = await BroadcastListRepository.get_owned(
        db_session,
        broadcast_list_id=broadcast_list.id,
        owner_id=alice_id,
    )
    assert deleted is None


async def test_broadcast_recipients_add_remove_and_cascade(
    api_client,
    db_session,
):
    alice = await register_and_login(
        api_client,
        "+237699300433",
        "broadcast_recipients_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300434",
        "broadcast_recipients_bob",
    )

    carol = await register_user(
        api_client,
        "+237699300435",
        "broadcast_recipients_carol",
    )

    alice_id = uuid.UUID(alice["id"])
    bob_id = uuid.UUID(bob["id"])
    carol_id = uuid.UUID(carol["id"])

    broadcast_list = await BroadcastListRepository.create(
        db_session,
        owner_id=alice_id,
        name="Friends",
    )

    # Adding two new recipients returns both.
    added = await BroadcastRecipientRepository.add_many(
        db_session,
        broadcast_list_id=broadcast_list.id,
        recipient_ids=[bob_id, carol_id],
    )
    assert set(added) == {bob_id, carol_id}

    # Adding Bob again does nothing and reports nothing added.
    added_again = await BroadcastRecipientRepository.add_many(
        db_session,
        broadcast_list_id=broadcast_list.id,
        recipient_ids=[bob_id],
    )
    assert added_again == []

    # An empty request is safe.
    assert await BroadcastRecipientRepository.add_many(
        db_session,
        broadcast_list_id=broadcast_list.id,
        recipient_ids=[],
    ) == []

    stored = await BroadcastRecipientRepository.get_recipient_ids(
        db_session,
        broadcast_list_id=broadcast_list.id,
    )
    assert set(stored) == {bob_id, carol_id}
    assert len(stored) == 2

    # Removing Bob and a stranger removes only Bob.
    removed = await BroadcastRecipientRepository.remove_many(
        db_session,
        broadcast_list_id=broadcast_list.id,
        recipient_ids=[bob_id, uuid.uuid4()],
    )
    assert removed == [bob_id]

    remaining = await BroadcastRecipientRepository.get_recipient_ids(
        db_session,
        broadcast_list_id=broadcast_list.id,
    )
    assert remaining == [carol_id]

    # Deleting the list removes its recipients too.
    await BroadcastListRepository.delete(db_session, broadcast_list)

    after_delete = await BroadcastRecipientRepository.get_recipient_ids(
        db_session,
        broadcast_list_id=broadcast_list.id,
    )
    assert after_delete == []