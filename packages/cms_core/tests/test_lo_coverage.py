from typing import Any

import pytest
from builders import package_data, with_changes
from cms_core.lint.findings import Finding, Severity
from cms_core.lint.lo_coverage import check_lo_coverage
from cms_core.merge import merge
from cms_core.overlay import SectionOverlay
from cms_core.schema import CorePackage
from overlay_builders import custom_assessment, overlay_data, week_entry

Changes = tuple[tuple[tuple[Any, ...], Any], ...]


def not_assessed(outcome_id: str, name: str) -> Finding:
    return Finding(
        rule="lo_coverage",
        severity=Severity.WARNING,
        item_id=outcome_id,
        message=f"learning outcome {outcome_id} ({name}) is not assessed by any "
        "assessment with a rubric in the section plan",
    )


LO01 = not_assessed("LO01", "Data classification")
LO02 = not_assessed("LO02", "Data summarization")
BOTH: Changes = ((("assessments", 0, "learning_outcomes"), ["LO01", "LO02"]),)
NO_RUBRIC: Changes = ((("assessments", 0, "rubric"), None),)
SECOND_ASSESSMENT = {
    "id": "A02",
    "title": "Homework 2",
    "kind": "assignment",
    "learning_outcomes": ["LO02"],
    "rubric": "R01",
}


def schedule(*item_ids: str) -> Changes:
    return ((("schedule",), [week_entry(1, ["M01"]), week_entry(2, list(item_ids))]),)


@pytest.mark.parametrize(
    ("core_changes", "overlay_changes", "expected"),
    [
        pytest.param(BOTH, (), [], id="covered"),
        pytest.param((), (), [LO02], id="not-assessed"),
        pytest.param((*BOTH, *NO_RUBRIC), (), [LO01, LO02], id="assessed-without-rubric"),
        pytest.param(NO_RUBRIC, (), [LO01, LO02], id="no-rubric-and-not-assessed"),
        pytest.param(
            (
                (("assessments",), [{**SECOND_ASSESSMENT, "rubric": None}]),
                (("assessments", 0, "learning_outcomes"), ["LO02"]),
            ),
            schedule("A02"),
            [LO01, LO02],
            id="assessment-without-rubric-covering-lo02",
        ),
        pytest.param(
            (
                (
                    ("assessments",),
                    [
                        {
                            "id": "A01",
                            "title": "Homework 1",
                            "kind": "assignment",
                            "learning_outcomes": ["LO01", "LO02"],
                        },
                        SECOND_ASSESSMENT,
                    ],
                ),
            ),
            schedule("A01", "A02"),
            [LO01],
            id="second-assessment-with-rubric-covers",
        ),
        pytest.param(
            ((("materials", 0, "learning_outcomes"), ["LO01", "LO02"]),),
            (),
            [LO02],
            id="material-link-does-not-count",
        ),
        pytest.param(
            (*BOTH, (("assessments", 0, "learning_outcomes"), ["LO01", "LO01", "LO02", "LO02"])),
            (),
            [],
            id="repeated-outcome-in-one-assessment",
        ),
        pytest.param(((("assessments",), []),), schedule(), [LO01, LO02], id="no-assessments"),
        pytest.param(
            (*BOTH, (("assessments", 0, "locked"), False)),
            (),
            [],
            id="unlocked-assessment-in-plan-counts",
        ),
        pytest.param(
            (*BOTH, (("assessments", 0, "locked"), False)),
            schedule(),
            [LO01, LO02],
            id="unlocked-assessment-left-out-does-not-count",
        ),
        pytest.param(
            (),
            (
                (
                    ("custom_assessments",),
                    [custom_assessment("UA01"), custom_assessment("UA02", 4)],
                ),
            ),
            [LO02],
            id="custom-assessment-does-not-count",
        ),
    ],
)
def test_check_lo_coverage(
    core_changes: Changes, overlay_changes: Changes, expected: list[Finding]
) -> None:
    # given
    core = CorePackage.model_validate(with_changes(package_data(), core_changes))
    overlay = SectionOverlay.model_validate(with_changes(overlay_data(), overlay_changes))
    plan = merge(core, overlay)

    # when
    findings = check_lo_coverage(plan, core)

    # then
    assert findings == expected
