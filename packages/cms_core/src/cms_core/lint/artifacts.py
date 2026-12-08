from cms_core.lint.findings import Finding, Severity
from cms_core.merge import SectionPlan

RULE = "accreditation_artifacts"


def report_accreditation_artifacts(plan: SectionPlan) -> list[Finding]:
    return [
        Finding(
            rule=RULE,
            severity=Severity.INFO,
            item_id=item.id,
            message=f"{item.id} {item.title}: week {week}, "
            f"LOs {', '.join(item.learning_outcomes) or 'none'}",
        )
        for week, item in plan.all_items()
        if item.accreditation_artifact
    ]
