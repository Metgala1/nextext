
from app.core.security import (
    generate_otp,
    hash_otp,
    verify_otp,
)


def test_generate_otp():
    code = generate_otp()

    assert len(code) == 6
    assert code.isdigit()


def test_otp_hashing_and_verification():
    phone_number = "+237600000001"
    purpose = "registration"
    code = generate_otp()

    stored_hash = hash_otp(
        code,
        phone_number,
        purpose,
    )

    assert len(stored_hash) == 64

    # Correct code, phone number and purpose.
    assert verify_otp(
        code,
        phone_number,
        purpose,
        stored_hash,
    )

    # Incorrect code.
    wrong_code = "000000" if code != "000000" else "000001"

    assert not verify_otp(
        wrong_code,
        phone_number,
        purpose,
        stored_hash,
    )

    # Different phone number.
    assert not verify_otp(
        code,
        "+237600000002",
        purpose,
        stored_hash,
    )

    # Different verification purpose.
    assert not verify_otp(
        code,
        phone_number,
        "login",
        stored_hash,
    )

from app.core.security import (
    generate_session_token,
    hash_session_token,
)


def test_generate_session_token():
    token = generate_session_token()

    assert isinstance(token, str)
    assert len(token) > 32


def test_hash_session_token():
    token = generate_session_token()

    token_hash = hash_session_token(token)

    assert len(token_hash) == 64
    assert token_hash != token

    assert hash_session_token(token) == token_hash