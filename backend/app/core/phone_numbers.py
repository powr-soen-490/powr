# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""The phone number rule shared by user and restaurant details.

Phone numbers are personal data: callers never log them or repeat them in error messages.
"""

import re

# Digits with the usual separators and an optional leading +, e.g. +1 (514) 555-0100.
PHONE_NUMBER_PATTERN = re.compile(r"\+?[0-9 ().-]+")
MIN_PHONE_DIGITS = 7
MAX_PHONE_DIGITS = 15  # E.164


def is_phone_number(value: str) -> bool:
    """Whether the trimmed value looks like a phone number."""
    digits = sum(character.isdigit() for character in value)
    return (
        PHONE_NUMBER_PATTERN.fullmatch(value) is not None
        and MIN_PHONE_DIGITS <= digits <= MAX_PHONE_DIGITS
    )
