from cms_core.lint.findings import Finding, Severity
from cms_core.merge import SectionPlan
from cms_core.schema import CorePackage

RULE = "placement"


def _first_locations(plan: SectionPlan) -> dict[str, tuple[int, int]]:
    locations: dict[str, tuple[int, int]] = {}
    for week, item in plan.all_items():
        locations.setdefault(item.id, (week, item.position))
    return locations


def _error(item_id: str, message: str) -> Finding:
    return Finding(rule=RULE, severity=Severity.ERROR, item_id=item_id, message=message)


def _order_message(label: str, dep: str, week: int, dep_week: int) -> str:
    detail = (
        f"both are in week {week} and {dep} is listed later"
        if week == dep_week
        else f"{dep} is in week {dep_week}"
    )
    return f"{label} must come after {dep}, but {detail}"


def check_placement(plan: SectionPlan, core: CorePackage) -> list[Finding]:
    locations = _first_locations(plan)
    findings = []
    for item in [*core.materials, *core.assessments]:
        rule = item.placement
        if rule is None or item.id not in locations:
            continue
        label = f"{item.id} ({item.title})"
        week, position = locations[item.id]
        if not rule.earliest_week <= week <= rule.latest_week:
            findings.append(
                _error(
                    item.id,
                    f"{label} is in week {week} but must be in weeks "
                    f"{rule.earliest_week} to {rule.latest_week}",
                )
            )
        for dep in rule.after:
            if dep in locations and locations[dep] >= (week, position):
                findings.append(
                    _error(item.id, _order_message(label, dep, week, locations[dep][0]))
                )
    return findings
