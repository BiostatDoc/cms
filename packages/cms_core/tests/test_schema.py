import copy
from contextlib import AbstractContextManager, nullcontext
from typing import Any

import pytest
from cms_core.schema import LEVEL_NAMES, Assessment, CorePackage, Material, PlacementRule, Rubric
from pydantic import ValidationError

POINTS = (10, 10), (8, 8), (5, 5), (0, 0)
POINTS_RANGE = (9, 10), (7, 8), (4, 6), (0, 3)
PERCENTAGE = (100, 100), (80, 80), (60, 60), (0, 0)
PERCENTAGE_RANGE = (90, 100), (70, 89), (50, 69), (0, 49)
NO_POINTS = (None, None), (None, None), (None, None), (None, None)


def levels(bounds: tuple[tuple[Any, Any], ...]) -> dict[str, dict[str, Any]]:
    return {
        name: {"description": f"{name} work", "min": low, "max": high}
        for name, (low, high) in zip(LEVEL_NAMES, bounds, strict=True)
    }


def criterion(criterion_id: str, bounds: tuple[tuple[Any, Any], ...]) -> dict[str, Any]:
    return {
        "id": criterion_id,
        "name": "Variable classification",
        "alignment": "Supports LO01",
        "levels": levels(bounds),
    }


def rubric(
    rubric_type: str,
    bounds: tuple[tuple[Any, Any], ...],
    rubric_id: str = "R01",
) -> dict[str, Any]:
    return {
        "id": rubric_id,
        "title": "Describing data",
        "type": rubric_type,
        "criteria": [criterion("C01", bounds)],
    }


def material(material_id: str = "M01") -> dict[str, Any]:
    return {
        "id": material_id,
        "title": "Variables and measurement",
        "kind": "lecture",
        "learning_outcomes": ["LO01"],
        "placement": {"earliest_week": 1, "latest_week": 2},
    }


def package_data() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "version": "2027.1",
        "course": {
            "code": "BIOS 700",
            "title": "Introduction to Biostatistics",
            "credit_hours": 3,
            "weeks": 15,
        },
        "learning_outcomes": [
            {"id": "LO01", "name": "Data classification", "text": "Identify variable types."},
            {"id": "LO02", "name": "Data summarization", "text": "Calculate summaries."},
        ],
        "materials": [material()],
        "assessments": [
            {
                "id": "A01",
                "title": "Homework 1",
                "kind": "assignment",
                "learning_outcomes": ["LO01"],
                "rubric": "R01",
                "placement": {"earliest_week": 2, "latest_week": 3, "after": ["M01"]},
            }
        ],
        "rubrics": [rubric("points_range", POINTS_RANGE)],
        "cross_course_rules": [
            {"id": "X01", "description": "Inference by week 5", "item": "LO01", "by_week": 5}
        ],
    }


MISSING = object()


def with_changes(
    data: dict[str, Any], changes: tuple[tuple[tuple[Any, ...], Any], ...]
) -> dict[str, Any]:
    result = copy.deepcopy(data)
    for path, value in changes:
        target = result
        for key in path[:-1]:
            target = target[key]
        if value is MISSING:
            del target[path[-1]]
        else:
            target[path[-1]] = value
    return result


def raises(pattern: str) -> AbstractContextManager[Any]:
    return pytest.raises(ValidationError, match=pattern)


ok = nullcontext()
EMPTY_PARTS = (
    (("materials",), []),
    (("assessments",), []),
    (("rubrics",), []),
    (("cross_course_rules",), []),
)


