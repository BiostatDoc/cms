from cms_core.lint.findings import Finding, Severity
from cms_core.merge import SectionPlan
from cms_core.schema import CorePackage

RULE = "lo_coverage"


def check_lo_coverage(plan: SectionPlan, core: CorePackage) -> list[Finding]:
    assessed = {
        outcome_id
        for _, item in plan.all_items()
        if item.category == "assessment" and item.rubric is not None
        for outcome_id in item.learning_outcomes
    }
    return [
        Finding(
            rule=RULE,
            severity=Severity.WARNING,
            item_id=outcome.id,
            message=f"learning outcome {outcome.id} ({outcome.name}) is not assessed by any "
            "assessment with a rubric in the section plan",
        )
        for outcome in core.learning_outcomes
        if outcome.id not in assessed
    ]
