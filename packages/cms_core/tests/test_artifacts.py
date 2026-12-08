from typing import Any

import pytest
from builders import package_data, with_changes
from cms_core.lint.artifacts import report_accreditation_artifacts
from cms_core.lint.findings import Finding, Severity
from cms_core.merge import merge
from cms_core.overlay import SectionOverlay
from cms_core.schema import CorePackage
from overlay_builders import overlay_data, week_entry

Changes = tuple[tuple[tuple[Any, ...], Any], ...]


def info(item_id: str, message: str) -> Finding:
    return Finding(
        rule="accreditation_artifacts",
        severity=Severity.INFO,
        item_id=item_id,
        message=message,
    )


FLAGGED: Changes = ((("assessments", 0, "accreditation_artifact"), True),)
TWO_FLAGGED: Changes = (
    (
        ("assessments",),
        [
            {
                "id": "A01",
                "title": "Homework 1",
                "kind": "assignment",
                "learning_outcomes": ["LO01"],
                "accreditation_artifact": True,
            },
            {
                "id": "A02",
                "title": "Final project",
                "kind": "project",
                "learning_outcomes": ["LO01", "LO02"],
                "accreditation_artifact": True,
            },
            {"id": "A03", "title": "Quiz", "kind": "quiz"},
        ],
    ),
)
THREE_WEEKS: Changes = (
    (
        ("schedule",),
        [week_entry(2, ["A01"]), week_entry(3, ["A02", "A03"])],
    ),
)


@pytest.mark.parametrize(
    ("core_changes", "overlay_changes", "expected"),
    [
        pytest.param((), (), [], id="none-flagged"),
        pytest.param(
            FLAGGED,
            (),
            [info("A01", "A01 Homework 1: week 2, LOs LO01")],
            id="one-flagged",
        ),
        pytest.param(
            TWO_FLAGGED,
            THREE_WEEKS,
            [
                info("A01", "A01 Homework 1: week 2, LOs LO01"),
                info("A02", "A02 Final project: week 3, LOs LO01, LO02"),
            ],
            id="two-flagged-and-one-not",
        ),
        pytest.param(
            FLAGGED,
            ((("schedule",), [week_entry(1, ["M01"])]),),
            [],
            id="flagged-but-not-placed",
        ),
        pytest.param(
            FLAGGED,
            ((("schedule",), [week_entry(2, ["A01"]), week_entry(4, ["A01"])]),),
            [
                info("A01", "A01 Homework 1: week 2, LOs LO01"),
                info("A01", "A01 Homework 1: week 4, LOs LO01"),
            ],
            id="placed-twice-is-reported-twice",
        ),
        pytest.param(
            (*FLAGGED, (("assessments", 0, "learning_outcomes"), [])),
            (),
            [info("A01", "A01 Homework 1: week 2, LOs none")],
            id="no-outcomes",
        ),
    ],
)
def test_report_accreditation_artifacts(
    core_changes: Changes, overlay_changes: Changes, expected: list[Finding]
) -> None:
    # given
    core = CorePackage.model_validate(with_changes(package_data(), core_changes))
    overlay = SectionOverlay.model_validate(with_changes(overlay_data(), overlay_changes))
    plan = merge(core, overlay)

    # when
    findings = report_accreditation_artifacts(plan)

    # then
    assert findings == expected
