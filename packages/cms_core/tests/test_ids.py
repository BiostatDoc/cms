import re
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from typing import Any

import pytest
from cms_core.ids import (
    AssessmentId,
    CriterionId,
    CustomAssessmentId,
    CustomItemId,
    LearningOutcomeId,
    MaterialId,
    RubricId,
    RuleId,
    validate_id,
)
from cms_core.overlay import SectionOverlay
from cms_core.schema import CorePackage
from pydantic import BaseModel, TypeAdapter, ValidationError

NEWLINE = chr(10)
ARABIC_TWO = chr(0x0662)

TWO_DIGITS = "{2}"
TWO_OR_THREE = "{2,3}"

KINDS = [
    pytest.param(
        LearningOutcomeId,
        "LO",
        TWO_DIGITS,
        "a learning outcome id; use LO and two digits, like LO01",
        id="learning-outcome",
    ),
    pytest.param(
        MaterialId,
        "M",
        TWO_OR_THREE,
        "a material id; use M and two or three digits, like M01",
        id="material",
    ),
    pytest.param(
        AssessmentId,
        "A",
        TWO_OR_THREE,
        "an assessment id; use A and two or three digits, like A01",
        id="assessment",
    ),
    pytest.param(
        CriterionId,
        "C",
        TWO_DIGITS,
        "a criterion id; use C and two digits, like C01",
        id="criterion",
    ),
    pytest.param(
        RubricId,
        "R",
        TWO_OR_THREE,
        "a rubric id; use R and two or three digits, like R01",
        id="rubric",
    ),
    pytest.param(
        RuleId,
        "X",
        TWO_DIGITS,
        "a rule id; use X and two digits, like X01",
        id="rule",
    ),
    pytest.param(
        CustomItemId,
        "U",
        TWO_OR_THREE,
        "a custom item id; use U and two or three digits, like U01",
        id="custom-item",
    ),
    pytest.param(
        CustomAssessmentId,
        "UA",
        TWO_OR_THREE,
        "a custom assessment id; use UA and two or three digits, like UA01",
        id="custom-assessment",
    ),
]


def accepted(value: str, description: str) -> AbstractContextManager:
    return nullcontext()


def rejected(value: str, description: str) -> AbstractContextManager:
    message = f"{value!r} is not {description}"
    return pytest.raises(ValidationError, match=re.escape(message))


def candidates(prefix: str, digits: str) -> list[tuple[str, Callable[[str, str], Any]]]:
    longest = 3 if digits == TWO_OR_THREE else 2
    return [
        (prefix + "01", accepted),
        (prefix + "1" * longest, accepted),
        ("Q01", rejected),
        (prefix.lower() + "01", rejected),
        (prefix + "1", rejected),
        (prefix + "1" * (longest + 1), rejected),
        (prefix + "0" + ARABIC_TWO, rejected),
        (prefix + "01" + NEWLINE, rejected),
        (" " + prefix + "01", rejected),
        (prefix + "01 ", rejected),
        ("", rejected),
    ]


def invalid_value(value: str, description: str) -> AbstractContextManager:
    message = f"{value!r} is not {description}"
    return pytest.raises(ValueError, match=re.escape(message))


LEARNING_OUTCOME_PATTERN = "^LO[0-9]{2}$"
LEARNING_OUTCOME = "a learning outcome id"
MATERIAL_PATTERN = "^M[0-9]{2,3}$"
MATERIAL = "a material id"


@pytest.mark.parametrize(
    ("value", "pattern", "description", "expectation"),
    [
        pytest.param("LO01", LEARNING_OUTCOME_PATTERN, LEARNING_OUTCOME, accepted, id="valid"),
        pytest.param("LO1", LEARNING_OUTCOME_PATTERN, LEARNING_OUTCOME, invalid_value, id="short"),
        pytest.param(
            "LO01" + NEWLINE,
            LEARNING_OUTCOME_PATTERN,
            LEARNING_OUTCOME,
            invalid_value,
            id="newline",
        ),
        pytest.param("M101", MATERIAL_PATTERN, MATERIAL, accepted, id="three-digits"),
        pytest.param("M1000", MATERIAL_PATTERN, MATERIAL, invalid_value, id="four-digits"),
    ],
)
def test_validate_id(
    value: str,
    pattern: str,
    description: str,
    expectation: Callable[[str, str], AbstractContextManager],
) -> None:
    # given
    expected = value

    # when
    with expectation(value, description):
        result = validate_id(value, pattern, description)

        # then
        assert result == expected


