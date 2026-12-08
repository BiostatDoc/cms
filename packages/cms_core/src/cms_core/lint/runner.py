from collections.abc import Sequence

from cms_core.lint.completeness import check_completeness
from cms_core.lint.findings import SEVERITY_ORDER, Finding
from cms_core.merge import SectionPlan
from cms_core.schema import CorePackage


def lint(
    plan: SectionPlan,
    core: CorePackage,
    related: Sequence[CorePackage] = (),
) -> list[Finding]:
    findings = [*check_completeness(plan, core)]
    return sorted(
        findings,
        key=lambda found: (SEVERITY_ORDER[found.severity], found.item_id or "", found.message),
    )
