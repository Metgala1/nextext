
import pytest
from pydantic import ValidationError

from app.core.phone_numbers import normalize_phone_number
from app.schemas.contact import ContactCreate
from app.services.auth_service import AuthService


def test_valid_international_number():
    assert normalize_phone_number("+237612345678") == "+237612345678"


def test_surrounding_whitespace_is_removed():
    assert normalize_phone_number("  +237612345678  ") == "+237612345678"


@pytest.mark.parametrize(
    "phone_number",
    [
        "237612345678",       # Missing +
        "+0237612345678",     # Starts with zero
        "+237 612345678",     # Contains a space
        "+237-612345678",     # Contains a dash
        "+",                  # No digits
        "+1234567",           # Too few digits
        "+1234567890123456",  # Too many digits
        "",
    ],
)
def test_invalid_phone_numbers_are_rejected(phone_number):
    with pytest.raises(ValueError):
        normalize_phone_number(phone_number)


def test_contact_schema_uses_shared_validation():
    contact = ContactCreate(phone_number="  +237612345678  ")

    assert contact.phone_number == "+237612345678"


def test_contact_schema_rejects_invalid_number():
    with pytest.raises(ValidationError):
        ContactCreate(phone_number="237612345678")


def test_auth_service_uses_shared_validation():
    assert AuthService.validate_phone_number(
        " +237612345678 "
    ) == "+237612345678"
