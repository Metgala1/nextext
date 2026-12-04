
import pytest
from httpx import ASGITransport, AsyncClient

from app.db.database import get_db
from app.main import app
from app.repositories.user_repository import UserRepository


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


async def register_and_login(
    api_client,
    phone_number: str,
    username: str,
):
    # Request registration OTP.
    otp_response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={
            "phone_number": phone_number,
            "purpose": "registration",
        },
    )
    assert otp_response.status_code == 201

    otp_data = otp_response.json()

    # Confirm registration OTP.
    confirm_response = await api_client.post(
        "/api/v1/auth/confirm-otp",
        json={
            "verification_id": otp_data["verification_id"],
            "code": otp_data["development_code"],
        },
    )
    assert confirm_response.status_code == 200

    # Register the user.
    register_response = await api_client.post(
        "/api/v1/auth/register",
        json={
            "verification_id": otp_data["verification_id"],
            "username": username,
        },
    )
    assert register_response.status_code == 201

    # Request login OTP.
    login_otp_response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={
            "phone_number": phone_number,
            "purpose": "login",
        },
    )
    assert login_otp_response.status_code == 201

    login_otp_data = login_otp_response.json()

    # Confirm login OTP.
    login_confirm_response = await api_client.post(
        "/api/v1/auth/confirm-otp",
        json={
            "verification_id": login_otp_data["verification_id"],
            "code": login_otp_data["development_code"],
        },
    )
    assert login_confirm_response.status_code == 200

    # Login. HTTPX stores the session cookie.
    login_response = await api_client.post(
        "/api/v1/auth/login",
        json={
            "verification_id": login_otp_data["verification_id"],
        },
    )
    assert login_response.status_code == 200

    return register_response.json()


async def test_update_profile_requires_authentication(api_client):
    response = await api_client.patch(
        "/api/v1/users/me",
        json={"display_name": "New Name"},
    )

    assert response.status_code == 401


async def test_update_authenticated_user_profile(api_client):
    await register_and_login(
        api_client,
        "+237699000101",
        "profile_api_user",
    )

    response = await api_client.patch(
        "/api/v1/users/me",
        json={
            "username": "updated_api_user",
            "display_name": "Updated Profile",
        },
    )

    assert response.status_code == 200

    user_data = response.json()

    assert user_data["username"] == "updated_api_user"
    assert user_data["display_name"] == "Updated Profile"
    assert "phone_number" in user_data
    assert "password_hash" not in user_data


async def test_update_profile_rejects_taken_username(api_client):
    await register_and_login(
        api_client,
        "+237699000102",
        "profile_owner",
    )

    # Register a second account with a different phone number.
    # This registration does not change the first user's session.
    otp_response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={
            "phone_number": "+237699000103",
            "purpose": "registration",
        },
    )
    otp_data = otp_response.json()

    await api_client.post(
        "/api/v1/auth/confirm-otp",
        json={
            "verification_id": otp_data["verification_id"],
            "code": otp_data["development_code"],
        },
    )

    register_response = await api_client.post(
        "/api/v1/auth/register",
        json={
            "verification_id": otp_data["verification_id"],
            "username": "another_profile_owner",
        },
    )
    assert register_response.status_code == 201

    # The first user's session is still active.
    response = await api_client.patch(
        "/api/v1/users/me",
        json={"username": "another_profile_owner"},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Username is already taken."

async def test_user_cannot_update_another_users_profile(api_client, db_session):
    # Create and authenticate the first user.
    first_user = await register_and_login(
        api_client,
        "+237699000104",
        "first_profile_user",
    )

    # Register a second user without logging them in.
    otp_response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={
            "phone_number": "+237699000105",
            "purpose": "registration",
        },
    )

    otp_data = otp_response.json()

    await api_client.post(
        "/api/v1/auth/confirm-otp",
        json={
            "verification_id": otp_data["verification_id"],
            "code": otp_data["development_code"],
        },
    )

    second_registration = await api_client.post(
        "/api/v1/auth/register",
        json={
            "verification_id": otp_data["verification_id"],
            "username": "second_profile_user",
        },
    )

    assert second_registration.status_code == 201
    second_user = second_registration.json()

    # The first user's session is still active.
    # Try to make the API update the second user's profile.
    response = await api_client.patch(
        "/api/v1/users/me",
        json={
            "user_id": second_user["id"],
            "username": "hacked_profile",
        },
    )

    assert response.status_code == 200
    assert response.json()["id"] == first_user["id"]
    assert response.json()["username"] == "hacked_profile"

    # Confirm the second user's profile remains unchanged.
    unchanged_user = await UserRepository.get_by_id(
        db_session,
        second_user["id"],
    )

    assert unchanged_user.username == "second_profile_user"
    

async def test_omitted_display_name_remains_unchanged(api_client):
    await register_and_login(
        api_client,
        "+237699000106",
        "omitted_name_user",
    )

    # First, establish a display name.
    initial_response = await api_client.patch(
        "/api/v1/users/me",
        json={"display_name": "Original Name"},
    )

    assert initial_response.status_code == 200

    # Then update only the username.
    response = await api_client.patch(
        "/api/v1/users/me",
        json={"username": "renamed_user"},
    )

    assert response.status_code == 200
    assert response.json()["username"] == "renamed_user"
    assert response.json()["display_name"] == "Original Name"


async def test_explicit_null_clears_display_name(api_client):
    await register_and_login(
        api_client,
        "+237699000107",
        "clear_name_user",
    )

    # Establish a display name.
    initial_response = await api_client.patch(
        "/api/v1/users/me",
        json={"display_name": "Name To Clear"},
    )

    assert initial_response.status_code == 200

    # Explicitly send null.
    response = await api_client.patch(
        "/api/v1/users/me",
        json={"display_name": None},
    )

    assert response.status_code == 200
    assert response.json()["display_name"] is None


async def test_null_username_is_rejected(api_client):
    await register_and_login(
        api_client,
        "+237699000108",
        "null_username_user",
    )

    response = await api_client.patch(
        "/api/v1/users/me",
        json={"username": None},
    )

    assert response.status_code == 422
