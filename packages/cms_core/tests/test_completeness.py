from typing import Any

import pytest
from builders import package_data, with_changes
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


def finding(rule_id: str | None, severity: Severity, text: str) -> Finding:
    return Finding(rule="completeness", severity=severity, item_id=rule_id, message=text)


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
                )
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
                )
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
