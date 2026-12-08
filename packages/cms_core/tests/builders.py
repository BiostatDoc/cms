import copy
from typing import Any

from cms_core.schema import LEVEL_NAMES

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


EMPTY_PARTS = (
    (("materials",), []),
    (("assessments",), []),
    (("rubrics",), []),
    (("cross_course_rules",), []),
)