@pytest.mark.parametrize(("id_type", "prefix", "digits", "description"), KINDS)
def test_id_types(id_type: type[str], prefix: str, digits: str, description: str) -> None:
    # given
    adapter = TypeAdapter(id_type)

    # when
    outcomes = []
    for value, expectation in candidates(prefix, digits):
        with expectation(value, description):
            outcomes.append(adapter.validate_python(value))

    # then
    assert outcomes == [prefix + "01", prefix + "1" * (3 if digits == TWO_OR_THREE else 2)]


ID_TYPES = [kind.values[0] for kind in KINDS]


@pytest.mark.parametrize("id_type", ID_TYPES)
@pytest.mark.parametrize(
    "bad_value", [pytest.param(700, id="integer"), pytest.param(None, id="none")]
)
def test_id_types_non_string(id_type: type[str], bad_value: object) -> None:
    # given
    adapter = TypeAdapter(id_type)

    # when
    with pytest.raises(ValidationError, match="valid string"):
        adapter.validate_python(bad_value)


@pytest.mark.parametrize(
    ("id_type", "wrong_kind_value", "description"),
    [
        pytest.param(
            RubricId,
            "X01",
            "a rubric id; use R and two or three digits, like R01",
            id="rule-id-on-rubric",
        ),
        pytest.param(
            MaterialId,
            "A01",
            "a material id; use M and two or three digits, like M01",
            id="assessment-id-on-material",
        ),
        pytest.param(
            AssessmentId,
            "M01",
            "an assessment id; use A and two or three digits, like A01",
            id="material-id-on-assessment",
        ),
        pytest.param(
            CustomItemId,
            "UA01",
            "a custom item id; use U and two or three digits, like U01",
            id="custom-assessment-id-on-custom-item",
        ),
        pytest.param(
            CustomAssessmentId,
            "U01",
            "a custom assessment id; use UA and two or three digits, like UA01",
            id="custom-item-id-on-custom-assessment",
        ),
        pytest.param(
            CriterionId,
            "R01",
            "a criterion id; use C and two digits, like C01",
            id="rubric-id-on-criterion",
        ),
    ],
)
def test_id_types_wrong_kind(id_type: type[str], wrong_kind_value: str, description: str) -> None:
    # given
    adapter = TypeAdapter(id_type)

    # when
    with rejected(wrong_kind_value, description) as error:
        adapter.validate_python(wrong_kind_value)

    # then
    assert repr(wrong_kind_value) in str(error.value)


@pytest.mark.parametrize(
    ("model", "definition", "pattern"),
    [
        pytest.param(CorePackage, "LearningOutcome", "^LO[0-9]{2}$", id="learning-outcome"),
        pytest.param(CorePackage, "Material", "^M[0-9]{2,3}$", id="material"),
        pytest.param(CorePackage, "Assessment", "^A[0-9]{2,3}$", id="assessment"),
        pytest.param(CorePackage, "Criterion", "^C[0-9]{2}$", id="criterion"),
        pytest.param(CorePackage, "Rubric", "^R[0-9]{2,3}$", id="rubric"),
        pytest.param(CorePackage, "CrossCourseRule", "^X[0-9]{2}$", id="rule"),
        pytest.param(SectionOverlay, "CustomItem", "^U[0-9]{2,3}$", id="custom-item"),
        pytest.param(SectionOverlay, "CustomAssessment", "^UA[0-9]{2,3}$", id="custom-assessment"),
    ],
)
def test_id_json_schema(model: type[BaseModel], definition: str, pattern: str) -> None:
    # given
    schema = model.model_json_schema()

    # when
    exported = schema["$defs"][definition]["properties"]["id"]

    # then
    assert exported["pattern"] == pattern
    assert exported["type"] == "string"
