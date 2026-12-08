import sys
from pathlib import Path
from typing import Annotated

import typer
import yaml

from cms_core.io import LoadError, export_json_schema, load_core, load_overlay
from cms_core.lint import Finding, Severity, has_errors, lint
from cms_core.merge import MergeError, merge

EXIT_FINDINGS = 1
EXIT_BAD_INPUT = 2

app = typer.Typer(no_args_is_help=True, help="Check and merge course packages.")
schema_app = typer.Typer(no_args_is_help=True, help="Work with the JSON Schema files.")
app.add_typer(schema_app, name="schema")


def _fail(error: Exception) -> typer.Exit:
    typer.echo(str(error), err=True)
    return typer.Exit(EXIT_BAD_INPUT)


def format_finding(finding: Finding) -> str:
    item_id = finding.item_id or ""
    return f"{finding.severity.value} {finding.rule} {item_id}: {finding.message}"


def summarize(findings: list[Finding]) -> str:
    counts = {severity: 0 for severity in Severity}
    for finding in findings:
        counts[finding.severity] += 1
    return (
        f"{counts[Severity.ERROR]} errors, "
        f"{counts[Severity.WARNING]} warnings, "
        f"{counts[Severity.INFO]} info"
    )


@schema_app.command("export")
def schema_export(out_dir: Path) -> None:
    for path in export_json_schema(out_dir):
        typer.echo(str(path))


@app.command("merge")
def merge_command(
    core: Path,
    overlay: Path,
    out: Annotated[Path | None, typer.Option("--out")] = None,
) -> None:
    try:
        plan = merge(load_core(core), load_overlay(overlay))
    except (LoadError, MergeError) as error:
        raise _fail(error) from error
    data = plan.model_dump(mode="json", exclude_defaults=True)
    text = yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
    if out is None:
        sys.stdout.write(text)
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")


@app.command("lint")
def lint_command(
    core: Path,
    overlay: Path,
    related: Annotated[list[Path] | None, typer.Option("--related")] = None,
) -> None:
    try:
        core_package = load_core(core)
        plan = merge(core_package, load_overlay(overlay))
        related_packages = [load_core(path) for path in related or []]
    except (LoadError, MergeError) as error:
        raise _fail(error) from error
    findings = lint(plan, core_package, related_packages)
    for finding in findings:
        typer.echo(format_finding(finding))
    typer.echo(summarize(findings))
    if has_errors(findings):
        raise typer.Exit(EXIT_FINDINGS)