@pytest.mark.parametrize(
    ("earliest", "latest", "expectation"),
    [
        pytest.param(1, 2, ok, id="valid-window"),
        pytest.param(3, 3, ok, id="single-week"),
        pytest.param(4, 2, raises("earliest_week"), id="earliest-after-latest"),
        pytest.param(0, 2, raises("earliest_week"), id="earliest-below-one"),
        pytest.param(1, 0, raises("latest_week"), id="latest-below-one"),
    ],
)
def test_placement_rule(earliest: int, latest: int, expectation: AbstractContextManager) -> None:
    # given
    data = {"earliest_week": earliest, "latest_week": latest}

    # when
    with expectation:
        rule = PlacementRule.model_validate(data)

        # then
        assert (rule.earliest_week, rule.latest_week, rule.after) == (earliest, latest, [])


@pytest.mark.parametrize(
    ("data", "expectation"),
    [
        pytest.param(rubric("points", POINTS), ok, id="points"),
        pytest.param(rubric("points_range", POINTS_RANGE), ok, id="points-range"),
        pytest.param(rubric("percentage", PERCENTAGE), ok, id="percentage"),
        pytest.param(rubric("percentage_range", PERCENTAGE_RANGE), ok, id="percentage-range"),
        pytest.param(rubric("no_points", NO_POINTS), ok, id="no-points"),
        pytest.param(
            rubric("no_points", ((1, None),) + NO_POINTS[1:]),
            raises("excellent"),
            id="no-points-with-min",
        ),
        pytest.param(
            rubric("points_range", ((9, None),) + POINTS_RANGE[1:]),
            raises("excellent"),
            id="points-range-missing-max",
        ),
        pytest.param(
            rubric("points_range", ((None, None),) + POINTS_RANGE[1:]),
            raises("excellent"),
            id="points-range-missing-both",
        ),
        pytest.param(
            rubric("points", ((10, 9),) + POINTS[1:]),
            raises("excellent"),
            id="points-min-not-max",
        ),
        pytest.param(
            rubric("percentage", ((100, 90),) + PERCENTAGE[1:]),
            raises("excellent"),
            id="percentage-min-not-max",
        ),
        pytest.param(
            rubric("points_range", ((10, 9),) + POINTS_RANGE[1:]),
            raises("excellent"),
            id="min-above-max",
        ),
        pytest.param(
            rubric("percentage_range", ((90, 120),) + PERCENTAGE_RANGE[1:]),
            raises("excellent"),
            id="percentage-max-120",
        ),
        pytest.param(
            rubric("percentage_range", PERCENTAGE_RANGE[:3] + ((-5, 49),)),
            raises("poor"),
            id="percentage-min-negative",
        ),
        pytest.param(
            rubric("points_range", ((9, 10), (8, 9)) + POINTS_RANGE[2:]),
            raises("satisfactory"),
            id="overlapping-levels",
        ),
        pytest.param(
            rubric("points_range", ((7, 8), (9, 10)) + POINTS_RANGE[2:]),
            raises("satisfactory"),
            id="levels-out-of-order",
        ),
        pytest.param(
            rubric("percentage_range", ((100, 100), (70, 99), (50, 69), (0, 49))),
            ok,
            id="percentage-range-at-100",
        ),
        pytest.param(
            rubric("percentage_range", PERCENTAGE_RANGE[:1] + ((70, 120),) + PERCENTAGE_RANGE[2:]),
            raises("satisfactory"),
            id="percentage-max-120-lower-level",
        ),
        pytest.param(
            rubric("points_range", ((7, 8), (7, 7)) + POINTS_RANGE[2:]),
            raises("satisfactory"),
            id="min-equals-lower-max",
        ),
        pytest.param(
            rubric("points_range", ((7, 8), (6.5, 6.9), (4, 6), (0, 3))),
            ok,
            id="adjacent-fractional-levels",
        ),
        pytest.param(
            rubric("points_range", POINTS_RANGE[:2] + ((3, 6), (0, 3))),
            raises("poor"),
            id="deep-overlap-unsatisfactory-poor",
        ),
        pytest.param(
            rubric("points_range", POINTS_RANGE[:2] + ((0, 3), (4, 6))),
            raises("poor"),
            id="deep-order-unsatisfactory-poor",
        ),
        pytest.param(
            rubric("no_points", (((None, 5),) + NO_POINTS[1:])),
            raises("excellent"),
            id="no-points-with-max",
        ),
        pytest.param(
            rubric("points", ((10, None),) + POINTS[1:]),
            raises("excellent"),
            id="points-missing-max",
        ),
        pytest.param(
            rubric("points_range", ((float("nan"), float("nan")),) + POINTS_RANGE[1:]),
            raises("excellent"),
            id="nan-level",
        ),
        pytest.param(
            rubric("points_range", POINTS_RANGE[:3] + ((0, float("inf")),)),
            raises("poor"),
            id="infinite-level",
        ),
        pytest.param(
            {
                **rubric("points", POINTS),
                "criteria": [
                    {
                        **criterion("C01", POINTS),
                        "levels": {
                            name: level for name, level in levels(POINTS).items() if name != "poor"
                        },
                    }
                ],
            },
            raises("poor"),
            id="missing-level",
        ),
        pytest.param(
            {
                **rubric("points", POINTS),
                "criteria": [
                    {
                        **criterion("C01", POINTS),
                        "levels": {**levels(POINTS), "superb": levels(POINTS)["poor"]},
                    }
                ],
            },
            raises("superb"),
            id="unknown-level-key",
        ),
        pytest.param(
            {**rubric("points", POINTS), "extra": 1},
            raises("Extra inputs are not permitted"),
            id="extra-key-on-rubric",
        ),
        pytest.param(
            {**rubric("points", POINTS), "criteria": []},
            raises("at least 1 item"),
            id="no-criteria",
        ),
        pytest.param(
            {
                **rubric("points", POINTS),
                "criteria": [criterion("C01", POINTS), criterion("C01", POINTS)],
            },
            raises("C01"),
            id="duplicate-criterion-id",
        ),
        pytest.param(
            {**rubric("points", POINTS), "id": "rubric-1"},
            raises("rubric-1"),
            id="bad-id-pattern",
        ),
    ],
)
def test_rubric(data: dict[str, Any], expectation: AbstractContextManager) -> None:
    # given
    expected_id = data["id"]

    # when
    with expectation:
        result = Rubric.model_validate(data)

        # then
        assert result.id == expected_id


