from collections.abc import Callable
from pathlib import Path

import pytest
from cms_core.io import load_core, load_overlay
from cms_core.lint import has_errors, lint
from cms_core.merge import merge
from cms_core.schema import CorePackage

EXAMPLES = Path(__file__).resolve().parents[3] / "examples" / "bios700"
OUTCOME_IDS = [f"LO{number:02d}" for number in range(1, 8)]
OUTCOME_NAMES = [
    "Data classification",
    "Data summarization",
    "Probability and distributions",
    "Statistical inference",
    "Test selection",
    "Software and reproducible analysis",
    "Scientific communication",
]
OUTCOME_TEXTS = [
    "Identify variable types and measurement scales (nominal, ordinal, discrete, continuous).",
    "Calculate appropriate summary statistics and build appropriate tables and visualizations.",
    "Explain random variables, probability models, and common discrete/continuous "
    "distributions used in health sciences.",
    "Construct and interpret confidence intervals and perform hypothesis tests to generalize "
    "from samples to populations.",
    "Select and run appropriate methods (such as t-tests, chi-square tests, linear regression, "
    "logistic regression) based on the research question and data structure.",
    "Write statistical software code to manage data, execute analyses, and verify model "
    "assumptions using methods to ensure reproducibility.",
    "Interpret statistical output accurately, evaluate biostatistical claims, and write "
    "technically sound scientific reports.",
]


@pytest.mark.parametrize(
    ("measure", "expected"),
    [
        pytest.param(lambda core: core.course.code, "BIOS 700", id="course-code"),
        pytest.param(lambda core: core.course.weeks, 15, id="weeks"),
        pytest.param(lambda core: core.version, "2027.1", id="version"),
        pytest.param(lambda core: len(core.learning_outcomes), 7, id="seven-outcomes"),
        pytest.param(
            lambda core: [outcome.id for outcome in core.learning_outcomes],
            OUTCOME_IDS,
            id="outcome-ids",
        ),
        pytest.param(lambda core: len(core.materials) >= 10, True, id="ten-or-more-materials"),
        pytest.param(lambda core: len(core.assessments), 7, id="seven-assessments"),
        pytest.param(
            lambda core: round(sum(item.weight for item in core.assessments), 6),
            1.0,
            id="weights-sum-to-one",
        ),
        pytest.param(
            lambda core: sorted(rubric.type.value for rubric in core.rubrics),
            ["no_points", "percentage_range", "points_range"],
            id="rubric-types",
        ),
        pytest.param(lambda core: core.course.credit_hours, 3, id="credit-hours"),
        pytest.param(lambda core: core.course.programs, ["MPH-BIOS"], id="programs"),
        pytest.param(
            lambda core: [outcome.name for outcome in core.learning_outcomes],
            OUTCOME_NAMES,
            id="outcome-names",
        ),
        pytest.param(
            lambda core: [outcome.text for outcome in core.learning_outcomes],
            OUTCOME_TEXTS,
            id="outcome-texts",
        ),
        pytest.param(
            lambda core: {
                outcome.id: [(ref.accreditor, ref.ref) for ref in outcome.accreditor_refs]
                for outcome in core.learning_outcomes
                if outcome.accreditor_refs
            },
            {"LO04": [("CEPH", "D2.x")], "LO07": [("CEPH", "D2.x")]},
            id="accreditor-refs",
        ),
        pytest.param(
            lambda core: all(
                item.placement is not None and item.learning_outcomes for item in core.materials
            ),
            True,
            id="every-material-has-a-window-and-outcomes",
        ),
        pytest.param(
            lambda core: (
                {lo for item in core.materials for lo in item.learning_outcomes}
                == set(OUTCOME_IDS)
            ),
            True,
            id="every-outcome-has-a-material",
        ),
        pytest.param(
            lambda core: (
                {lo for item in core.assessments for lo in item.learning_outcomes}
                == set(OUTCOME_IDS)
            ),
            True,
            id="every-outcome-is-assessed",
        ),
        pytest.param(
            lambda core: [item.kind.value for item in core.assessments],
            ["assignment"] * 5 + ["exam", "project"],
            id="five-homeworks-a-midterm-and-a-project",
        ),
        pytest.param(
            lambda core: [item.id for item in core.assessments if item.accreditation_artifact],
            ["A07"],
            id="final-project-is-the-artifact",
        ),
        pytest.param(
            lambda core: any(
                item.placement and item.placement.after
                for item in (*core.materials, *core.assessments)
            ),
            True,
            id="has-an-after-rule",
        ),
        pytest.param(
            lambda core: all(item.rubric is not None for item in core.assessments),
            True,
            id="every-assessment-has-a-rubric",
        ),
        pytest.param(
            lambda core: [(rule.id, rule.item, rule.by_week) for rule in core.cross_course_rules],
            [("X01", "LO04", 5)],
            id="rule",
        ),
    ],
)
def test_load_core(measure: Callable[[CorePackage], object], expected: object) -> None:
    # given
    path = EXAMPLES / "core.yaml"

    # when
    core = load_core(path)

    # then
    assert measure(core) == expected


@pytest.mark.parametrize(
    ("file_name", "section"),
    [
        pytest.param("overlay-001.yaml", "BIOS700-001", id="valid-section"),
        pytest.param("overlay-bad.yaml", "BIOS700-002", id="deliberately-broken-section"),
    ],
)
def test_load_overlay(file_name: str, section: str) -> None:
    # given
    path = EXAMPLES / file_name

    # when
    overlay = load_overlay(path)

    # then
    assert overlay.section == section
    assert overlay.core == "BIOS 700"
    assert overlay.core_version == "2027.1"
    assert overlay.instructors == ["jdoe01"]


@pytest.mark.parametrize(
    ("file_name", "expected_findings", "expected_weights"),
    [
        pytest.param(
            "overlay-001.yaml",
            [("info", "accreditation_artifacts", "A07")],
            1.0,
            id="valid-section",
        ),
        pytest.param(
            "overlay-bad.yaml",
            [
                ("error", "completeness", "M11"),
                ("error", "cross_course", "LO04"),
                ("error", "placement", "M03"),
                ("error", "weights", ""),
                ("info", "accreditation_artifacts", "A07"),
            ],
            1.2,
            id="deliberately-broken-section",
        ),
    ],
)
def test_example_overlays_follow_the_rules(
    file_name: str, expected_findings: list[tuple[str, str, str]], expected_weights: float
) -> None:
    # given
    core = load_core(EXAMPLES / "core.yaml")
    overlay = load_overlay(EXAMPLES / file_name)

    # when
    plan = merge(core, overlay)
    findings = lint(plan, core)

    # then
    total = sum(item.weight for _, item in plan.all_items() if item.category == "assessment")
    summary = [(found.severity.value, found.rule, found.item_id or "") for found in findings]
    assert sorted(summary) == expected_findings
    assert has_errors(findings) is any(kind == "error" for kind, _, _ in expected_findings)
    assert round(total, 6) == expected_weights
