import sys
from pathlib import Path
from typing import Annotated

import typer

from cms_core.io import (
    LoadError,
    dump_yaml,
    export_json_schema,
    load_core,
    load_overlay,
    save_yaml,
    schema_paths,
)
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


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def summarize(findings: list[Finding]) -> str:
    counts = {severity: 0 for severity in Severity}
    for finding in findings:
        counts[finding.severity] += 1
    return (
        f"{_count(counts[Severity.ERROR], 'error')}, "
        f"{_count(counts[Severity.WARNING], 'warning')}, "
        f"{counts[Severity.INFO]} info"
    )


def _write_failure(error: OSError, target: Path) -> typer.Exit:
    path = error.filename or target
    typer.echo(f"cannot write {path}: {error.strerror or error}", err=True)
    return typer.Exit(EXIT_BAD_INPUT)


def _require_directory_ancestors(folder: Path) -> None:
    for candidate in [folder, *folder.parents]:
        if candidate.exists():
            if not candidate.is_dir():
                typer.echo(f"{candidate} is not a directory", err=True)
                raise typer.Exit(EXIT_BAD_INPUT)
            return


@schema_app.command("export")
def schema_export(
    out_dir: Path,
    force: Annotated[bool, typer.Option("--force")] = False,
) -> None:
    _require_directory_ancestors(out_dir)
    targets = schema_paths(out_dir)
    for path in targets:
        if path.is_dir():
            typer.echo(f"{path} is a directory", err=True)
            raise typer.Exit(EXIT_BAD_INPUT)
    existing = [path for path in targets if path.exists()]
    if existing and not force:
        names = ", ".join(str(path) for path in existing)
        typer.echo(f"{names} already present; use --force to overwrite", err=True)
        raise typer.Exit(EXIT_BAD_INPUT)
    try:
        written = export_json_schema(out_dir)
    except OSError as error:
        raise _write_failure(error, out_dir) from error
    for path in written:
        typer.echo(str(path))


@app.command("merge")
def merge_command(
    core: Path,
    overlay: Path,
    out: Annotated[Path | None, typer.Option("--out")] = None,
    force: Annotated[bool, typer.Option("--force")] = False,
) -> None:
    if out is not None and out.is_dir():
        typer.echo(f"{out} is a directory; give --out a file path", err=True)
        raise typer.Exit(EXIT_BAD_INPUT)
    if out is not None:
        _require_directory_ancestors(out.parent)
    if out is not None and out.exists() and not force:
        typer.echo(f"{out} already exists; use --force to overwrite it", err=True)
        raise typer.Exit(EXIT_BAD_INPUT)
    try:
        plan = merge(load_core(core), load_overlay(overlay))
    except (LoadError, MergeError) as error:
        raise _fail(error) from error
    if out is None:
        sys.stdout.write(dump_yaml(plan))
        return
    try:
        save_yaml(plan, out)
    except OSError as error:
        raise _write_failure(error, out) from error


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
