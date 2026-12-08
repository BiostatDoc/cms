from enum import StrEnum


class Season(StrEnum):
    SPRING = "spring"
    MAYMESTER = "maymester"
    SUMMER = "summer"
    FALL = "fall"


TERM_PATTERN: str = "^[0-9]{4}-(" + "|".join(season.value for season in Season) + ")$"
COURSE_CODE_PATTERN: str = "^[A-Z]{3,4} [0-9]{3}[A-Z]?$"
