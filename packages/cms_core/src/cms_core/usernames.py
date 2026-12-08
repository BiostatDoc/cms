import re
from typing import Annotated

from pydantic import BeforeValidator, WithJsonSchema

USERNAME_PATTERN: str = "^[a-z]{2,12}[0-9]{0,3}$"


def validate_username(value: str) -> str:
    lowered = value.lower()
    if not value.isascii() or re.fullmatch(USERNAME_PATTERN, lowered) is None:
        raise ValueError(
            f"{value!r} is not a username; use lowercase letters and digits, like jdoe or jdoe2"
        )
    return lowered


def _validate_if_text(value: object) -> object:
    return validate_username(value) if isinstance(value, str) else value


Username = Annotated[
    str,
    BeforeValidator(_validate_if_text),
    WithJsonSchema({"type": "string", "pattern": USERNAME_PATTERN}),
]
