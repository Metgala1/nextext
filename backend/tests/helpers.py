
async def register_user(api_client, phone_number: str, username: str):
    otp_response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={"phone_number": phone_number, "purpose": "registration"},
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
    assert register_response.status_code == 201, register_response.text

    return register_response.json()


async def login_user(api_client, phone_number: str):
    otp_response = await api_client.post(
        "/api/v1/auth/request-otp",
        json={"phone_number": phone_number, "purpose": "login"},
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
        json={"verification_id": otp_data["verification_id"]},
    )
    assert login_response.status_code == 200


async def register_and_login(api_client, phone_number: str, username: str):
    user = await register_user(api_client, phone_number, username)
    await login_user(api_client, phone_number)
    return user