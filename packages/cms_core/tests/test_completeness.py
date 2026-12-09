from typing import Any

import pytest
from builders import POINTS_RANGE, package_data, rubric, with_changes
from cms_core.lint.completeness import check_completeness
from cms_core.lint.findings import Finding, Severity
from cms_core.merge import merge
from cms_core.overlay import SectionOverlay
from cms_core.schema import CorePackage
from overlay_builders import overlay_data, week_entry

Changes = tuple[tuple[tuple[Any, ...], Any], ...]

COMPLETE_CORE: Changes = ((("materials", 0, "learning_outcomes"), ["LO01", "LO02"]),)
UNLOCKED_ASSESSMENT: Changes = (
    *COMPLETE_CORE,
    (("assessments", 0, "locked"), False),
)
UNLOCKED_MATERIAL: Changes = (
    *COMPLETE_CORE,
    (("materials", 0, "locked"), False),
)
TWO_MATERIALS: Changes = (
    (
        ("materials",),
        [
            {
                "id": "M01",
                "title": "Variables",
                "kind": "lecture",
                "learning_outcomes": ["LO01", "LO02"],
            },
            {"id": "M02", "title": "Summaries", "kind": "reading", "locked": False},
        ],
    ),
)
NO_SCHEDULE: Changes = ((("schedule",), []), (("custom_assessments",), []))
SHARED_RUBRIC: Changes = (
    *COMPLETE_CORE,
    (
        ("assessments",),
        [
            package_data()["assessments"][0],
            {
                "id": "A02",
                "title": "Homework 2",
                "kind": "assignment",
                "rubric": "R01",
                "locked": False,
            },
        ],
    ),
)


def finding(rule_id: str | None, severity: Severity, text: str) -> Finding:
    return Finding(rule="completeness", severity=severity, item_id=rule_id, message=text)


def unused_rubric(rubric_id: str) -> Finding:
    return finding(
        rubric_id,
        Severity.WARNING,
        f"rubric {rubric_id} (Describing data) is not used by any assessment in the section plan",
    )


UNUSED_RUBRIC = unused_rubric("R01")


