from contextlib import AbstractContextManager
from typing import Any

import pytest
from builders import MISSING, with_changes
from cms_core.overlay import CustomAssessment, SectionOverlay, WeekEntry
from cms_core.patterns import Season
from expectations import ok, raises
from overlay_builders import custom_assessment, custom_item, overlay_data, week_entry
from pydantic import ValidationError

NO_SCHEDULE = ((("schedule",), []), (("custom_assessments",), []))


@pytest.mark.parametrize(
    ("changes", "expectation"),
    [
        pytest.param((), ok, id="valid-overlay"),
        pytest.param(NO_SCHEDULE, ok, id="empty-schedule"),
        pytest.param(
            ((("schedule",), [week_entry(1, ["M01"]), week_entry(1, ["A01"])]),),
            raises("week 1"),
            id="duplicate-week",
        ),
        pytest.param(
            (
                (
                    ("schedule",),
                    [
                        week_entry(1, [], [custom_item("U01")]),
                        week_entry(2, [], [custom_item("U01")]),
                    ],
                ),
            ),
            raises("U01"),
            id="duplicate-custom-item-id",
        ),
        pytest.param(
            (
                (
                    ("custom_assessments",),
                    [custom_assessment("UA01"), custom_assessment("UA01", 4)],
                ),
            ),
            raises("UA01"),
            id="duplicate-custom-assessment-id",
        ),
        pytest.param(
            ((("schedule",), [week_entry(1, ["M01", "U01"])]),),
            raises("U01"),
            id="custom-id-in-items",
        ),
        pytest.param(
            ((("schedule",), [week_entry(1, ["UA01"])]),),
            raises("UA01"),
            id="custom-assessment-id-in-items",
        ),
        pytest.param(
            ((("schedule",), [week_entry(1, ["M01", "M01"]), week_entry(2, ["M01"])]),),
            ok,
            id="same-core-id-twice",
        ),
        pytest.param(
            ((("schedule",), [week_entry(1), week_entry(2), week_entry(1)]),),
            raises("week 1"),
            id="non-adjacent-duplicate-week",
        ),
        pytest.param(
            ((("schedule",), [week_entry(3, ["A01"]), week_entry(1, ["M01"])]),),
            ok,
            id="weeks-out-of-order",
        ),
        pytest.param(((("schedule", 0, "week"), -1),), raises("week"), id="week-negative"),
        pytest.param(
            ((("schedule",), [week_entry(1, [], [custom_item("U01"), custom_item("U01")])]),),
            raises("U01"),
            id="duplicate-custom-id-in-one-week",
        ),
        pytest.param(
            ((("schedule",), [week_entry(1, [], [custom_item("UA01")])]),),
            raises("UA01"),
            id="assessment-id-on-custom-item",
        ),
        pytest.param(
            ((("custom_assessments",), [custom_assessment("U01")]),),
            raises("U01"),
            id="item-id-on-custom-assessment",
        ),
        pytest.param(((("schedule",), [week_entry(1, ["u01"])]),), ok, id="lowercase-u-in-items"),
        pytest.param(((("schedule", 0, "custom", 0, "path"), MISSING),), ok, id="no-path"),
        pytest.param(
            ((("core_version",), 2027.1),), raises("core_version"), id="core-version-number"
        ),
        pytest.param(((("term",), "2027-winter"),), raises("2027-winter"), id="term-winter"),
        pytest.param(((("term",), "2027-Spring"),), raises("2027-Spring"), id="term-capitalised"),
        pytest.param(((("term",), "27-spring"),), raises("27-spring"), id="term-short-year"),
        pytest.param(((("term",), "2027-summer"),), ok, id="term-summer"),
        pytest.param(((("term",), "2027-fall"),), ok, id="term-fall"),
        pytest.param(((("extra",), 1),), raises("Extra inputs are not permitted"), id="extra-key"),
        pytest.param(
            ((("schedule", 0, "surprise"), 1),),
            raises("Extra inputs are not permitted"),
            id="extra-key-in-week",
        ),
        pytest.param(((("schema_version",), 2),), raises("schema_version"), id="bad-version"),
        pytest.param(((("core",), MISSING),), raises("core"), id="no-core"),
        pytest.param(
            ((("core_version",), MISSING),), raises("core_version"), id="no-core-version"
        ),
        pytest.param(((("section",), MISSING),), raises("section"), id="no-section"),
        pytest.param(((("term",), MISSING),), raises("term"), id="no-term"),
        pytest.param(((("instructors",), MISSING),), raises("instructors"), id="no-instructors"),
        pytest.param(((("instructors",), ["jdoe01", "asmith02"]),), ok, id="two-instructors"),
        pytest.param(((("instructors",), []),), raises("instructors"), id="no-instructor-listed"),
        pytest.param(
            ((("instructors",), ["jdoe01", "jdoe01"]),),
            raises("duplicate instructor: jdoe01"),
            id="duplicate-instructor",
        ),
        pytest.param(
            ((("instructors",), ["Jane Doe"]),),
            raises("'Jane Doe' is not a username"),
            id="instructor-not-a-username",
        ),
        pytest.param(((("instructors",), ["JDoe"]),), ok, id="instructor-capitals-accepted"),
        pytest.param(
            ((("instructors",), ["JDoe", "jdoe"]),),
            raises("duplicate instructor: jdoe"),
            id="duplicate-instructor-after-lowercasing",
        ),
        pytest.param(
            ((("instructors",), [7]),), raises("instructors"), id="instructor-not-a-string"
        ),
        pytest.param(
            ((("instructors",), "jdoe01"),), raises("instructors"), id="instructors-string"
        ),
        pytest.param(
            ((("instructor",), "jdoe01"),),
            raises("Extra inputs are not permitted"),
            id="old-instructor-key",
        ),
        pytest.param(((("core",), "BIOS 702L"),), ok, id="core-ok-bios-702l"),
        pytest.param(((("core",), "ATEP 700"),), ok, id="core-ok-atep-700"),
        pytest.param(((("core",), "PUB 101"),), ok, id="core-ok-pub-101"),
        pytest.param(
            ((("core",), "bios 700"),),
            raises("is not a course code"),
            id="core-lowercase",
        ),
        pytest.param(
            ((("core",), "BIOS700"),),
            raises("is not a course code"),
            id="core-no-space",
        ),
        pytest.param(
            ((("core",), "BIOS  700"),),
            raises("is not a course code"),
            id="core-two-spaces",
        ),
        pytest.param(
            ((("core",), "BIOS 70"),),
            raises("is not a course code"),
            id="core-two-digits",
        ),
        pytest.param(
            ((("core",), "BIOS 7000"),),
            raises("is not a course code"),
            id="core-four-digits",
        ),
        pytest.param(
            ((("core",), "BIOS 700LL"),),
            raises("is not a course code"),
            id="core-two-suffix",
        ),
        pytest.param(
            ((("core",), "BIOS 700l"),),
            raises("is not a course code"),
            id="core-lowercase-suffix",
        ),
        pytest.param(
            ((("core",), "BIO 700L1"),),
            raises("is not a course code"),
            id="core-digit-after-suffix",
        ),
        pytest.param(
            ((("core",), "BIOS\u00a0700"),),
            raises("is not a course code"),
            id="core-non-breaking-space",
        ),
        pytest.param(((("term",), f"2027-{Season.FALL}"),), ok, id="term-from-season"),
        pytest.param(
            ((("term",), f"2027-{Season.MAYMESTER.value.upper()}"),),
            raises("is not a term"),
            id="term-season-upper",
        ),
        pytest.param(((("core",), "BIOS 700"),), ok, id="core-ok-four-letter"),
        pytest.param(((("core",), "BIO 700"),), ok, id="core-ok-three-letter"),
        pytest.param(((("core",), "BIOS 701"),), ok, id="core-ok-bios-701"),
        pytest.param(
            ((("core",), "BIOS 700\n"),),
            raises("is not a course code"),
            id="core-trailing-newline",
        ),
        pytest.param(
            ((("core",), "BI 700"),),
            raises("is not a course code"),
            id="core-two-letter-prefix",
        ),
        pytest.param(
            ((("core",), "BIOSS 700"),),
            raises("is not a course code"),
            id="core-five-letter-prefix",
        ),
        pytest.param(
            ((("core",), "BI0S 700"),),
            raises("is not a course code"),
            id="core-digit-in-prefix",
        ),
        pytest.param(
            ((("core",), " BIOS 700"),),
            raises("is not a course code"),
            id="core-leading-space",
        ),
        pytest.param(
            ((("core",), "BIOS 700 "),),
            raises("is not a course code"),
            id="core-trailing-space",
        ),
        pytest.param(
            ((("core",), "BIOS ٧٠٠"),),
            raises("is not a course code"),
            id="core-arabic-digits",
        ),
        pytest.param(
            ((("core",), "BIOŠ 700"),),
            raises("is not a course code"),
            id="core-accented-letter",
        ),
        pytest.param(
            ((("term",), "2027fall"),),
            raises("is not a term"),
            id="term-no-hyphen",
        ),
        pytest.param(
            ((("term",), "20277-fall"),),
            raises("is not a term"),
            id="term-five-digit-year",
        ),
        pytest.param(
            ((("term",), "2027-fall\n"),),
            raises("is not a term"),
            id="term-trailing-newline",
        ),
        pytest.param(
            ((("core",), 700),),
            raises("valid string"),
            id="core-integer",
        ),
        pytest.param(
            ((("term",), 2027),),
            raises("valid string"),
            id="term-integer",
        ),
        pytest.param(((("term",), "2027-maymester"),), ok, id="term-maymester"),
        pytest.param(((("term",), "2027-may"),), raises("2027-may"), id="term-may"),
        pytest.param(
            ((("term",), "2027-Maymester"),), raises("2027-Maymester"), id="term-maymester-caps"
        ),
        pytest.param(
            ((("term",), "٢٠٢٧-spring"),),
            raises("is not a term"),
            id="term-unicode-digits",
        ),
        pytest.param(
            ((("schedule",), [week_entry(1, [], [custom_item("U١٢")])]),),
            raises("is not a custom item id"),
            id="custom-id-unicode-digits",
        ),
        pytest.param(
            ((("custom_assessments",), [custom_assessment("UA١٢")]),),
            raises("is not a custom assessment id"),
            id="assessment-id-unicode-digits",
        ),
        pytest.param(
            ((("schedule", 0, "custom", 0, "path"), "/abs/x.mp4"),),
            raises("relative path"),
            id="custom-path-absolute",
        ),
        pytest.param(
            ((("schedule", 0, "custom", 0, "path"), "../x.mp4"),),
            raises("relative path"),
            id="custom-path-parent",
        ),
        pytest.param(((("schedule", 0, "week"), 0),), raises("week"), id="week-zero"),
        pytest.param(
            ((("custom_assessments", 0, "week"), 0),), raises("week"), id="assessment-week-zero"
        ),
        pytest.param(
            ((("custom_assessments", 0, "weight"), 1.1),), raises("weight"), id="weight-above-1"
        ),
        pytest.param(
            ((("custom_assessments", 0, "weight"), -0.1),), raises("weight"), id="weight-below-0"
        ),
        pytest.param(((("custom_assessments", 0, "weight"), 1),), ok, id="weight-1"),
        pytest.param(
            ((("custom_assessments", 0, "weight"), float("nan")),),
            raises("weight"),
            id="weight-nan",
        ),
        pytest.param(
            ((("custom_assessments", 0, "week"), 20),), ok, id="assessment-week-without-entry"
        ),
        pytest.param(
            ((("schedule",), [week_entry(1, [], [custom_item("U1")])]),),
            raises("U1"),
            id="custom-id-one-digit",
        ),
        pytest.param(
            ((("schedule",), [week_entry(1, [], [custom_item("U999")])]),), ok, id="custom-id-999"
        ),
        pytest.param(
            ((("schedule",), [week_entry(1, [], [custom_item("U9999")])]),),
            raises("U9999"),
            id="custom-id-four-digits",
        ),
        pytest.param(
            ((("custom_assessments",), [custom_assessment("UA1")]),),
            raises("UA1"),
            id="assessment-id-one-digit",
        ),
        pytest.param(
            ((("schedule", 0, "custom", 0, "kind"), "podcast"),),
            raises("podcast"),
            id="bad-material-kind",
        ),
        pytest.param(
            ((("custom_assessments", 0, "kind"), "lecture"),),
            raises("lecture"),
            id="material-kind-on-assessment",
        ),
    ],
)
def test_section_overlay(
    changes: tuple[tuple[tuple[Any, ...], Any], ...], expectation: AbstractContextManager
) -> None:
    # given
    data = with_changes(overlay_data(), changes)

    # when
    with expectation:
        overlay = SectionOverlay.model_validate(data)

        # then
        assert overlay.section == "BIOS700-001"
        assert overlay.instructors == [name.lower() for name in data["instructors"]]


