from cms_core.lint.findings import Finding, Severity
from cms_core.merge import SectionPlan

RULE = "weights"
TARGET_TOTAL = 1.0
TOLERANCE = 0.001


def _error(message: str) -> list[Finding]:
    return [Finding(rule=RULE, severity=Severity.ERROR, item_id=None, message=message)]


def check_weights(plan: SectionPlan) -> list[Finding]:
    weights = [item.weight for _, item in plan.all_items() if item.category == "assessment"]
    if not weights:
        return _error("the section plan has no assessments")
    total = sum(weights)
    if round(abs(total - TARGET_TOTAL), 9) <= TOLERANCE:
        return []
    return _error(f"assessment weights add up to {total:.3f} but must total {TARGET_TOTAL:.3f}")
