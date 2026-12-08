import re
from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, WithJsonSchema


class Season(StrEnum):
    SPRING = "spring"
    MAYMESTER = "maymester"
    SUMMER = "summer"
    FALL = "fall"


TERM_PATTERN: str = "^[0-9]{4}-(" + "|".join(season.value for season in Season) + ")$"
COURSE_CODE_PATTERN: str = "^[A-Z]{3,4} [0-9]{3}[A-Z]?$"


def validate_course_code(value: str) -> str:
    if re.fullmatch(COURSE_CODE_PATTERN, value) is None:
        raise ValueError(f"{value!r} is not a course code; use a code like BIOS 700 or BIOS 702L")
    return value


def validate_term(value: str) -> str:
    if re.fullmatch(TERM_PATTERN, value) is None:
        seasons = ", ".join(season.value for season in Season)
        raise ValueError(
            f"{value!r} is not a term; use a year and a season like 2027-fall (seasons: {seasons})"
        )
    return value


CourseCode = Annotated[
    str,
    AfterValidator(validate_course_code),
    WithJsonSchema({"type": "string", "pattern": COURSE_CODE_PATTERN}),
]
Term = Annotated[
    str,
    AfterValidator(validate_term),
    WithJsonSchema({"type": "string", "pattern": TERM_PATTERN}),
]
