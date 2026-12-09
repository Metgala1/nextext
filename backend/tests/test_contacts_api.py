
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient

from app.db.database import get_db
from app.main import app
from app.repositories.contact_repository import ContactRepository


@pytest.fixture
async def api_client(db_session):
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        yield client

    app.dependency_overrides.clear()


async def register_user(
    api_client,
    phone_number: str,
    username: str,
):
    otp_response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={
            "phone_number": phone_number,
            "purpose": "registration",
        },
    )
    assert otp_response.status_code == 201

    otp_data = otp_response.json()

    confirm_response = await api_client.post(
        "/api/v1/auth/confirm-otp",
        json={
            "verification_id": otp_data["verification_id"],
            "code": otp_data["development_code"],
        },
    )
    assert confirm_response.status_code == 200

    register_response = await api_client.post(
        "/api/v1/auth/register",
        json={
            "verification_id": otp_data["verification_id"],
            "username": username,
        },
    )
    assert register_response.status_code == 201

    return register_response.json()


async def login_user(api_client, phone_number: str):
    otp_response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={
            "phone_number": phone_number,
            "purpose": "login",
        },
    )
    assert otp_response.status_code == 201

    otp_data = otp_response.json()

    confirm_response = await api_client.post(
        "/api/v1/auth/confirm-otp",
        json={
            "verification_id": otp_data["verification_id"],
            "code": otp_data["development_code"],
        },
    )
    assert confirm_response.status_code == 200

    login_response = await api_client.post(
        "/api/v1/auth/login",
        json={
            "verification_id": otp_data["verification_id"],
        },
    )
    assert login_response.status_code == 200


async def register_and_login(
    api_client,
    phone_number: str,
    username: str,
):
    user = await register_user(
        api_client,
        phone_number,
        username,
    )

    await login_user(api_client, phone_number)

    return user


async def test_add_contact_by_phone_number(api_client):
    await register_and_login(
        api_client,
        "+237699100101",
        "contact_owner",
    )

    contact_user = await register_user(
        api_client,
        "+237699100102",
        "contact_target",
    )

    response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699100102"},
    )

    assert response.status_code == 201

    data = response.json()

    assert data["contact_user_id"] == contact_user["id"]
    assert "id" in data
    assert "created_at" in data


async def test_get_my_contacts(api_client):
    await register_and_login(
        api_client,
        "+237699100103",
        "contacts_list_owner",
    )

    contact_user = await register_user(
        api_client,
        "+237699100104",
        "contacts_list_target",
    )

    await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699100104"},
    )

    response = await api_client.get("/api/v1/contacts")

    assert response.status_code == 200

    contacts = response.json()

    assert len(contacts) == 1
    assert contacts[0]["contact_user_id"] == contact_user["id"]
    assert contacts[0]["username"] == "contacts_list_target"
    assert contacts[0]["phone_number"] == "+237699100104"


async def test_duplicate_contact_is_rejected(api_client):
    await register_and_login(
        api_client,
        "+237699100105",
        "duplicate_owner",
    )

    await register_user(
        api_client,
        "+237699100106",
        "duplicate_target",
    )

    payload = {"phone_number": "+237699100106"}

    first_response = await api_client.post(
        "/api/v1/contacts",
        json=payload,
    )

    second_response = await api_client.post(
        "/api/v1/contacts",
        json=payload,
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


async def test_user_cannot_add_themselves(api_client):
    await register_and_login(
        api_client,
        "+237699100107",
        "self_contact_user",
    )

    response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699100107"},
    )

    assert response.status_code == 400


async def test_unknown_phone_number_is_rejected(api_client):
    await register_and_login(
        api_client,
        "+237699100108",
        "unknown_contact_owner",
    )

    response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699199999"},
    )

    assert response.status_code == 404


async def test_remove_owned_contact(api_client):
    await register_and_login(
        api_client,
        "+237699100109",
        "remove_contact_owner",
    )

    await register_user(
        api_client,
        "+237699100110",
        "remove_contact_target",
    )

    add_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699100110"},
    )

    assert add_response.status_code == 201

    contact_id = add_response.json()["id"]

    delete_response = await api_client.delete(
        f"/api/v1/contacts/{contact_id}"
    )

    assert delete_response.status_code == 204

    list_response = await api_client.get("/api/v1/contacts")

    assert list_response.status_code == 200
    assert list_response.json() == []


async def test_user_cannot_remove_another_users_contact(api_client):
    await register_and_login(
        api_client,
        "+237699100111",
        "first_contact_owner",
    )

    await register_user(
        api_client,
        "+237699100112",
        "first_contact_target",
    )

    add_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699100112"},
    )

    assert add_response.status_code == 201

    contact_id = add_response.json()["id"]

    # Authenticate as a different user.
    await register_and_login(
        api_client,
        "+237699100113",
        "second_contact_owner",
    )

    delete_response = await api_client.delete(
        f"/api/v1/contacts/{contact_id}"
    )

    assert delete_response.status_code == 404


