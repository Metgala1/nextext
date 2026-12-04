
import pytest
from httpx import ASGITransport, AsyncClient

from app.db.database import get_db
from app.main import app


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


async def test_request_otp_rejects_invalid_phone(api_client):
    response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={
            "phone_number": "not-a-phone",
            "purpose": "registration",
        },
    )

    assert response.status_code == 400
    assert "international format" in response.json()["detail"]


async def test_request_otp_rejects_invalid_purpose(api_client):
    response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={
            "phone_number": "+237600000000",
            "purpose": "password_reset",
        },
    )

    assert response.status_code == 422


async def test_confirm_otp_rejects_unknown_verification(api_client):
    import uuid

    response = await api_client.post(
        "/api/v1/auth/confirm-otp",
        json={
            "verification_id": str(uuid.uuid4()),
            "code": "123456",
        },
    )

    assert response.status_code == 400


async def test_registration_flow(api_client):
    phone_number = "+237699000001"

    # 1. Request registration OTP
    otp_response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={
            "phone_number": phone_number,
            "purpose": "registration",
        },
    )

    assert otp_response.status_code == 201

    otp_data = otp_response.json()

    verification_id = otp_data["verification_id"]
    development_code = otp_data["development_code"]

    # 2. Confirm OTP
    confirm_response = await api_client.post(
        "/api/v1/auth/confirm-otp",
        json={
            "verification_id": verification_id,
            "code": development_code,
        },
    )

    assert confirm_response.status_code == 200
    assert confirm_response.json()["verified"] is True

    # 3. Complete registration
    register_response = await api_client.post(
        "/api/v1/auth/register",
        json={
            "verification_id": verification_id,
            "username": "integration_user",
            "display_name": "Integration User",
        },
    )

    assert register_response.status_code == 201

    user_data = register_response.json()

    assert user_data["username"] == "integration_user"
    assert user_data["phone_number"] == phone_number
    assert user_data["display_name"] == "Integration User"
    assert user_data["is_active"] is True
    assert "id" in user_data


async def test_login_flow(api_client):
    phone_number = "+237699000002"

    # 1. Register a user first
    otp_response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={
            "phone_number": phone_number,
            "purpose": "registration",
        },
    )

    otp_data = otp_response.json()

    confirm_response = await api_client.post(
        "/api/v1/auth/confirm-otp",
        json={
            "verification_id": otp_data["verification_id"],
            "code": otp_data["development_code"],
        },
    )

    assert confirm_response.json()["verified"] is True

    register_response = await api_client.post(
        "/api/v1/auth/register",
        json={
            "verification_id": otp_data["verification_id"],
            "username": "login_test_user",
        },
    )

    assert register_response.status_code == 201

    # 2. Request a login OTP
    login_otp_response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={
            "phone_number": phone_number,
            "purpose": "login",
        },
    )

    assert login_otp_response.status_code == 201

    login_otp_data = login_otp_response.json()

    # 3. Confirm login OTP
    login_confirm_response = await api_client.post(
        "/api/v1/auth/confirm-otp",
        json={
            "verification_id": login_otp_data["verification_id"],
            "code": login_otp_data["development_code"],
        },
    )

    assert login_confirm_response.json()["verified"] is True

    # 4. Complete login
    login_response = await api_client.post(
        "/api/v1/auth/login",
        json={
            "verification_id": login_otp_data["verification_id"],
        },
    )

    assert login_response.status_code == 200

    login_data = login_response.json()

    assert login_data["user"]["username"] == "login_test_user"
    assert login_data["user"]["phone_number"] == phone_number
    assert "expires_at" in login_data

    # The session token must be issued as an HttpOnly cookie,
    # not exposed in the response body.
    assert "access_token" not in login_data
    assert "token_type" not in login_data

    set_cookie = login_response.headers.get("set-cookie", "")

    assert "nextext_session=" in set_cookie
    assert "httponly" in set_cookie.lower()
    assert "samesite=lax" in set_cookie.lower()
    assert "path=/api/v1" in set_cookie.lower()


async def test_me_rejects_missing_token(api_client):
    response = await api_client.get("/api/v1/auth/me")

    assert response.status_code == 401


async def test_me_returns_authenticated_user(api_client):
    phone_number = "+237699000003"

    # 1. Register a user
    otp_response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={
            "phone_number": phone_number,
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
            "username": "me_endpoint_user",
        },
    )

    assert register_response.status_code == 201

    # 2. Request login OTP
    login_otp_response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={
            "phone_number": phone_number,
            "purpose": "login",
        },
    )

    login_otp_data = login_otp_response.json()

    await api_client.post(
        "/api/v1/auth/confirm-otp",
        json={
            "verification_id": login_otp_data["verification_id"],
            "code": login_otp_data["development_code"],
        },
    )

    # 3. Login. HTTPX automatically stores the session cookie.
    login_response = await api_client.post(
        "/api/v1/auth/login",
        json={
            "verification_id": login_otp_data["verification_id"],
        },
    )

    assert login_response.status_code == 200

    # 4. Access the protected endpoint using the stored cookie.
    me_response = await api_client.get("/api/v1/auth/me")

    assert me_response.status_code == 200

    user_data = me_response.json()

    assert user_data["username"] == "me_endpoint_user"
    assert user_data["phone_number"] == phone_number
    assert user_data["is_active"] is True
    assert "password_hash" not in user_data
    assert "token_hash" not in user_data


async def test_logout_revokes_session(api_client):
    phone_number = "+237699000004"

    # 1. Register a user
    otp_response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={
            "phone_number": phone_number,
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
            "username": "logout_test_user",
        },
    )

    assert register_response.status_code == 201

    # 2. Request login OTP
    login_otp_response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={
            "phone_number": phone_number,
            "purpose": "login",
        },
    )

    login_otp_data = login_otp_response.json()

    await api_client.post(
        "/api/v1/auth/confirm-otp",
        json={
            "verification_id": login_otp_data["verification_id"],
            "code": login_otp_data["development_code"],
        },
    )

    # 3. Login. HTTPX stores the session cookie automatically.
    login_response = await api_client.post(
        "/api/v1/auth/login",
        json={
            "verification_id": login_otp_data["verification_id"],
        },
    )

    assert login_response.status_code == 200

    # 4. Verify the cookie authenticates the user.
    me_response = await api_client.get("/api/v1/auth/me")

    assert me_response.status_code == 200

    # 5. Logout
    logout_response = await api_client.post("/api/v1/auth/logout")

    assert logout_response.status_code == 204

    # 6. Verify the session can no longer authenticate requests.
    me_after_logout = await api_client.get("/api/v1/auth/me")

    assert me_after_logout.status_code == 401