@pytest.mark.parametrize(
    ("schedule", "expected"),
    [
        pytest.param(
            [week_entry(1, ["M01", "M02"]), week_entry(2, ["A01"])],
            ["M01", "M02", "A01"],
            id="schedule-order",
        ),
        pytest.param(
            [week_entry(3, ["A02"]), week_entry(1, ["M01"])],
            ["A02", "M01"],
            id="list-order-not-week-order",
        ),
        pytest.param(
            [week_entry(1, ["M01"]), week_entry(2, ["M01"])],
            ["M01", "M01"],
            id="duplicates-kept",
        ),
        pytest.param(
            [week_entry(1, ["M01"], [custom_item("U01")])], ["M01"], id="custom-items-excluded"
        ),
        pytest.param([week_entry(1)], [], id="week-without-items"),
        pytest.param([], [], id="empty-schedule"),
    ],
)
def test_placed_core_ids(schedule: list[dict[str, Any]], expected: list[str]) -> None:
    # given
    overlay = SectionOverlay.model_validate(
        with_changes(overlay_data(), ((("schedule",), schedule),))
    )

    # when
    ids = overlay.placed_core_ids()

    # then
    assert ids == expected


@pytest.mark.parametrize(
    ("model", "data", "field", "default"),
    [
        pytest.param(
            CustomAssessment,
            {k: v for k, v in custom_assessment().items() if k != "weight"},
            "weight",
            0.0,
            id="custom-assessment-weight",
        ),
        pytest.param(WeekEntry, {"week": 1}, "items", [], id="week-items"),
        pytest.param(WeekEntry, {"week": 1}, "custom", [], id="week-custom"),
    ],
)
def test_overlay_model(
    model: type[CustomAssessment | WeekEntry],
    data: dict[str, Any],
    field: str,
    default: float | list[str],
) -> None:
    # given
    instance = model.model_validate(data)

    # when
    value = getattr(instance, field)

    # then
    assert value == default
    with pytest.raises(ValidationError, match="frozen"):
        setattr(instance, field, 1)
