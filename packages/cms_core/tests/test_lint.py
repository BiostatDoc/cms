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


@pytest.mark.parametrize(
    ("core_changes", "overlay_changes", "expected"),
    [
        pytest.param(
            ((("materials", 0, "learning_outcomes"), ["LO01", "LO02"]),),
            (),
            [],
            id="clean-plan",
        ),
        pytest.param(
            (
                (("materials", 0, "learning_outcomes"), ["LO01", "LO02"]),
                (("assessments", 0, "locked"), False),
            ),
            ((("schedule",), [week_entry(1, ["M01"])]),),
            [("warning", "A01")],
            id="warning-only",
        ),
        pytest.param(
            (),
            ((("schedule",), [week_entry(1, ["M01", "M01"])]),),
            [("error", "A01"), ("error", "LO02"), ("error", "M01")],
            id="errors-sorted-by-item-id",
        ),
        pytest.param(
            ((("assessments", 0, "locked"), False),),
            ((("schedule",), [week_entry(1, ["M01"])]),),
            [("error", "LO02"), ("warning", "A01")],
            id="errors-before-warnings",
        ),
    ],
)
def test_lint(
    core_changes: tuple[tuple[tuple[object, ...], object], ...],
    overlay_changes: tuple[tuple[tuple[object, ...], object], ...],
    expected: list[tuple[str, str]],
) -> None:
    # given
    core = CorePackage.model_validate(with_changes(package_data(), core_changes))
    overlay = SectionOverlay.model_validate(with_changes(overlay_data(), overlay_changes))
    plan = merge(core, overlay)

    # when
    findings = lint(plan, core)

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
