import re
from functools import partial
from typing import Annotated

from pydantic import AfterValidator, WithJsonSchema


def validate_id(value: str, pattern: str, description: str) -> str:
    if re.fullmatch(pattern, value) is None:
        raise ValueError(f"{value!r} is not {description}")
    return value


def _id_type(pattern: str, description: str) -> type[str]:
    return Annotated[
        str,
        AfterValidator(partial(validate_id, pattern=pattern, description=description)),
        WithJsonSchema({"type": "string", "pattern": pattern}),
    ]


LearningOutcomeId = _id_type(
    "^LO[0-9]{2}$", "a learning outcome id; use LO and two digits, like LO01"
)
MaterialId = _id_type("^M[0-9]{2,3}$", "a material id; use M and two or three digits, like M01")
AssessmentId = _id_type(
    "^A[0-9]{2,3}$", "an assessment id; use A and two or three digits, like A01"
)
CriterionId = _id_type("^C[0-9]{2}$", "a criterion id; use C and two digits, like C01")
RubricId = _id_type("^R[0-9]{2,3}$", "a rubric id; use R and two or three digits, like R01")
RuleId = _id_type("^X[0-9]{2}$", "a rule id; use X and two digits, like X01")
CustomItemId = _id_type(
    "^U[0-9]{2,3}$", "a custom item id; use U and two or three digits, like U01"
)
CustomAssessmentId = _id_type(
    "^UA[0-9]{2,3}$",
    "a custom assessment id; use UA and two or three digits, like UA01",
)
