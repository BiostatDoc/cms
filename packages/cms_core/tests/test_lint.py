from collections.abc import Sequence

import pytest
from builders import package_data, with_changes
from cms_core.lint import Finding, Severity, lint
from cms_core.lint.findings import has_errors
from cms_core.merge import merge
from cms_core.overlay import SectionOverlay
from cms_core.schema import CorePackage
from overlay_builders import overlay_data, week_entry


def make(severity: Severity, item_id: str | None, message: str) -> Finding:
    return Finding(rule="test", severity=severity, item_id=item_id, message=message)


CLEAN = (
    (("materials", 0, "learning_outcomes"), ["LO01", "LO02"]),
    (("assessments", 0, "learning_outcomes"), ["LO01", "LO02"]),
    (("assessments", 0, "weight"), 1.0),
)
RELATED_RULE = {
    "id": "X09",
    "description": "Needed early",
    "course": "BIOS 700",
    "item": "A01",
    "by_week": 1,
}


def related_package() -> CorePackage:
    changes = ((("course", "code"), "BIOS 701"), (("cross_course_rules",), [RELATED_RULE]))
    return CorePackage.model_validate(with_changes(package_data(), changes))


@pytest.mark.parametrize(
    ("core_changes", "overlay_changes", "related", "expected"),
    [
        pytest.param(CLEAN, (), [], [], id="clean-plan"),
        pytest.param(
            (*CLEAN, (("assessments", 0, "locked"), False)),
            (
                (("schedule",), [week_entry(1, ["M01"])]),
                (("custom_assessments", 0, "weight"), 1.0),
            ),
            [],
            [("warning", "A01"), ("warning", "LO01"), ("warning", "LO02"), ("warning", "R01")],
            id="warning-only",
        ),
        pytest.param(
            (),
            ((("schedule",), [week_entry(1, ["M01", "M01"])]),),
            [],
            [
                ("error", None),
                ("error", "A01"),
                ("error", "LO02"),
                ("error", "M01"),
                ("warning", "LO01"),
                ("warning", "LO02"),
                ("warning", "R01"),
            ],
            id="errors-sorted-by-item-id",
        ),
        pytest.param(
            ((("assessments", 0, "locked"), False),),
            ((("schedule",), [week_entry(1, ["M01"])]),),
            [],
            [
                ("error", None),
                ("error", "LO02"),
                ("warning", "A01"),
                ("warning", "LO01"),
                ("warning", "LO02"),
                ("warning", "R01"),
            ],
            id="errors-before-warnings",
        ),
        pytest.param(
            CLEAN,
            ((("schedule",), [week_entry(1, ["M01", "A01"])]),),
            [],
            [("error", "A01")],
            id="placement-rule-runs",
        ),
        pytest.param(
            CLEAN,
            (),
            [related_package()],
            [("error", "A01")],
            id="cross-course-rule-from-related-package-runs",
        ),
        pytest.param(
            (*CLEAN, (("assessments", 0, "weight"), 0.5)),
            (),
            [],
            [("error", None)],
            id="weights-rule-runs",
        ),
        pytest.param(
            (*CLEAN, (("assessments", 0, "learning_outcomes"), ["LO01"])),
            (),
            [],
            [("warning", "LO02")],
            id="lo-coverage-rule-runs",
        ),
        pytest.param(
            (*CLEAN, (("assessments", 0, "accreditation_artifact"), True)),
            (),
            [],
            [("info", "A01")],
            id="accreditation-artifacts-rule-runs",
        ),
        pytest.param(
            (
                *CLEAN,
                (("assessments", 0, "learning_outcomes"), ["LO01"]),
                (("assessments", 0, "accreditation_artifact"), True),
            ),
            (),
            [],
            [("warning", "LO02"), ("info", "A01")],
            id="info-sorts-after-warning",
        ),
    ],
)
def test_lint(
    core_changes: tuple[tuple[tuple[object, ...], object], ...],
    overlay_changes: tuple[tuple[tuple[object, ...], object], ...],
    related: list[CorePackage],
    expected: list[tuple[str, str]],
) -> None:
    # given
    core = CorePackage.model_validate(with_changes(package_data(), core_changes))
    overlay = SectionOverlay.model_validate(with_changes(overlay_data(), overlay_changes))
    plan = merge(core, overlay)

    # when
    findings = lint(plan, core, related)

    # then
    assert [(found.severity.value, found.item_id) for found in findings] == expected


@pytest.mark.parametrize(
    ("findings", "expected"),
    [
        pytest.param([], False, id="no-findings"),
        pytest.param([make(Severity.WARNING, "A01", "w")], False, id="warning-only"),
        pytest.param([make(Severity.INFO, None, "i")], False, id="info-only"),
        pytest.param([make(Severity.ERROR, "A01", "e")], True, id="error-only"),
        pytest.param(
            [make(Severity.INFO, None, "i"), make(Severity.ERROR, "A01", "e")],
            True,
            id="error-among-others",
        ),
    ],
)
def test_has_errors(findings: Sequence[Finding], expected: bool) -> None:
    # given
    items = findings

    # when
    result = has_errors(items)

    # then
    assert result is expected
