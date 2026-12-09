from cms_core.lint.findings import Finding, Severity
from cms_core.merge import SectionPlan
from cms_core.schema import CorePackage

RULE = "completeness"


def _missing(plan: SectionPlan, core: CorePackage) -> list[Finding]:
    items = [("material", item) for item in core.materials]
    items += [("assessment", item) for item in core.assessments]
    findings = []
    for category, item in items:
        if plan.occurrences(item.id) == 0:
            severity = Severity.ERROR if item.locked else Severity.WARNING
            state = "locked" if item.locked else "unlocked"
            findings.append(
                Finding(
                    rule=RULE,
                    severity=severity,
                    item_id=item.id,
                    message=f"{state} {category} {item.id} ({item.title}) "
                    "is not in the section plan",
                )
            )
    return findings


def _duplicated(plan: SectionPlan, core: CorePackage) -> list[Finding]:
    findings = []
    for item in [*core.materials, *core.assessments]:
        weeks = sorted(week for week, planned in plan.all_items() if planned.id == item.id)
        count = len(weeks)
        if count > 1:
            findings.append(
                Finding(
                    rule=RULE,
                    severity=Severity.ERROR,
                    item_id=item.id,
                    message=f"{item.id} ({item.title}) appears {count} times "
                    f"(weeks {', '.join(map(str, weeks))}); it should appear once",
                )
            )
    return findings


def _uncovered(plan: SectionPlan, core: CorePackage) -> list[Finding]:
    return [
        Finding(
            rule=RULE,
            severity=Severity.ERROR,
            item_id=outcome.id,
            message=f"learning outcome {outcome.id} ({outcome.name}) "
            "has no linked item in the section plan",
        )
        for outcome in core.learning_outcomes
        if plan.lo_first_week(outcome.id) is None
    ]


def _unused_rubrics(plan: SectionPlan, core: CorePackage) -> list[Finding]:
    used = {item.rubric for _, item in plan.all_items()}
    return [
        Finding(
            rule=RULE,
            severity=Severity.WARNING,
            item_id=rubric.id,
            message=f"rubric {rubric.id} ({rubric.title}) "
            "is not used by any assessment in the section plan",
        )
        for rubric in core.rubrics
        if rubric.id not in used
    ]


def check_completeness(plan: SectionPlan, core: CorePackage) -> list[Finding]:
    return [
        *_missing(plan, core),
        *_duplicated(plan, core),
        *_uncovered(plan, core),
        *_unused_rubrics(plan, core),
    ]
