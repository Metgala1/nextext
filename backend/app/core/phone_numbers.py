
import re


E164_PATTERN = re.compile(r"^\+[1-9]\d{7,14}$")


def normalize_phone_number(phone_number: str) -> str:
    """
    Validate and normalize a phone number to the E.164 representation.

    This function removes surrounding whitespace but does not guess
    country codes or convert local phone numbers.
    """
    normalized = phone_number.strip()

    if not E164_PATTERN.fullmatch(normalized):
        raise ValueError(
            "Phone number must use international format, "
            "for example +237XXXXXXXXX."
        )

    return normalized