async def test_contacts_require_authentication(api_client):
    get_response = await api_client.get("/api/v1/contacts")

    post_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699100114"},
    )

    delete_response = await api_client.delete(
        "/api/v1/contacts/00000000-0000-0000-0000-000000000001"
    )

    assert get_response.status_code == 401
    assert post_response.status_code == 401
    assert delete_response.status_code == 401

async def test_get_contact_owner_ids_for_user(api_client, db_session):
    alice = await register_and_login(
        api_client,
        "+237699100201",
        "presence_alice",
    )

    bob = await register_user(
        api_client,
        "+237699100202",
        "presence_bob",
    )

    alice_contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699100202"},
    )
    assert alice_contact_response.status_code == 201

    charlie = await register_and_login(
        api_client,
        "+237699100203",
        "presence_charlie",
    )

    charlie_contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699100202"},
    )
    assert charlie_contact_response.status_code == 201

    owner_ids = await ContactRepository.get_contact_owner_ids(
        db_session,
        UUID(bob["id"]),
    )

    assert set(owner_ids) == {
        UUID(alice["id"]),
        UUID(charlie["id"]),
    }
    
async def test_block_user_and_get_my_blocked_users(api_client):
    await register_and_login(
        api_client,
        "+237699100301",
        "block_api_owner",
    )

    blocked_user = await register_user(
        api_client,
        "+237699100302",
        "block_api_target",
    )

    # Block the registered user.
    block_response = await api_client.post(
        "/api/v1/blocks",
        json={"blocked_user_id": blocked_user["id"]},
    )

    assert block_response.status_code == 201

    block_data = block_response.json()

    assert block_data["blocked_user_id"] == blocked_user["id"]
    assert "id" in block_data
    assert "created_at" in block_data

    # Retrieve the authenticated user's blocked list.
    list_response = await api_client.get("/api/v1/blocks")

    assert list_response.status_code == 200

    blocked_users = list_response.json()

    assert len(blocked_users) == 1
    assert blocked_users[0]["blocked_user_id"] == blocked_user["id"]
    

async def test_duplicate_block_is_rejected(api_client):
    await register_and_login(
        api_client,
        "+237699100303",
        "duplicate_block_owner",
    )

    blocked_user = await register_user(
        api_client,
        "+237699100304",
        "duplicate_block_target",
    )

    payload = {"blocked_user_id": blocked_user["id"]}

    first_response = await api_client.post(
        "/api/v1/blocks",
        json=payload,
    )

    second_response = await api_client.post(
        "/api/v1/blocks",
        json=payload,
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409

async def test_user_cannot_block_themselves(api_client):
    user = await register_and_login(
        api_client,
        "+237699100305",
        "self_block_user",
    )

    response = await api_client.post(
        "/api/v1/blocks",
        json={"blocked_user_id": user["id"]},
    )

    assert response.status_code == 400
    
async def test_block_unknown_user_is_rejected(api_client):
    await register_and_login(
        api_client,
        "+237699100306",
        "unknown_block_owner",
    )

    response = await api_client.post(
        "/api/v1/blocks",
        json={
            "blocked_user_id": "00000000-0000-0000-0000-000000000001",
        },
    )

    assert response.status_code == 404
    
async def test_unblock_user(api_client):
    await register_and_login(
        api_client,
        "+237699100307",
        "unblock_api_owner",
    )

    blocked_user = await register_user(
        api_client,
        "+237699100308",
        "unblock_api_target",
    )

    block_response = await api_client.post(
        "/api/v1/blocks",
        json={"blocked_user_id": blocked_user["id"]},
    )

    assert block_response.status_code == 201

    unblock_response = await api_client.delete(
        f"/api/v1/blocks/{blocked_user['id']}"
    )

    assert unblock_response.status_code == 204

    list_response = await api_client.get("/api/v1/blocks")

    assert list_response.status_code == 200
    assert list_response.json() == []

async def test_user_cannot_unblock_another_users_block(api_client):
    owner_data = await register_and_login(
        api_client,
        "+237699100309",
        "first_block_owner",
    )

    alice_data = await register_user(
        api_client,
        "+237699100310",
        "first_block_target",
    )

    # The first user blocks Alice.
    block_response = await api_client.post(
        "/api/v1/blocks",
        json={"blocked_user_id": alice_data["id"]},
    )

    assert block_response.status_code == 201

    # Authenticate as Alice.
    await login_user(
        api_client,
        "+237699100310",
    )

    # Alice cannot remove the block created by the first user.
    unblock_response = await api_client.delete(
        f"/api/v1/blocks/{owner_data['id']}"
    )

    assert unblock_response.status_code == 404
    
async def test_block_endpoints_require_authentication(api_client):
    get_response = await api_client.get("/api/v1/blocks")

    post_response = await api_client.post(
        "/api/v1/blocks",
        json={
            "blocked_user_id": "00000000-0000-0000-0000-000000000001",
        },
    )

    delete_response = await api_client.delete(
        "/api/v1/blocks/00000000-0000-0000-0000-000000000001"
    )

    assert get_response.status_code == 401
    assert post_response.status_code == 401
    assert delete_response.status_code == 401