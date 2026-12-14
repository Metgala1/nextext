import uuid

import pytest
from sqlalchemy import select

from app.models.user import User
from app.services.broadcast_list_service import (
    BroadcastListNotFoundError,
    BroadcastListService,
    InvalidBroadcastListNameError,
)
from tests.helpers import register_and_login, register_user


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


async def test_create_list_filters_invalid_recipients(
    api_client,
    db_session,
):
    alice = await register_and_login(
        api_client,
        "+237699300441",
        "broadcast_svc_alice",
    )
    bob = await register_user(
        api_client,
        "+237699300442",
        "broadcast_svc_bob",
    )
    carol = await register_user(
        api_client,
        "+237699300443",
        "broadcast_svc_carol",
    )

    alice_id = uuid.UUID(alice["id"])
    bob_id = uuid.UUID(bob["id"])
    carol_id = uuid.UUID(carol["id"])

    # Bob is Alice's contact. Carol is not.
    await add_contact(api_client, "+237699300442")

    owner = await get_user(db_session, alice_id)

    result = await BroadcastListService.create_list(
        db_session,
        owner=owner,
        name="  Family  ",
        recipient_ids=[bob_id, bob_id, carol_id, alice_id],
    )

    # The name is trimmed.
    assert result["broadcast_list"].name == "Family"

    # Only Bob is added. Carol (not a contact) and Alice (herself)
    # are skipped, and the duplicate Bob is ignored.
    assert result["added_user_ids"] == [bob_id]
    assert result["skipped_user_ids"] == [carol_id, alice_id]

    details = await BroadcastListService.get_list(
        db_session,
        owner=owner,
        broadcast_list_id=result["broadcast_list"].id,
    )
    assert details["recipient_ids"] == [bob_id]


async def test_blank_or_overlong_list_name_is_rejected(
    api_client,
    db_session,
):
    alice = await register_and_login(
        api_client,
        "+237699300444",
        "broadcast_name_alice",
    )

    owner = await get_user(db_session, uuid.UUID(alice["id"]))

    for bad_name in ("", "   ", "x" * 101):
        with pytest.raises(InvalidBroadcastListNameError):
            await BroadcastListService.create_list(
                db_session,
                owner=owner,
                name=bad_name,
                recipient_ids=[],
            )

    # Nothing was created.
    lists = await BroadcastListService.list_lists(
        db_session,
        owner=owner,
    )
    assert lists == []


async def test_add_and_remove_recipients_report_results(
    api_client,
    db_session,
):
    alice = await register_and_login(
        api_client,
        "+237699300445",
        "broadcast_edit_alice",
    )
    bob = await register_user(
        api_client,
        "+237699300446",
        "broadcast_edit_bob",
    )
    carol = await register_user(
        api_client,
        "+237699300447",
        "broadcast_edit_carol",
    )

    bob_id = uuid.UUID(bob["id"])
    carol_id = uuid.UUID(carol["id"])

    await add_contact(api_client, "+237699300446")
    await add_contact(api_client, "+237699300447")

    owner = await get_user(db_session, uuid.UUID(alice["id"]))

    created = await BroadcastListService.create_list(
        db_session,
        owner=owner,
        name="Friends",
        recipient_ids=[bob_id],
    )
    list_id = created["broadcast_list"].id

    # Adding Bob again is skipped. Carol is added.
    added = await BroadcastListService.add_recipients(
        db_session,
        owner=owner,
        broadcast_list_id=list_id,
        recipient_ids=[bob_id, carol_id],
    )
    assert added["added_user_ids"] == [carol_id]
    assert added["skipped_user_ids"] == [bob_id]

    # Removing Bob and a stranger removes only Bob.
    removed = await BroadcastListService.remove_recipients(
        db_session,
        owner=owner,
        broadcast_list_id=list_id,
        recipient_ids=[bob_id, uuid.uuid4()],
    )
    assert removed["removed_user_ids"] == [bob_id]

    details = await BroadcastListService.get_list(
        db_session,
        owner=owner,
        broadcast_list_id=list_id,
    )
    assert details["recipient_ids"] == [carol_id]

    # Renaming works and trims the name.
    renamed = await BroadcastListService.rename_list(
        db_session,
        owner=owner,
        broadcast_list_id=list_id,
        name="  Close friends ",
    )
    assert renamed.name == "Close friends"


async def test_other_users_cannot_touch_someone_elses_list(
    api_client,
    db_session,
):
    alice = await register_and_login(
        api_client,
        "+237699300448",
        "broadcast_private_alice",
    )
    bob = await register_user(
        api_client,
        "+237699300449",
        "broadcast_private_bob",
    )

    alice_owner = await get_user(db_session, uuid.UUID(alice["id"]))
    bob_user = await get_user(db_session, uuid.UUID(bob["id"]))

    created = await BroadcastListService.create_list(
        db_session,
        owner=alice_owner,
        name="Private",
        recipient_ids=[],
    )
    list_id = created["broadcast_list"].id

    # Bob gets "not found" for every operation on Alice's list.
    with pytest.raises(BroadcastListNotFoundError):
        await BroadcastListService.get_list(
            db_session, owner=bob_user, broadcast_list_id=list_id,
        )

    with pytest.raises(BroadcastListNotFoundError):
        await BroadcastListService.rename_list(
            db_session,
            owner=bob_user,
            broadcast_list_id=list_id,
            name="Hacked",
        )

    with pytest.raises(BroadcastListNotFoundError):
        await BroadcastListService.add_recipients(
            db_session,
            owner=bob_user,
            broadcast_list_id=list_id,
            recipient_ids=[bob_user.id],
        )

    with pytest.raises(BroadcastListNotFoundError):
        await BroadcastListService.remove_recipients(
            db_session,
            owner=bob_user,
            broadcast_list_id=list_id,
            recipient_ids=[bob_user.id],
        )

    with pytest.raises(BroadcastListNotFoundError):
        await BroadcastListService.delete_list(
            db_session, owner=bob_user, broadcast_list_id=list_id,
        )

    # Alice's list is untouched.
    details = await BroadcastListService.get_list(
        db_session,
        owner=alice_owner,
        broadcast_list_id=list_id,
    )
    assert details["broadcast_list"].name == "Private"
    assert details["recipient_ids"] == []


async def test_owner_can_delete_list(api_client, db_session):
    alice = await register_and_login(
        api_client,
        "+237699300450",
        "broadcast_delete_alice",
    )

    owner = await get_user(db_session, uuid.UUID(alice["id"]))

    created = await BroadcastListService.create_list(
        db_session,
        owner=owner,
        name="Temporary",
        recipient_ids=[],
    )
    list_id = created["broadcast_list"].id

    await BroadcastListService.delete_list(
        db_session,
        owner=owner,
        broadcast_list_id=list_id,
    )

    with pytest.raises(BroadcastListNotFoundError):
        await BroadcastListService.get_list(
            db_session,
            owner=owner,
            broadcast_list_id=list_id,
        )