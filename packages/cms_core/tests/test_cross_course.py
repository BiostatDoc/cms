from typing import Any

import pytest
from builders import package_data, with_changes
from cms_core.lint.cross_course import check_cross_course
from cms_core.lint.findings import Finding, Severity
from cms_core.merge import merge
from cms_core.overlay import SectionOverlay
from cms_core.schema import CorePackage
from overlay_builders import overlay_data, week_entry

Changes = tuple[tuple[tuple[Any, ...], Any], ...]

NO_CUSTOM: Changes = ((("custom_assessments",), []),)


def rule(item: str, by_week: int, course: str | None, rule_id: str = "X02") -> dict[str, Any]:
    return {
        "id": rule_id,
        "description": "Needed early",
        "course": course,
        "item": item,
        "by_week": by_week,
    }


def related_package(code: str, rules: list[dict[str, Any]]) -> CorePackage:
    changes = ((("course", "code"), code), (("cross_course_rules",), rules))
    return CorePackage.model_validate(with_changes(package_data(), changes))


def late(source: str, rule_id: str, item: str, week: int, by_week: int) -> Finding:
    return Finding(
        rule="cross_course",
        severity=Severity.ERROR,
        item_id=item,
        message=f"{source} rule {rule_id} (Needed early): {item} is in week {week}, "
        f"after week {by_week}",
    )


def late_outcome(source: str, rule_id: str, outcome: str, week: int, by_week: int) -> Finding:
    name = {"LO01": "Data classification", "LO02": "Data summarization"}[outcome]
    return Finding(
        rule="cross_course",
        severity=Severity.ERROR,
        item_id=outcome,
        message=f"{source} rule {rule_id} (Needed early): {outcome} ({name}): "
        f"first linked item is in week {week}, after week {by_week}",
    )


def unplaced(source: str, rule_id: str, item: str, description: str = "Needed early") -> Finding:
    return Finding(
        rule="cross_course",
        severity=Severity.ERROR,
        item_id=item,
        message=f"{source} rule {rule_id} ({description}): {item} is not in the section plan",
    )


def own_rules(rules: list[dict[str, Any]]) -> Changes:
    return ((("cross_course_rules",), rules),)


STANDARD = [week_entry(1, ["M01"]), week_entry(2, ["A01"])]


@pytest.mark.parametrize(
    ("core_changes", "schedule", "related", "expected"),
    [
        pytest.param((), STANDARD, [], [], id="own-rule-met"),
        pytest.param(
            (),
            [week_entry(6, ["M01", "A01"])],
            [],
            [
                Finding(
                    rule="cross_course",
                    severity=Severity.ERROR,
                    item_id="LO01",
                    message="BIOS 700 rule X01 (Inference by week 5): LO01 (Data classification): "
                    "first linked item is in week 6, after week 5",
                )
            ],
            id="own-rule-late",
        ),
        pytest.param(
            (),
            [week_entry(2, ["A01"]), week_entry(6, ["M01"])],
            [],
            [],
            id="outcome-rule-uses-first-linked-week",
        ),
        pytest.param(
            (),
            [week_entry(5, ["M01"])],
            [],
            [],
            id="week-equal-to-limit-is-met",
        ),
        pytest.param(
            own_rules([rule("A01", 1, None, "X01")]),
            STANDARD,
            [],
            [late("BIOS 700", "X01", "A01", 2, 1)],
            id="own-rule-on-an-item-id",
        ),
        pytest.param(
            own_rules([rule("LO01", 1, "BIOS 700", "X01")]),
            [week_entry(2, ["M01"])],
            [],
            [late_outcome("BIOS 700", "X01", "LO01", 2, 1)],
            id="own-rule-naming-this-course",
        ),
        pytest.param(
            own_rules([rule("LO01", 1, "PUB 101", "X01")]),
            [week_entry(6, ["M01"])],
            [],
            [],
            id="own-rule-for-another-course-ignored",
        ),
        pytest.param(
            (),
            STANDARD,
            [related_package("BIOS 701", [rule("A01", 1, "BIOS 700")])],
            [late("BIOS 701", "X02", "A01", 2, 1)],
            id="related-rule-applied",
        ),
        pytest.param(
            (),
            STANDARD,
            [related_package("BIOS 701", [rule("A01", 1, "PUB 101")])],
            [],
            id="related-rule-for-another-course-ignored",
        ),
        pytest.param(
            (),
            STANDARD,
            [related_package("BIOS 701", [rule("A01", 1, None)])],
            [],
            id="related-rule-without-course-ignored",
        ),
        pytest.param(
            (),
            [],
            [],
            [unplaced("BIOS 700", "X01", "LO01", "Inference by week 5")],
            id="item-not-placed",
        ),
        pytest.param(
            (),
            [week_entry(6, ["M01", "A01"])],
            [CorePackage.model_validate(package_data())],
            [
                Finding(
                    rule="cross_course",
                    severity=Severity.ERROR,
                    item_id="LO01",
                    message="BIOS 700 rule X01 (Inference by week 5): LO01 (Data classification): "
                    "first linked item is in week 6, after week 5",
                )
            ],
            id="related-package-with-the-core-course-code-skipped",
        ),
        pytest.param(
            own_rules([rule("A01", 1, None, "X01")]),
            STANDARD,
            [related_package("BIOS 700", [rule("A01", 1, "BIOS 700", "X05")])],
            [late("BIOS 700", "X01", "A01", 2, 1)],
            id="same-course-related-rules-not-reported-twice",
        ),
        pytest.param(
            (),
            STANDARD,
            [
                related_package("BIOS 700", [rule("A01", 1, "BIOS 700", "X05")]),
                related_package("BIOS 701", [rule("A01", 1, "BIOS 700")]),
            ],
            [late("BIOS 701", "X02", "A01", 2, 1)],
            id="only-the-other-course-related-package-applies",
        ),
        pytest.param(
            (),
            [],
            [related_package("BIOS 701", [rule("A01", 1, "BIOS 700")])],
            [
                unplaced("BIOS 700", "X01", "LO01", "Inference by week 5"),
                unplaced("BIOS 701", "X02", "A01"),
            ],
            id="own-rules-before-related-rules",
        ),
    ],
)
def test_check_cross_course(
    core_changes: Changes,
    schedule: list[dict[str, Any]],
    related: list[CorePackage],
    expected: list[Finding],
) -> None:
    # given
    core = CorePackage.model_validate(with_changes(package_data(), core_changes))
    overlay = SectionOverlay.model_validate(
        with_changes(overlay_data(), (*NO_CUSTOM, (("schedule",), schedule)))
    )
    plan = merge(core, overlay)

    # when
    findings = check_cross_course(plan, core, related)

    # then
    assert findings == expected
