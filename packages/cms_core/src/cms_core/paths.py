from typing import Annotated

from pydantic import AfterValidator


def _unsafe_reason(value: str) -> str | None:
    if not value.strip():
        return "it is empty"
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        return "it contains a control character"
    if value.startswith(("/", "\\")):
        return "it is absolute"
    if value[1:2] == ":":
        return "it has a drive letter"
    segments = value.replace("\\", "/").split("/")
    if any(segment.strip(" ") == ".." for segment in segments):
        return "it goes up a folder with '..'"
    return None


def validate_relative_path(value: str) -> str:
    reason = _unsafe_reason(value)
    if reason is not None:
        raise ValueError(f"{value!r} is not a relative path inside the course folder: {reason}")
    return value


RelativePath = Annotated[str, AfterValidator(validate_relative_path)]
