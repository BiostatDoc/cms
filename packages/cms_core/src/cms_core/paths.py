from typing import Annotated

from pydantic import AfterValidator


def validate_relative_path(value: str) -> str:
    segments = value.replace("\\", "/").split("/")
    is_unsafe = (
        not value.strip()
        or any(ord(character) < 32 or ord(character) == 127 for character in value)
        or value.startswith(("/", "\\"))
        or value[1:2] == ":"
        or any(segment.strip(" ") == ".." for segment in segments)
    )
    if is_unsafe:
        raise ValueError(f"{value!r} is not a relative path inside the course folder")
    return value


RelativePath = Annotated[str, AfterValidator(validate_relative_path)]
