from contextlib import AbstractContextManager, nullcontext
from typing import Any

import pytest
from builders import package_data, with_changes
from cms_core.merge import MergeError, SectionPlan, merge
from cms_core.overlay import SectionOverlay
from cms_core.schema import CorePackage
from overlay_builders import custom_assessment, custom_item, overlay_data, week_entry

ok = nullcontext()


def merge_error(match: str) -> AbstractContextManager:
    return pytest.raises(MergeError, match=match)


def build_plan(
    core_changes: tuple[tuple[tuple[Any, ...], Any], ...] = (),
    overlay_changes: tuple[tuple[tuple[Any, ...], Any], ...] = (),
) -> SectionPlan:
    core = CorePackage.model_validate(with_changes(package_data(), core_changes))
    overlay = SectionOverlay.model_validate(with_changes(overlay_data(), overlay_changes))
    return merge(core, overlay)


def week_ids(plan: SectionPlan) -> list[tuple[int, list[str]]]:
    return [(week.week, [item.id for item in week.items]) for week in plan.weeks]


HAPPY_CORE = (
    (("assessments", 0, "weight"), 0.25),
    (("assessments", 0, "accreditation_artifact"), True),
)
HAPPY_OVERLAY = ((("custom_assessments", 0, "weight"), 0.1),)
SHORT_COURSE = (
    (("course", "weeks"), 3),
    (("cross_course_rules",), []),
)
HAPPY_WEEKS = [(1, ["M01", "U01"]), (2, ["A01"]), (3, ["UA01"])]
HAPPY_DETAILS = {
    "M01": {
        "category": "material",
        "kind": "lecture",
        "source": "core",
        "locked": True,
        "learning_outcomes": ["LO01"],
        "rubric": None,
        "weight": 0.0,
        "accreditation_artifact": False,
        "position": 0,
    },
    "U01": {
        "category": "material",
        "kind": "video",
        "source": "instructor",
        "locked": False,
        "learning_outcomes": [],
        "rubric": None,
        "weight": 0.0,
        "accreditation_artifact": False,
        "position": 1,
    },
    "A01": {
        "category": "assessment",
        "kind": "assignment",
        "source": "core",
        "locked": True,
        "learning_outcomes": ["LO01"],
        "rubric": "R01",
        "weight": 0.25,
        "accreditation_artifact": True,
        "position": 0,
    },
    "UA01": {
        "category": "assessment",
        "kind": "assignment",
        "source": "instructor",
        "locked": False,
        "learning_outcomes": [],
        "rubric": None,
        "weight": 0.1,
        "accreditation_artifact": False,
        "position": 0,
    },
}


