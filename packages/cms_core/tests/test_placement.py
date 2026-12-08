from typing import Any

import pytest
from builders import package_data, with_changes
from cms_core.lint.findings import Finding, Severity
from cms_core.lint.placement import check_placement
from cms_core.merge import merge
from cms_core.overlay import SectionOverlay
from cms_core.schema import CorePackage
from overlay_builders import overlay_data, week_entry

Changes = tuple[tuple[tuple[Any, ...], Any], ...]

LATE_MATERIAL: Changes = ((("materials", 0, "placement", "latest_week"), 5),)
NO_CUSTOM: Changes = ((("custom_assessments",), []),)
CYCLE: Changes = ((("materials", 0, "placement", "after"), ["A01"]),)


def window(item_id: str, title: str, week: int, earliest: int, latest: int) -> Finding:
    return Finding(
        rule="placement",
        severity=Severity.ERROR,
        item_id=item_id,
        message=f"{item_id} ({title}) is in week {week} "
        f"but must be in weeks {earliest} to {latest}",
    )


def order(item_id: str, title: str, week: int, dep: str, dep_week: int) -> Finding:
    detail = (
        f"both are in week {week} and {dep} is listed later"
        if week == dep_week
        else f"{dep} is in week {dep_week}"
    )
    return Finding(
        rule="placement",
        severity=Severity.ERROR,
        item_id=item_id,
        message=f"{item_id} ({title}) must come after {dep}, but {detail}",
    )


A01 = "Homework 1"
M01 = "Variables and measurement"


@pytest.mark.parametrize(
    ("core_changes", "schedule", "expected"),
    [
        pytest.param((), [week_entry(1, ["M01"]), week_entry(2, ["A01"])], [], id="inside-window"),
        pytest.param(
            (),
            [week_entry(1, ["M01", "A01"])],
            [window("A01", A01, 1, 2, 3)],
            id="too-early",
        ),
        pytest.param(
            (),
            [week_entry(1, ["M01"]), week_entry(4, ["A01"])],
            [window("A01", A01, 4, 2, 3)],
            id="too-late",
        ),
        pytest.param(
            (),
            [week_entry(3, ["M01", "A01"])],
            [window("M01", M01, 3, 1, 2)],
            id="material-too-late",
        ),
        pytest.param(
            (),
            [week_entry(2, ["M01", "A01"])],
            [],
            id="same-week-correct-order",
        ),
        pytest.param(
            (),
            [week_entry(2, ["A01", "M01"])],
            [order("A01", A01, 2, "M01", 2)],
            id="same-week-wrong-order",
        ),
        pytest.param(
            LATE_MATERIAL,
            [week_entry(2, ["A01"]), week_entry(3, ["M01"])],
            [order("A01", A01, 2, "M01", 3)],
            id="dependency-in-later-week",
        ),
        pytest.param((), [week_entry(2, ["A01"])], [], id="unplaced-dependency-skipped"),
        pytest.param((), [week_entry(1, ["M01"])], [], id="unplaced-item-skipped"),
        pytest.param(
            ((("assessments", 0, "placement"), None),),
            [week_entry(1, ["M01", "A01"])],
            [],
            id="item-without-placement-ignored",
        ),
        pytest.param(
            (*LATE_MATERIAL, *CYCLE),
            [week_entry(1, ["M01"]), week_entry(2, ["A01"])],
            [order("M01", M01, 1, "A01", 2)],
            id="circular-after-chain-terminates",
        ),
        pytest.param(
            (),
            [week_entry(3, ["A01"]), week_entry(2, ["M01"])],
            [],
            id="week-entries-given-out-of-order",
        ),
        pytest.param(
            (),
            [week_entry(1, ["M01", "A01"]), week_entry(2, ["A01"])],
            [window("A01", A01, 1, 2, 3)],
            id="duplicate-first-occurrence-out-of-window",
        ),
        pytest.param(
            (),
            [week_entry(1, ["M01"]), week_entry(2, ["A01", "M01"])],
            [],
            id="duplicate-uses-first-occurrence",
        ),
    ],
)
def test_check_placement(
    core_changes: Changes, schedule: list[dict[str, Any]], expected: list[Finding]
) -> None:
    # given
    core = CorePackage.model_validate(with_changes(package_data(), core_changes))
    overlay = SectionOverlay.model_validate(
        with_changes(overlay_data(), (*NO_CUSTOM, (("schedule",), schedule)))
    )
    plan = merge(core, overlay)

    # when
    findings = check_placement(plan, core)

    # then
    assert findings == expected
