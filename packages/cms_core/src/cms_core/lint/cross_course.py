from collections.abc import Sequence

from cms_core.lint.findings import Finding, Severity
from cms_core.merge import SectionPlan
from cms_core.schema import CorePackage, CrossCourseRule

RULE = "cross_course"


def _applicable(
    core: CorePackage, related: Sequence[CorePackage]
) -> list[tuple[str, CrossCourseRule]]:
    code = core.course.code
    own = [(code, rule) for rule in core.cross_course_rules if rule.course in (None, code)]
    others = [
        (package.course.code, rule)
        for package in related
        if package.course.code != code
        for rule in package.cross_course_rules
        if rule.course == code
    ]
    return [*own, *others]


def _week_of(plan: SectionPlan, core: CorePackage, item: str) -> int | None:
    if item in {outcome.id for outcome in core.learning_outcomes}:
        return plan.lo_first_week(item)
    return plan.week_of(item)


def _label(core: CorePackage, item: str) -> str:
    for outcome in core.learning_outcomes:
        if outcome.id == item:
            return f"{item} ({outcome.name}): first linked item"
    return item


def _problem(core: CorePackage, rule: CrossCourseRule, week: int | None) -> str | None:
    if week is None:
        return f"{rule.item} is not in the section plan"
    if week > rule.by_week:
        return f"{_label(core, rule.item)} is in week {week}, after week {rule.by_week}"
    return None


def check_cross_course(
    plan: SectionPlan,
    core: CorePackage,
    related: Sequence[CorePackage],
) -> list[Finding]:
    findings = []
    for source, rule in _applicable(core, related):
        problem = _problem(core, rule, _week_of(plan, core, rule.item))
        if problem is not None:
            findings.append(
                Finding(
                    rule=RULE,
                    severity=Severity.ERROR,
                    item_id=rule.item,
                    message=f"{source} rule {rule.id} ({rule.description}): {problem}",
                )
            )
    return findings