@pytest.mark.parametrize(
    ("core_changes", "overlay_changes", "expected"),
    [
        pytest.param(COMPLETE_CORE, (), [], id="complete-plan"),
        pytest.param(
            COMPLETE_CORE,
            ((("schedule",), [week_entry(1, ["M01"])]),),
            [
                finding(
                    "A01",
                    Severity.ERROR,
                    "locked assessment A01 (Homework 1) is not in the section plan",
                ),
                UNUSED_RUBRIC,
            ],
            id="missing-locked-assessment",
        ),
        pytest.param(
            COMPLETE_CORE,
            ((("schedule",), [week_entry(2, ["A01"])]),),
            [
                finding(
                    "M01",
                    Severity.ERROR,
                    "locked material M01 (Variables and measurement) is not in the section plan",
                ),
                finding(
                    "LO02",
                    Severity.ERROR,
                    "learning outcome LO02 (Data summarization) "
                    "has no linked item in the section plan",
                ),
            ],
            id="missing-locked-material",
        ),
        pytest.param(
            UNLOCKED_ASSESSMENT,
            ((("schedule",), [week_entry(1, ["M01"])]),),
            [
                finding(
                    "A01",
                    Severity.WARNING,
                    "unlocked assessment A01 (Homework 1) is not in the section plan",
                ),
                UNUSED_RUBRIC,
            ],
            id="missing-unlocked-assessment",
        ),
        pytest.param(
            TWO_MATERIALS,
            ((("schedule",), [week_entry(1, ["M01"]), week_entry(2, ["A01"])]),),
            [
                finding(
                    "M02",
                    Severity.WARNING,
                    "unlocked material M02 (Summaries) is not in the section plan",
                )
            ],
            id="missing-unlocked-material",
        ),
        pytest.param(
            COMPLETE_CORE,
            ((("schedule",), [week_entry(1, ["M01"]), week_entry(2, ["A01", "M01"])]),),
            [
                finding(
                    "M01",
                    Severity.ERROR,
                    "M01 (Variables and measurement) appears 2 times (weeks 1, 2); "
                    "it should appear once",
                )
            ],
            id="duplicate-in-two-weeks",
        ),
        pytest.param(
            COMPLETE_CORE,
            ((("schedule",), [week_entry(5, ["M01"]), week_entry(2, ["A01", "M01"])]),),
            [
                finding(
                    "M01",
                    Severity.ERROR,
                    "M01 (Variables and measurement) appears 2 times (weeks 2, 5); "
                    "it should appear once",
                )
            ],
            id="duplicate-weeks-are-sorted",
        ),
        pytest.param(
            UNLOCKED_ASSESSMENT,
            ((("schedule",), [week_entry(1, ["M01"]), week_entry(2, ["A01", "A01"])]),),
            [
                finding(
                    "A01",
                    Severity.ERROR,
                    "A01 (Homework 1) appears 2 times (weeks 2, 2); it should appear once",
                )
            ],
            id="duplicate-unlocked-item-is-still-an-error",
        ),
        pytest.param(
            COMPLETE_CORE,
            ((("schedule",), [week_entry(1, ["M01", "M01", "M01"]), week_entry(2, ["A01"])]),),
            [
                finding(
                    "M01",
                    Severity.ERROR,
                    "M01 (Variables and measurement) appears 3 times (weeks 1, 1, 1); "
                    "it should appear once",
                )
            ],
            id="triplicate-is-one-finding",
        ),
        pytest.param(
            (),
            (),
            [
                finding(
                    "LO02",
                    Severity.ERROR,
                    "learning outcome LO02 (Data summarization) "
                    "has no linked item in the section plan",
                )
            ],
            id="outcome-with-no-linked-item",
        ),
        pytest.param(
            COMPLETE_CORE,
            ((("schedule",), [week_entry(2, ["A01"])]),),
            [
                finding(
                    "M01",
                    Severity.ERROR,
                    "locked material M01 (Variables and measurement) is not in the section plan",
                ),
                finding(
                    "LO02",
                    Severity.ERROR,
                    "learning outcome LO02 (Data summarization) "
                    "has no linked item in the section plan",
                ),
            ],
            id="outcome-only-linked-by-missing-item",
        ),
        pytest.param(
            COMPLETE_CORE,
            NO_SCHEDULE,
            [
                finding(
                    "M01",
                    Severity.ERROR,
                    "locked material M01 (Variables and measurement) is not in the section plan",
                ),
                finding(
                    "A01",
                    Severity.ERROR,
                    "locked assessment A01 (Homework 1) is not in the section plan",
                ),
                finding(
                    "LO01",
                    Severity.ERROR,
                    "learning outcome LO01 (Data classification) "
                    "has no linked item in the section plan",
                ),
                finding(
                    "LO02",
                    Severity.ERROR,
                    "learning outcome LO02 (Data summarization) "
                    "has no linked item in the section plan",
                ),
                UNUSED_RUBRIC,
            ],
            id="empty-plan-reports-everything",
        ),
        pytest.param(
            UNLOCKED_MATERIAL,
            (
                (("schedule",), [week_entry(2, ["A01"])]),
                (("custom_assessments",), []),
            ),
            [
                finding(
                    "M01",
                    Severity.WARNING,
                    "unlocked material M01 (Variables and measurement) is not in the section plan",
                ),
                finding(
                    "LO02",
                    Severity.ERROR,
                    "learning outcome LO02 (Data summarization) "
                    "has no linked item in the section plan",
                ),
            ],
            id="unlocked-missing-still-leaves-outcome-uncovered",
        ),
        pytest.param(COMPLETE_CORE, (), [], id="rubric-used-by-placed-assessment"),
        pytest.param(UNLOCKED_ASSESSMENT, (), [], id="rubric-used-by-placed-unlocked-assessment"),
        pytest.param(
            (*COMPLETE_CORE, (("assessments", 0, "rubric"), None)),
            (),
            [UNUSED_RUBRIC],
            id="rubric-named-by-no-assessment",
        ),
        pytest.param(
            (
                *COMPLETE_CORE,
                (
                    ("rubrics",),
                    [
                        rubric("points_range", POINTS_RANGE, "R01"),
                        rubric("points_range", POINTS_RANGE, "R02"),
                    ],
                ),
            ),
            (),
            [unused_rubric("R02")],
            id="two-rubrics-one-unused",
        ),
        pytest.param(
            (
                *COMPLETE_CORE,
                (("assessments", 0, "rubric"), None),
                (
                    ("rubrics",),
                    [
                        rubric("points_range", POINTS_RANGE, "R02"),
                        rubric("points_range", POINTS_RANGE, "R01"),
                    ],
                ),
            ),
            (),
            [unused_rubric("R02"), unused_rubric("R01")],
            id="unused-rubrics-follow-core-order",
        ),
        pytest.param(
            (
                *COMPLETE_CORE,
                (("assessments", 0, "rubric"), None),
                (("rubrics",), []),
            ),
            (),
            [],
            id="core-without-rubrics",
        ),
        pytest.param(
            SHARED_RUBRIC,
            (),
            [
                finding(
                    "A02",
                    Severity.WARNING,
                    "unlocked assessment A02 (Homework 2) is not in the section plan",
                )
            ],
            id="rubric-shared-one-placed",
        ),
    ],
)
def test_check_completeness(
    core_changes: Changes, overlay_changes: Changes, expected: list[Finding]
) -> None:
    # given
    core = CorePackage.model_validate(with_changes(package_data(), core_changes))
    overlay = SectionOverlay.model_validate(with_changes(overlay_data(), overlay_changes))
    plan = merge(core, overlay)

    # when
    findings = check_completeness(plan, core)

    # then
    assert findings == expected
