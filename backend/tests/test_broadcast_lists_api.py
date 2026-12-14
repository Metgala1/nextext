import uuid

from tests.helpers import login_user, register_and_login, register_user


async def add_contact(api_client, phone_number: str) -> None:
    response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": phone_number},
    )
    assert response.status_code == 201


async def test_broadcast_list_full_lifecycle(api_client):
    await register_and_login(
        api_client,
        "+237699300451",
        "broadcast_api_alice",
    )
    bob = await register_user(
        api_client,
        "+237699300452",
        "broadcast_api_bob",
    )
    carol = await register_user(
        api_client,
        "+237699300453",
        "broadcast_api_carol",
    )

    # Bob is Alice's contact. Carol is not yet.
    await add_contact(api_client, "+237699300452")

    # Create: the name is trimmed, and the non-contact is skipped.
    create_response = await api_client.post(
        "/api/v1/broadcasts",
        json={
            "name": "  Family  ",
            "recipient_ids": [bob["id"], carol["id"]],
        },
    )
    assert create_response.status_code == 201

    created = create_response.json()
    list_id = created["broadcast_list"]["id"]

    assert created["broadcast_list"]["name"] == "Family"
    assert created["added_user_ids"] == [bob["id"]]
    assert created["skipped_user_ids"] == [carol["id"]]

    # The list appears in Alice's lists.
    lists_response = await api_client.get("/api/v1/broadcasts")
    assert lists_response.status_code == 200
    assert [item["id"] for item in lists_response.json()] == [list_id]

    # Detail shows the recipients.
    detail_response = await api_client.get(
        f"/api/v1/broadcasts/{list_id}"
    )
    assert detail_response.status_code == 200
    assert detail_response.json()["recipient_ids"] == [bob["id"]]

    # Rename.
    rename_response = await api_client.patch(
        f"/api/v1/broadcasts/{list_id}",
        json={"name": "Close family"},
    )
    assert rename_response.status_code == 200
    assert rename_response.json()["name"] == "Close family"

    # Carol becomes a contact, so she can now be added.
    await add_contact(api_client, "+237699300453")

    add_response = await api_client.post(
        f"/api/v1/broadcasts/{list_id}/recipients",
        json={"recipient_ids": [bob["id"], carol["id"]]},
    )
    assert add_response.status_code == 200
    assert add_response.json()["added_user_ids"] == [carol["id"]]
    assert add_response.json()["skipped_user_ids"] == [bob["id"]]

    # Remove Bob.
    remove_response = await api_client.post(
        f"/api/v1/broadcasts/{list_id}/recipients/remove",
        json={"recipient_ids": [bob["id"]]},
    )
    assert remove_response.status_code == 200
    assert remove_response.json()["removed_user_ids"] == [bob["id"]]

    detail_response = await api_client.get(
        f"/api/v1/broadcasts/{list_id}"
    )
    assert detail_response.json()["recipient_ids"] == [carol["id"]]

    # Delete.
    delete_response = await api_client.delete(
        f"/api/v1/broadcasts/{list_id}"
    )
    assert delete_response.status_code == 204

    missing_response = await api_client.get(
        f"/api/v1/broadcasts/{list_id}"
    )
    assert missing_response.status_code == 404

    lists_response = await api_client.get("/api/v1/broadcasts")
    assert lists_response.json() == []


async def test_other_users_cannot_access_someone_elses_broadcast_list(
    api_client,
):
    await register_and_login(
        api_client,
        "+237699300454",
        "broadcast_api_owner",
    )
    bob = await register_user(
        api_client,
        "+237699300455",
        "broadcast_api_intruder",
    )

    await add_contact(api_client, "+237699300455")

    create_response = await api_client.post(
        "/api/v1/broadcasts",
        json={"name": "Private", "recipient_ids": [bob["id"]]},
    )
    assert create_response.status_code == 201

    list_id = create_response.json()["broadcast_list"]["id"]

    # Bob logs in. Every operation on Alice's list is a 404.
    await login_user(api_client, "+237699300455")

    assert (
        await api_client.get(f"/api/v1/broadcasts/{list_id}")
    ).status_code == 404

    assert (
        await api_client.patch(
            f"/api/v1/broadcasts/{list_id}",
            json={"name": "Hacked"},
        )
    ).status_code == 404

    assert (
        await api_client.post(
            f"/api/v1/broadcasts/{list_id}/recipients",
            json={"recipient_ids": [bob["id"]]},
        )
    ).status_code == 404

    assert (
        await api_client.post(
            f"/api/v1/broadcasts/{list_id}/recipients/remove",
            json={"recipient_ids": [bob["id"]]},
        )
    ).status_code == 404

    assert (
        await api_client.delete(f"/api/v1/broadcasts/{list_id}")
    ).status_code == 404

    # A random id gives the same answer, so ids cannot be probed.
    assert (
        await api_client.get(f"/api/v1/broadcasts/{uuid.uuid4()}")
    ).status_code == 404

    # Bob sees none of Alice's lists.
    bob_lists = await api_client.get("/api/v1/broadcasts")
    assert bob_lists.status_code == 200
    assert bob_lists.json() == []

    # Alice's list is untouched.
    await login_user(api_client, "+237699300454")

    detail = await api_client.get(f"/api/v1/broadcasts/{list_id}")
    assert detail.status_code == 200
    assert detail.json()["name"] == "Private"
    assert detail.json()["recipient_ids"] == [bob["id"]]


async def test_broadcast_list_validation_errors(api_client):
    await register_and_login(
        api_client,
        "+237699300456",
        "broadcast_api_validation",
    )

    # An empty name and a whitespace-only name are both rejected.
    for bad_name in ("", "   "):
        response = await api_client.post(
            "/api/v1/broadcasts",
            json={"name": bad_name, "recipient_ids": []},
        )
        assert response.status_code == 422

    # Nothing was created.
    lists_response = await api_client.get("/api/v1/broadcasts")
    assert lists_response.json() == []

    # A list can be created with no recipients.
    create_response = await api_client.post(
        "/api/v1/broadcasts",
        json={"name": "Empty for now"},
    )
    assert create_response.status_code == 201
    assert create_response.json()["added_user_ids"] == []

    list_id = create_response.json()["broadcast_list"]["id"]

    # Adding or removing with an empty recipient list is rejected.
    for path in ("recipients", "recipients/remove"):
        response = await api_client.post(
            f"/api/v1/broadcasts/{list_id}/{path}",
            json={"recipient_ids": []},
        )
        assert response.status_code == 422

    # Renaming to a whitespace-only name is rejected.
    rename_response = await api_client.patch(
        f"/api/v1/broadcasts/{list_id}",
        json={"name": "   "},
    )
    assert rename_response.status_code == 422