@pytest.mark.parametrize(
    ("changes", "expectation"),
    [
        pytest.param((), ok, id="valid-full-package"),
        pytest.param(EMPTY_PARTS, ok, id="learning-outcomes-only"),
        pytest.param(
            ((("learning_outcomes", 1, "id"), "LO01"),), raises("LO01"), id="duplicate-lo-id"
        ),
        pytest.param(
            ((("materials",), [material("M01"), material("M01")]),),
            raises("M01"),
            id="duplicate-material-id",
        ),
        pytest.param(
            (
                (
                    ("cross_course_rules",),
                    [
                        {"id": "X01", "description": "a", "item": "LO01", "by_week": 5},
                        {"id": "X01", "description": "b", "item": "LO02", "by_week": 6},
                    ],
                ),
            ),
            raises("X01"),
            id="duplicate-rule-id",
        ),
        pytest.param(
            ((("materials", 0, "learning_outcomes"), ["LO09"]),),
            raises("LO09"),
            id="unknown-lo-in-material",
        ),
        pytest.param(
            ((("assessments", 0, "learning_outcomes"), ["LO09"]),),
            raises("LO09"),
            id="unknown-lo-in-assessment",
        ),
        pytest.param(((("assessments", 0, "rubric"), "R09"),), raises("R09"), id="unknown-rubric"),
        pytest.param(
            ((("assessments", 0, "placement", "after"), ["M09"]),),
            raises("M09"),
            id="after-unknown-id",
        ),
        pytest.param(
            ((("assessments", 0, "placement", "after"), ["A01"]),),
            raises("A01"),
            id="after-itself",
        ),
        pytest.param(
            ((("materials", 0, "placement", "latest_week"), 16),),
            raises("M01"),
            id="material-latest-week-beyond-course",
        ),
        pytest.param(
            ((("assessments", 0, "placement", "latest_week"), 16),),
            raises("A01"),
            id="assessment-latest-week-beyond-course",
        ),
        pytest.param(
            ((("cross_course_rules", 0, "item"), "LO09"),),
            raises("LO09"),
            id="own-rule-unknown-item",
        ),
        pytest.param(
            (
                (("cross_course_rules", 0, "course"), "BIOS 700"),
                (("cross_course_rules", 0, "item"), "LO09"),
            ),
            raises("LO09"),
            id="own-rule-by-code-unknown-item",
        ),
        pytest.param(
            ((("cross_course_rules", 0, "by_week"), 16),),
            raises("X01"),
            id="own-rule-week-beyond-course",
        ),
        pytest.param(
            (
                (
                    ("cross_course_rules",),
                    [
                        {
                            "id": "X01",
                            "description": "lab",
                            "course": "BIOS 701",
                            "item": "LO09",
                            "by_week": 20,
                        }
                    ],
                ),
            ),
            ok,
            id="other-course-rule-unchecked",
        ),
        pytest.param(
            ((("course", "credit_hours"), 0),), raises("credit_hours"), id="credit-hours-0"
        ),
        pytest.param(
            ((("course", "credit_hours"), 13),), raises("credit_hours"), id="credit-hours-13"
        ),
        pytest.param(((("course", "credit_hours"), 1),), ok, id="credit-hours-1"),
        pytest.param(((("course", "credit_hours"), 12),), ok, id="credit-hours-12"),
        pytest.param(((("course", "weeks"), 0),), raises("weeks"), id="weeks-0"),
        pytest.param(((("course", "weeks"), 31),), raises("weeks"), id="weeks-31"),
        pytest.param(
            ((("course", "weeks"), 30), (("materials", 0, "placement", "latest_week"), 30)),
            ok,
            id="weeks-30",
        ),
        pytest.param(
            ((("assessments", 0, "weight"), -0.1),), raises("weight"), id="weight-below-0"
        ),
        pytest.param(
            ((("assessments", 0, "weight"), 1.1),), raises("weight"), id="weight-above-1"
        ),
        pytest.param(((("assessments", 0, "weight"), 1),), ok, id="weight-1"),
        pytest.param(
            ((("assessments", 0, "weight"), float("nan")),), raises("weight"), id="weight-nan"
        ),
        pytest.param(
            ((("materials", 0, "placement", "latest_week"), 15),),
            ok,
            id="latest-week-equals-weeks",
        ),
        pytest.param(
            ((("cross_course_rules", 0, "by_week"), 15),), ok, id="rule-week-equals-weeks"
        ),
        pytest.param(
            ((("cross_course_rules", 0, "by_week"), 0),), raises("by_week"), id="rule-week-0"
        ),
        pytest.param(
            (
                (
                    ("assessments",),
                    [
                        {**package_data()["assessments"][0]},
                        {**package_data()["assessments"][0]},
                    ],
                ),
            ),
            raises("A01"),
            id="duplicate-assessment-id",
        ),
        pytest.param(
            ((("rubrics",), [rubric("points", POINTS), rubric("points", POINTS)]),),
            raises("R01"),
            id="duplicate-rubric-id",
        ),
        pytest.param(
            ((("rubrics",), [rubric("points", POINTS), rubric("points", POINTS, "R02")]),),
            ok,
            id="same-criterion-id-in-two-rubrics",
        ),
        pytest.param(
            ((("assessments", 0, "placement", "after"), ["LO01"]),),
            raises("LO01"),
            id="after-learning-outcome",
        ),
        pytest.param(
            (
                (("assessments", 0, "placement", "after"), ["M01", "M02"]),
                (("materials",), [material("M01"), material("M02")]),
            ),
            ok,
            id="after-several-ids",
        ),
        pytest.param(
            ((("materials",), [material("M999")]), (("assessments", 0, "placement", "after"), [])),
            ok,
            id="material-id-three-digits",
        ),
        pytest.param(
            ((("materials",), [material("M9999")]),), raises("M9999"), id="material-id-four-digits"
        ),
        pytest.param(
            ((("materials",), [material("M1")]),), raises("M1"), id="material-id-one-digit"
        ),
        pytest.param(
            ((("assessments", 0, "id"), "A1"),), raises("A1"), id="assessment-id-one-digit"
        ),
        pytest.param(
            ((("rubrics", 0, "criteria", 0, "id"), "C1"),),
            raises("C1"),
            id="criterion-id-one-digit",
        ),
        pytest.param(
            ((("cross_course_rules", 0, "id"), "X1"),), raises("X1"), id="rule-id-one-digit"
        ),
        pytest.param(
            ((("materials", 0, "surprise"), 1),),
            raises("Extra inputs are not permitted"),
            id="extra-key-in-material",
        ),
        pytest.param(
            ((("course", "surprise"), 1),),
            raises("Extra inputs are not permitted"),
            id="extra-key-in-course",
        ),
        pytest.param(((("schema_version",), "1"),), raises("schema_version"), id="version-string"),
        pytest.param(
            ((("learning_outcomes",), MISSING),), raises("learning_outcomes"), id="no-los"
        ),
        pytest.param(((("version",), MISSING),), raises("version"), id="no-version"),
        pytest.param(((("course",), MISSING),), raises("course"), id="no-course"),
        pytest.param(((("schema_version",), MISSING),), raises("schema_version"), id="no-schema"),
        pytest.param(((("extra",), 1),), raises("Extra inputs are not permitted"), id="extra-key"),
        pytest.param(((("schema_version",), 2),), raises("schema_version"), id="bad-version"),
        pytest.param(
            ((("learning_outcomes", 0, "id"), "LO1"),), raises("LO1"), id="bad-lo-id-pattern"
        ),
    ],
)
def test_core_package(
    changes: tuple[tuple[tuple[Any, ...], Any], ...], expectation: AbstractContextManager
) -> None:
    # given
    data = with_changes(package_data(), changes)

    # when
    with expectation:
        package = CorePackage.model_validate(data)

        # then
        assert package.course.code == "BIOS 700"


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        pytest.param((), {"LO01", "LO02", "M01", "A01", "R01"}, id="full-package"),
        pytest.param(EMPTY_PARTS, {"LO01", "LO02"}, id="learning-outcomes-only"),
    ],
)
def test_item_ids(changes: tuple[tuple[tuple[Any, ...], Any], ...], expected: set[str]) -> None:
    # given
    package = CorePackage.model_validate(with_changes(package_data(), changes))

    # when
    ids = package.item_ids()

    # then
    assert ids == expected


@pytest.mark.parametrize(
    ("model", "data", "field", "default"),
    [
        pytest.param(Material, material(), "locked", True, id="material-locked"),
        pytest.param(
            Assessment, package_data()["assessments"][0], "locked", True, id="assessment-locked"
        ),
        pytest.param(
            Assessment, package_data()["assessments"][0], "weight", 0.0, id="assessment-weight"
        ),
        pytest.param(
            Assessment,
            package_data()["assessments"][0],
            "accreditation_artifact",
            False,
            id="assessment-artifact",
        ),
    ],
)
def test_schema_model(
    model: type[Material | Assessment], data: dict[str, Any], field: str, default: bool | float
) -> None:
    # given
    instance = model.model_validate(data)

    # when
    value = getattr(instance, field)

    # then
    assert value == default
    with pytest.raises(ValidationError, match="frozen"):
        setattr(instance, field, not default)