@pytest.mark.parametrize(
    ("core_changes", "overlay_changes", "expectation", "expected_weeks", "details"),
    [
        pytest.param(HAPPY_CORE, HAPPY_OVERLAY, ok, HAPPY_WEEKS, HAPPY_DETAILS, id="happy-path"),
        pytest.param(
            (),
            ((("core",), "PUB 101"),),
            merge_error("PUB 101"),
            [],
            {},
            id="course-mismatch",
        ),
        pytest.param(
            (),
            ((("core_version",), "2027.2"),),
            merge_error("2027.2"),
            [],
            {},
            id="version-mismatch",
        ),
        pytest.param(
            (),
            ((("schedule",), [week_entry(1, ["M99"])]),),
            merge_error("M99"),
            [],
            {},
            id="unknown-id",
        ),
        pytest.param(
            (),
            ((("schedule",), [week_entry(1, ["LO01"])]),),
            merge_error("LO01"),
            [],
            {},
            id="learning-outcome-id-is-not-an-item",
        ),
        pytest.param(
            (),
            ((("schedule",), [week_entry(1, ["R01"])]),),
            merge_error("R01"),
            [],
            {},
            id="rubric-id-is-not-an-item",
        ),
        pytest.param(
            (),
            ((("schedule",), [week_entry(16, ["M01"])]),),
            merge_error("schedule week 16"),
            [],
            {},
            id="schedule-week-beyond-course",
        ),
        pytest.param(
            (),
            ((("custom_assessments",), [custom_assessment("UA01", 16)]),),
            merge_error("custom assessment UA01 in week 16"),
            [],
            {},
            id="custom-assessment-week-beyond-course",
        ),
        pytest.param(
            (),
            ((("schedule",), [week_entry(15, ["M01"])]),),
            ok,
            [(3, ["UA01"]), (15, ["M01"])],
            {},
            id="last-week-of-course",
        ),
        pytest.param(
            (),
            (
                (("schedule",), []),
                (("custom_assessments",), [custom_assessment("UA01", 5)]),
            ),
            ok,
            [(5, ["UA01"])],
            {},
            id="custom-assessment-in-week-without-schedule-entry",
        ),
        pytest.param(
            (),
            ((("schedule",), []), (("custom_assessments",), [])),
            ok,
            [],
            {},
            id="empty-overlay",
        ),
        pytest.param(
            (),
            (
                (
                    ("schedule",),
                    [week_entry(2, ["A01"]), week_entry(1, ["M01"], [custom_item()])],
                ),
                (("custom_assessments",), []),
            ),
            ok,
            [(1, ["M01", "U01"]), (2, ["A01"])],
            {},
            id="weeks-sorted-ascending",
        ),
        pytest.param(
            (),
            (
                (
                    ("schedule",),
                    [week_entry(1, ["M01", "A01"], [custom_item("U02"), custom_item("U01")])],
                ),
                (("custom_assessments",), [custom_assessment("UA01", 1)]),
            ),
            ok,
            [(1, ["M01", "A01", "U02", "U01", "UA01"])],
            {},
            id="order-within-week",
        ),
        pytest.param(
            (),
            ((("schedule",), [week_entry(1, ["M01"]), week_entry(2, ["M01"])]),),
            ok,
            [(1, ["M01"]), (2, ["M01"]), (3, ["UA01"])],
            {},
            id="duplicate-core-id-kept-twice",
        ),
        pytest.param(
            (),
            ((("schedule",), [week_entry(1, ["M01", "M01"])]),),
            ok,
            [(1, ["M01", "M01"]), (3, ["UA01"])],
            {},
            id="duplicate-core-id-in-one-week",
        ),
        pytest.param(
            SHORT_COURSE,
            ((("schedule",), [week_entry(4, ["M01"])]),),
            merge_error("schedule week 4.*week 3"),
            [],
            {},
            id="short-course-week-beyond",
        ),
        pytest.param(
            SHORT_COURSE,
            ((("schedule",), [week_entry(3, ["M01"])]),),
            ok,
            [(3, ["M01", "UA01"])],
            {},
            id="short-course-last-week",
        ),
        pytest.param(
            (),
            (
                (
                    ("custom_assessments",),
                    [custom_assessment("UA02", 3), custom_assessment("UA01", 3)],
                ),
            ),
            ok,
            [(1, ["M01", "U01"]), (2, ["A01"]), (3, ["UA02", "UA01"])],
            {},
            id="two-custom-assessments-in-one-week-keep-order",
        ),
        pytest.param(
            (),
            ((("schedule",), [week_entry(2, ["M01", "M99"])]),),
            merge_error("week 2 places 'M99'"),
            [],
            {},
            id="unknown-id-after-a-valid-one",
        ),
    ],
)
def test_merge(
    core_changes: tuple[tuple[tuple[Any, ...], Any], ...],
    overlay_changes: tuple[tuple[tuple[Any, ...], Any], ...],
    expectation: AbstractContextManager,
    expected_weeks: list[tuple[int, list[str]]],
    details: dict[str, dict[str, Any]],
) -> None:
    # given
    core = CorePackage.model_validate(with_changes(package_data(), core_changes))
    overlay = SectionOverlay.model_validate(with_changes(overlay_data(), overlay_changes))

    # when
    with expectation:
        plan = merge(core, overlay)

        # then
        items = {item.id: item for _, item in plan.all_items()}
        assert week_ids(plan) == expected_weeks
        assert plan.course_code == core.course.code
        assert plan.core_version == core.version
        assert plan.section == overlay.section
        assert plan.term == overlay.term
        assert plan.instructors == tuple(overlay.instructors)
        for item_id, expected_fields in details.items():
            actual = {name: getattr(items[item_id], name) for name in expected_fields}
            assert actual == expected_fields


