from collections.abc import Sequence
from enum import StrEnum

from pydantic import BaseModel


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


SEVERITY_ORDER = {Severity.ERROR: 0, Severity.WARNING: 1, Severity.INFO: 2}


class Finding(BaseModel, frozen=True):
    rule: str
    severity: Severity
    item_id: str | None
    message: str


def has_errors(findings: Sequence[Finding]) -> bool:
    return any(found.severity is Severity.ERROR for found in findings)
