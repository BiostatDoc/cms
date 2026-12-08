from typing import Any

import pytest
from builders import package_data, with_changes
from cms_core.lint.findings import Finding, Severity
from cms_core.lint.weights import check_weights
from cms_core.merge import merge
from cms_core.overlay import SectionOverlay
from cms_core.schema import CorePackage
from overlay_builders import custom_assessment, overlay_data, week_entry

Changes = tuple[tuple[tuple[Any, ...], Any], ...]


def core_weight(value: float) -> Changes:
    return ((("assessments", 0, "weight"), value),)


def custom_weight(value: float) -> Changes:
    return ((("custom_assessments", 0, "weight"), value),)


def wrong_total(total: str) -> list[Finding]:
    message = f"assessment weights add up to {total} but must total 1.000"
    return [Finding(rule="weights", severity=Severity.ERROR, item_id=None, message=message)]


NO_ASSESSMENTS: list[Finding] = [
    Finding(
        rule="weights",
        severity=Severity.ERROR,
        item_id=None,
        message="the section plan has no assessments",
    )
]
TWICE: Changes = ((("schedule",), [week_entry(2, ["A01"]), week_entry(3, ["A01"])]),)


@pytest.mark.parametrize(
    ("core_changes", "overlay_changes", "expected"),
    [
        pytest.param(core_weight(1.0), custom_weight(0.0), [], id="exactly-one"),
        pytest.param(core_weight(0.9995), custom_weight(0.0), [], id="just-under-passes"),
        pytest.param(core_weight(1.0), custom_weight(0.0005), [], id="just-over-passes"),
        pytest.param(core_weight(0.999), custom_weight(0.0), [], id="boundary-under-passes"),
        pytest.param(core_weight(1.0), custom_weight(0.001), [], id="boundary-over-passes"),
        pytest.param(
            core_weight(1.0), custom_weight(0.002), wrong_total("1.002"), id="just-too-high"
        ),
        pytest.param(
            core_weight(0.998), custom_weight(0.0), wrong_total("0.998"), id="just-too-low"
        ),
        pytest.param(core_weight(0.99), custom_weight(0.0), wrong_total("0.990"), id="too-low"),
        pytest.param(core_weight(1.0), custom_weight(0.2), wrong_total("1.200"), id="custom-over"),
        pytest.param(core_weight(0.6), custom_weight(0.4), [], id="custom-weights-counted"),
        pytest.param(core_weight(0.0), custom_weight(0.0), wrong_total("0.000"), id="all-zero"),
        pytest.param(
            core_weight(1.0),
            (
                (("schedule",), [week_entry(1, ["M01"])]),
                *custom_weight(0.0),
            ),
            wrong_total("0.000"),
            id="unplaced-core-assessment-not-counted",
        ),
        pytest.param(
            core_weight(0.5),
            (*TWICE, *custom_weight(0.0)),
            [],
            id="each-placement-counts",
        ),
        pytest.param(
            core_weight(1.0),
            ((("schedule",), [week_entry(1, ["M01"])]), (("custom_assessments",), [])),
            NO_ASSESSMENTS,
            id="no-assessments",
        ),
        pytest.param(
            core_weight(0.5),
            (
                (("schedule",), [week_entry(2, ["A01"])]),
                (
                    ("custom_assessments",),
                    [custom_assessment("UA01", 4), custom_assessment("UA02", 4)],
                ),
            ),
            wrong_total("0.500"),
            id="several-custom-assessments",
        ),
    ],
)
def test_check_weights(
    core_changes: Changes, overlay_changes: Changes, expected: list[Finding]
) -> None:
    # given
    core = CorePackage.model_validate(with_changes(package_data(), core_changes))
    overlay = SectionOverlay.model_validate(with_changes(overlay_data(), overlay_changes))
    plan = merge(core, overlay)

    # when
    findings = check_weights(plan)

    # then
    assert findings == expected