@pytest.mark.parametrize(
    ("overlay_changes", "item_id", "expected"),
    [
        pytest.param((), "M01", 1, id="material"),
        pytest.param((), "A01", 2, id="assessment"),
        pytest.param((), "U01", 1, id="custom-item"),
        pytest.param((), "UA01", 3, id="custom-assessment"),
        pytest.param((), "M99", None, id="unknown-id"),
        pytest.param(
            ((("schedule",), [week_entry(2, ["M01"]), week_entry(1, ["M01"])]),),
            "M01",
            1,
            id="first-week-when-duplicated",
        ),
        pytest.param(((("schedule",), []),), "M01", None, id="not-placed"),
    ],
)
def test_week_of(
    overlay_changes: tuple[tuple[tuple[Any, ...], Any], ...], item_id: str, expected: int | None
) -> None:
    # given
    plan = build_plan((), overlay_changes)

    # when
    result = plan.week_of(item_id)

    # then
    assert result == expected


@pytest.mark.parametrize(
    ("overlay_changes", "item_id", "expected"),
    [
        pytest.param((), "M01", 1, id="once"),
        pytest.param((), "M99", 0, id="absent"),
        pytest.param(
            ((("schedule",), [week_entry(1, ["M01"]), week_entry(2, ["M01"])]),),
            "M01",
            2,
            id="twice-in-two-weeks",
        ),
        pytest.param(
            ((("schedule",), [week_entry(1, ["M01", "M01"])]),),
            "M01",
            2,
            id="twice-in-one-week",
        ),
    ],
)
def test_occurrences(
    overlay_changes: tuple[tuple[tuple[Any, ...], Any], ...], item_id: str, expected: int
) -> None:
    # given
    plan = build_plan((), overlay_changes)

    # when
    result = plan.occurrences(item_id)

    # then
    assert result == expected


@pytest.mark.parametrize(
    ("overlay_changes", "lo_id", "expected"),
    [
        pytest.param((), "LO01", 1, id="earliest-linked-item"),
        pytest.param((), "LO02", None, id="no-linked-item"),
        pytest.param(
            ((("schedule",), [week_entry(2, ["A01"])]),), "LO01", 2, id="only-later-item-placed"
        ),
        pytest.param(((("schedule",), []),), "LO01", None, id="linked-items-not-placed"),
        pytest.param(
            ((("schedule",), [week_entry(1, [], [custom_item()])]),),
            "LO01",
            None,
            id="only-custom-items-placed",
        ),
        pytest.param(
            ((("schedule",), [week_entry(2, ["M01"]), week_entry(1, ["A01"])]),),
            "LO01",
            1,
            id="earliest-regardless-of-order-given",
        ),
    ],
)
def test_lo_first_week(
    overlay_changes: tuple[tuple[tuple[Any, ...], Any], ...], lo_id: str, expected: int | None
) -> None:
    # given
    plan = build_plan((), overlay_changes)

    # when
    result = plan.lo_first_week(lo_id)

    # then
    assert result == expected


@pytest.mark.parametrize(
    ("overlay_changes", "expected"),
    [
        pytest.param(
            (),
            [(1, "M01"), (1, "U01"), (2, "A01"), (3, "UA01")],
            id="all-items-in-plan-order",
        ),
        pytest.param(((("schedule",), []), (("custom_assessments",), [])), [], id="empty-plan"),
    ],
)
def test_all_items(
    overlay_changes: tuple[tuple[tuple[Any, ...], Any], ...], expected: list[tuple[int, str]]
) -> None:
    # given
    plan = build_plan((), overlay_changes)

    # when
    result = plan.all_items()

    # then
    assert [(week, item.id) for week, item in result] == expected
