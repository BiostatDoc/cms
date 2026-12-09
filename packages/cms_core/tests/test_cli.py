from collections.abc import Callable
from pathlib import Path
from typing import NoReturn

import pytest
import yaml
from cms_core.cli import app, format_finding, summarize
from cms_core.lint import Finding, Severity
from failures import fail_replace_number, fail_writes_named
from typer.testing import CliRunner

EXAMPLES = Path(__file__).resolve().parents[3] / "examples" / "bios700"
CORE = str(EXAMPLES / "core.yaml")
GOOD = str(EXAMPLES / "overlay-001.yaml")
BAD = str(EXAMPLES / "overlay-bad.yaml")
RUNNER = CliRunner()


CORE_SCHEMA = "core-package.schema.json"
OVERLAY_SCHEMA = "section-overlay.schema.json"
BOTH_SCHEMAS = [CORE_SCHEMA, OVERLAY_SCHEMA]


def failing_write(target: Path, nameless: bool = False) -> Callable[..., NoReturn]:
    def fail(*_arguments: object, **_keywords: object) -> NoReturn:
        if nameless:
            raise OSError("disk full")
        raise PermissionError(13, "Permission denied", str(target))

    return fail


@pytest.mark.parametrize(
    ("layout", "existing", "force_flags", "expected_exit", "expected_in_stderr"),
    [
        pytest.param("missing", [], [], 0, [], id="missing-folder-is-created"),
        pytest.param("folder", [], [], 0, [], id="empty-folder"),
        pytest.param("folder", [], ["--force"], 0, [], id="force-without-existing-files"),
        pytest.param("folder", [CORE_SCHEMA], [], 2, ["--force"], id="existing-core-refused"),
        pytest.param(
            "folder", [OVERLAY_SCHEMA], [], 2, ["--force"], id="existing-overlay-refused"
        ),
        pytest.param("folder", BOTH_SCHEMAS, [], 2, ["--force"], id="both-existing-refused"),
        pytest.param("folder", BOTH_SCHEMAS, ["--force"], 0, [], id="force-overwrites"),
        pytest.param("file", [], [], 2, ["is not a directory"], id="out-dir-is-a-file"),
        pytest.param("file", [], ["--force"], 2, ["is not a directory"], id="out-dir-file-force"),
        pytest.param("parent-file", [], [], 2, ["is not a directory"], id="parent-is-a-file"),
        pytest.param(
            "parent-file", [], ["--force"], 2, ["is not a directory"], id="parent-is-a-file-force"
        ),
        pytest.param(
            "grandparent-file", [], [], 2, ["is not a directory"], id="grandparent-is-a-file"
        ),
        pytest.param(
            "write-fails",
            [],
            [],
            2,
            ["cannot write", "Permission denied"],
            id="write-is-refused-by-the-system",
        ),
        pytest.param(
            "disk-full", [], [], 2, ["cannot write", "disk full"], id="write-error-without-a-name"
        ),
        pytest.param(
            "second-file-fails",
            [],
            [],
            2,
            ["cannot write", "Permission denied"],
            id="second-file-fails-leaves-nothing",
        ),
        pytest.param("schema-dir", [], [], 2, ["is a directory"], id="schema-path-is-a-directory"),
        pytest.param(
            "schema-dir", [], ["--force"], 2, ["is a directory"], id="schema-path-directory-force"
        ),
        pytest.param(
            "overlay-dir", [], [], 2, ["is a directory"], id="overlay-path-is-a-directory"
        ),
    ],
)
def test_schema_export(
    layout: str,
    existing: list[str],
    force_flags: list[str],
    expected_exit: int,
    expected_in_stderr: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # given
    out_dir = tmp_path / "schemas"
    if layout == "second-file-fails":
        out_dir.mkdir()
        fail_writes_named(monkeypatch, "section-overlay")
    if layout in ("write-fails", "disk-full"):
        out_dir.mkdir()
        monkeypatch.setattr(
            "cms_core.cli.export_json_schema",
            failing_write(out_dir / CORE_SCHEMA, nameless=layout == "disk-full"),
        )
    if layout == "file":
        out_dir.write_text("keep", encoding="utf-8")
    if layout in ("parent-file", "grandparent-file"):
        out_dir.parent.joinpath("blocker").write_text("keep", encoding="utf-8")
        out_dir = out_dir.parent / "blocker" / "sub"
    if layout == "grandparent-file":
        out_dir = out_dir / "deeper"
    if layout in ("folder", "schema-dir", "overlay-dir"):
        out_dir.mkdir()
    if layout == "schema-dir":
        (out_dir / CORE_SCHEMA).mkdir()
    if layout == "overlay-dir":
        (out_dir / OVERLAY_SCHEMA).mkdir()
    for name in existing:
        (out_dir / name).write_text("keep", encoding="utf-8")

    # when
    result = RUNNER.invoke(app, ["schema", "export", str(out_dir), *force_flags])

    # then
    assert result.exit_code == expected_exit
    assert all(text in result.stderr for text in expected_in_stderr)
    if expected_exit == 0:
        kept = [
            path.name for path in out_dir.iterdir() if path.read_text(encoding="utf-8") == "keep"
        ]
        assert sorted(path.name for path in out_dir.iterdir()) == BOTH_SCHEMAS
        assert kept == []
        assert result.stdout.split() == [str(out_dir / name) for name in BOTH_SCHEMAS]
        assert result.stderr == ""
    else:
        assert result.stdout == ""
        assert result.stderr != ""
    if layout == "write-fails":
        assert result.stderr == f"cannot write {out_dir / CORE_SCHEMA}: Permission denied\n"
    if layout == "disk-full":
        assert result.stderr == f"cannot write {out_dir}: disk full\n"
    if layout == "second-file-fails":
        assert list(out_dir.iterdir()) == []
        assert (
            result.stderr == f"cannot write {out_dir / OVERLAY_SCHEMA}: Permission denied" + "\n"
        )
    if layout == "file":
        assert out_dir.read_text(encoding="utf-8") == "keep"
    if layout in ("parent-file", "grandparent-file"):
        blocker = tmp_path / "blocker"
        assert blocker.read_text(encoding="utf-8") == "keep"
        assert f"{blocker} is not a directory" in result.stderr
    if layout == "schema-dir":
        assert sorted(path.name for path in out_dir.iterdir()) == [CORE_SCHEMA]
    if layout == "overlay-dir":
        assert sorted(path.name for path in out_dir.iterdir()) == [OVERLAY_SCHEMA]
    if layout == "folder" and expected_exit == 2:
        assert sorted(path.name for path in out_dir.iterdir()) == sorted(existing)
        assert all(str(out_dir / name) in result.stderr for name in existing)
        assert all((out_dir / name).read_text(encoding="utf-8") == "keep" for name in existing)


def wrong_version_overlay(tmp_path: Path) -> str:
    text = Path(GOOD).read_text(encoding="utf-8").replace('"2027.1"', '"1999.1"')
    path = tmp_path / "wrong-version.yaml"
    path.write_text(text, encoding="utf-8")
    return str(path)


@pytest.mark.parametrize(
    ("overlay_kind", "out_kind", "force_flags", "expected_exit"),
    [
        pytest.param("valid", "new", [], 0, id="valid-section"),
        pytest.param("missing", "new", [], 2, id="missing-overlay"),
        pytest.param("wrong-version", "new", [], 2, id="merge-error"),
        pytest.param("valid", "file", [], 2, id="existing-out-file-refused"),
        pytest.param("valid", "file", ["--force"], 0, id="force-overwrites-existing-out-file"),
        pytest.param("valid", "new", ["--force"], 0, id="force-without-existing-out-file"),
        pytest.param("valid", "directory", [], 2, id="out-is-a-directory"),
        pytest.param("valid", "directory", ["--force"], 2, id="out-is-a-directory-with-force"),
        pytest.param("valid", "grandparent-file", [], 2, id="out-grandparent-is-a-file"),
        pytest.param("valid", "old-plan-kept", ["--force"], 2, id="failed-write-keeps-old-plan"),
        pytest.param("valid", "rename-fails", ["--force"], 2, id="failed-rename-keeps-old-plan"),
        pytest.param("valid", "disk-full", [], 2, id="write-error-without-a-name"),
        pytest.param("valid", "write-fails", [], 2, id="write-is-refused-by-the-system"),
        pytest.param("valid", "write-fails", ["--force"], 2, id="write-refused-with-force"),
        pytest.param("valid", "parent-file", [], 2, id="out-parent-is-a-file"),
        pytest.param("valid", "parent-file", ["--force"], 2, id="out-parent-is-a-file-with-force"),
    ],
)
def test_merge(
    overlay_kind: str,
    out_kind: str,
    force_flags: list[str],
    expected_exit: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # given
    overlays = {
        "valid": GOOD,
        "missing": str(EXAMPLES / "missing.yaml"),
        "wrong-version": wrong_version_overlay(tmp_path),
    }
    arguments = ["merge", CORE, overlays[overlay_kind]]
    out = tmp_path / "new" / "folder" / "plan.yaml"
    if out_kind == "file":
        out.parent.mkdir(parents=True)
        out.write_text("keep: me", encoding="utf-8")
    if out_kind == "directory":
        out.mkdir(parents=True)
    if out_kind in ("old-plan-kept", "rename-fails"):
        out.parent.mkdir(parents=True)
        out.write_text("keep: me", encoding="utf-8")
    if out_kind == "old-plan-kept":
        fail_writes_named(monkeypatch, "plan.yaml")
    if out_kind == "rename-fails":
        fail_replace_number(monkeypatch, 1)
    if out_kind in ("write-fails", "disk-full"):
        monkeypatch.setattr(
            "cms_core.cli.save_yaml", failing_write(out, nameless=out_kind == "disk-full")
        )
    blocker = tmp_path / "new" / "folder"
    if out_kind == "parent-file":
        blocker.parent.mkdir()
        blocker.write_text("keep", encoding="utf-8")
    if out_kind == "grandparent-file":
        blocker = tmp_path / "new"
        blocker.write_text("keep", encoding="utf-8")

    # when
    printed = RUNNER.invoke(app, arguments)
    written = RUNNER.invoke(app, [*arguments, "--out", str(out), *force_flags])

    # then
    succeeded = expected_exit == 0
    assert printed.exit_code == (0 if overlay_kind == "valid" else 2)
    assert written.exit_code == expected_exit
    kept_kinds = ("file", "directory", "old-plan-kept", "rename-fails")
    assert out.exists() is (succeeded or out_kind in kept_kinds)
    assert written.stdout == ""
    assert bool(written.stderr) is not succeeded
    if succeeded:
        assert "weeks" in yaml.safe_load(printed.stdout)
        assert yaml.safe_load(out.read_text(encoding="utf-8")) == yaml.safe_load(printed.stdout)
    if out_kind == "file" and not succeeded:
        assert out.read_text(encoding="utf-8") == "keep: me"
        assert str(out) in written.stderr
        assert "--force" in written.stderr
    if out_kind == "directory":
        assert "is a directory" in written.stderr
    if out_kind in ("old-plan-kept", "rename-fails"):
        assert out.read_text(encoding="utf-8") == "keep: me"
        assert [item.name for item in out.parent.iterdir()] == ["plan.yaml"]
        assert written.stderr == f"cannot write {out}: Permission denied" + "\n"
    if out_kind == "write-fails":
        assert written.stderr == f"cannot write {out}: Permission denied\n"
    if out_kind == "disk-full":
        assert written.stderr == f"cannot write {out}: disk full\n"
    if out_kind in ("parent-file", "grandparent-file"):
        assert blocker.read_text(encoding="utf-8") == "keep"
        assert f"{blocker} is not a directory" in written.stderr


@pytest.mark.parametrize(
    ("arguments", "expected_exit", "expected_in_output", "expected_in_error"),
    [
        pytest.param(
            [CORE, GOOD],
            0,
            ["0 errors, 0 warnings, 1 info", "info accreditation_artifacts A07:"],
            [],
            id="valid-section",
        ),
        pytest.param(
            [CORE, BAD],
            1,
            [
                "error completeness M11:",
                "error placement M03:",
                "error cross_course LO04:",
                "error weights : assessment weights add up to 1.200 but must total 1.000",
                "4 errors, 0 warnings, 1 info",
            ],
            [],
            id="broken-section",
        ),
        pytest.param(
            [CORE, str(EXAMPLES / "missing.yaml")], 2, [], ["missing.yaml"], id="missing"
        ),
        pytest.param(
            [CORE, GOOD, "--related", str(EXAMPLES / "missing.yaml")],
            2,
            [],
            ["missing.yaml"],
            id="missing-related",
        ),
        pytest.param(
            [CORE, "WRONG"],
            2,
            [],
            ["1999.1"],
            id="merge-error",
        ),
        pytest.param(
            [CORE, GOOD, "--related", CORE, "--related", CORE],
            0,
            ["0 errors"],
            [],
            id="related-twice",
        ),
        pytest.param(
            [str(EXAMPLES / "overlay-001.yaml"), GOOD],
            2,
            [],
            ["overlay-001.yaml"],
            id="overlay-given-as-core",
        ),
    ],
)
def test_lint(
    arguments: list[str],
    expected_exit: int,
    expected_in_output: list[str],
    expected_in_error: list[str],
    tmp_path: Path,
) -> None:
    # given
    command = ["lint", *arguments]
    if "WRONG" in command:
        command[command.index("WRONG")] = wrong_version_overlay(tmp_path)

    # when
    result = RUNNER.invoke(app, command)

    # then
    assert result.exit_code == expected_exit
    assert all(text in result.stdout for text in expected_in_output)
    assert all(text in result.stderr for text in expected_in_error)
    if expected_exit == 2:
        assert result.stdout == ""


def finding(severity: Severity, item_id: str | None) -> Finding:
    return Finding(rule="rule", severity=severity, item_id=item_id, message="text")


@pytest.mark.parametrize(
    ("found", "expected"),
    [
        pytest.param(finding(Severity.ERROR, "A01"), "error rule A01: text", id="with-id"),
        pytest.param(finding(Severity.WARNING, None), "warning rule : text", id="without-id"),
        pytest.param(finding(Severity.INFO, "M01"), "info rule M01: text", id="info"),
    ],
)
def test_format_finding(found: Finding, expected: str) -> None:
    # given
    # when
    line = format_finding(found)

    # then
    assert line == expected


@pytest.mark.parametrize(
    ("findings", "expected"),
    [
        pytest.param([], "0 errors, 0 warnings, 0 info", id="empty"),
        pytest.param(
            [finding(Severity.ERROR, "A")], "1 error, 0 warnings, 0 info", id="one-error"
        ),
        pytest.param(
            [finding(Severity.WARNING, "A")], "0 errors, 1 warning, 0 info", id="one-warning"
        ),
        pytest.param(
            [finding(Severity.WARNING, "A"), finding(Severity.WARNING, "B")],
            "0 errors, 2 warnings, 0 info",
            id="two-warnings",
        ),
        pytest.param([finding(Severity.INFO, "A")], "0 errors, 0 warnings, 1 info", id="one-info"),
        pytest.param(
            [
                finding(Severity.ERROR, "A"),
                finding(Severity.ERROR, None),
                finding(Severity.WARNING, "B"),
                finding(Severity.INFO, "C"),
                finding(Severity.INFO, "D"),
                finding(Severity.INFO, "E"),
            ],
            "2 errors, 1 warning, 3 info",
            id="mixed",
        ),
    ],
)
def test_summarize(findings: list[Finding], expected: str) -> None:
    # given
    # when
    line = summarize(findings)

    # then
    assert line == expected
