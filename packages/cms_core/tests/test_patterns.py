import re
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext

import pytest
from cms_core.overlay import SectionOverlay
from cms_core.patterns import (
    COURSE_CODE_PATTERN,
    TERM_PATTERN,
    Season,
    validate_course_code,
    validate_term,
)
from cms_core.schema import CorePackage

NEWLINE = chr(10)
NON_BREAKING_SPACE = chr(0xA0)


Expectation = Callable[[str], AbstractContextManager]


def accepted(value: str) -> AbstractContextManager:
    return nullcontext()


def not_a_course_code(value: str) -> AbstractContextManager:
    message = f"{value!r} is not a course code; use a code like BIOS 700 or BIOS 702L"
    return pytest.raises(ValueError, match=re.escape(message))


def not_a_term(value: str) -> AbstractContextManager:
    seasons = ", ".join(season.value for season in Season)
    message = (
        f"{value!r} is not a term; use a year and a season like 2027-fall (seasons: {seasons})"
    )
    return pytest.raises(ValueError, match=re.escape(message))


@pytest.mark.parametrize(
    ("value", "expectation"),
    [
        pytest.param("BIOS 700", accepted, id="four-letter"),
        pytest.param("BIOS 702L", accepted, id="lab-suffix"),
        pytest.param("PUB 101", accepted, id="three-letter"),
        pytest.param("bios 700", not_a_course_code, id="lowercase"),
        pytest.param("BIOS700", not_a_course_code, id="no-space"),
        pytest.param("BIOS  700", not_a_course_code, id="two-spaces"),
        pytest.param("BIOS 700 ", not_a_course_code, id="trailing-space"),
        pytest.param(" BIOS 700", not_a_course_code, id="leading-space"),
        pytest.param("BIOS 700" + NEWLINE, not_a_course_code, id="trailing-newline"),
        pytest.param(
            "BIOS" + NON_BREAKING_SPACE + "700", not_a_course_code, id="non-breaking-space"
        ),
        pytest.param("BIOS 70", not_a_course_code, id="two-digits"),
        pytest.param("BIOS 700LL", not_a_course_code, id="two-suffix-letters"),
        pytest.param("", not_a_course_code, id="empty"),
    ],
)
def test_validate_course_code(value: str, expectation: Expectation) -> None:
    # given
    expected = value

    # when
    with expectation(value):
        result = validate_course_code(value)

        # then
        assert result == expected


@pytest.mark.parametrize(
    ("value", "expectation"),
    [
        pytest.param("2027-fall", accepted, id="fall"),
        pytest.param("2027-maymester", accepted, id="maymester"),
        pytest.param("2027-winter", not_a_term, id="unknown-season"),
        pytest.param("2027-Fall", not_a_term, id="capitalised"),
        pytest.param("2027fall", not_a_term, id="no-hyphen"),
        pytest.param("20277-fall", not_a_term, id="five-digit-year"),
        pytest.param("2027-fall" + NEWLINE, not_a_term, id="trailing-newline"),
        pytest.param("", not_a_term, id="empty"),
    ],
)
def test_validate_term(value: str, expectation: Expectation) -> None:
    # given
    expected = value

    # when
    with expectation(value):
        result = validate_term(value)

        # then
        assert result == expected


def test_course_code_json_schema() -> None:
    # given
    models = (CorePackage, SectionOverlay)

    # when
    schemas = [model.model_json_schema() for model in models]

    # then
    code = schemas[0]["$defs"]["CourseInfo"]["properties"]["code"]
    rule_course = schemas[0]["$defs"]["CrossCourseRule"]["properties"]["course"]
    core = schemas[1]["properties"]["core"]
    assert code["pattern"] == COURSE_CODE_PATTERN
    assert core["pattern"] == COURSE_CODE_PATTERN
    assert rule_course["anyOf"] == [
        {"type": "string", "pattern": COURSE_CODE_PATTERN},
        {"type": "null"},
    ]


def test_term_json_schema() -> None:
    # given
    model = SectionOverlay

    # when
    schema = model.model_json_schema()

    # then
    assert schema["properties"]["term"]["pattern"] == TERM_PATTERN
