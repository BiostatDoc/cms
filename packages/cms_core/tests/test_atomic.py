from contextlib import AbstractContextManager, nullcontext
from pathlib import Path
from typing import Any

import pytest
from cms_core.atomic import STAGING_SUFFIX, UNRESTORED_NOTE_PREFIX, write_files_atomically
from failures import (
    fail_replace_number,
    fail_restores_named,
    fail_staging_unlinks,
    fail_unlinks_named,
    fail_writes_named,
)

NAMES = ["a.txt", "b.txt"]
THREE_NAMES = ["a.txt", "b.txt", "c.txt"]


@pytest.mark.parametrize(
    ("failure", "old_files", "extra"),
    [
        pytest.param(None, False, None, id="writes-new-files"),
        pytest.param(None, True, None, id="replaces-old-files"),
        pytest.param(None, False, "stale-staging", id="overwrites-stale-staging-file"),
        pytest.param(None, False, "empty", id="nothing-to-write"),
        pytest.param("first-write", False, None, id="first-write-fails"),
        pytest.param("first-write", True, None, id="first-write-fails-old-files-kept"),
        pytest.param("second-write", False, None, id="second-write-fails"),
        pytest.param("second-write", True, None, id="second-write-fails-old-files-kept"),
        pytest.param("second-rename", False, None, id="second-rename-fails"),
        pytest.param("second-rename", True, None, id="second-rename-fails-old-files-restored"),
        pytest.param("interrupted-rename", False, None, id="interrupted-rename"),
        pytest.param("interrupted-rename", True, None, id="interrupted-rename-old-files-restored"),
        pytest.param(
            "third-rename", True, "restore-fails", id="restore-fails-original-error-kept"
        ),
        pytest.param(
            "third-rename", False, "unlink-fails", id="cleanup-fails-original-error-kept"
        ),
        pytest.param("third-rename", True, "two-stuck", id="two-restores-fail-both-noted"),
        pytest.param(
            "interrupted-rename", True, "interrupt-stuck", id="interrupt-restore-fails-noted"
        ),
        pytest.param(
            "second-write", False, "staging-cleanup-fails", id="staging-cleanup-fails-error-kept"
        ),
    ],
)
def test_write_files_atomically(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure: str | None,
    old_files: bool,
    extra: str | None,
) -> None:
    # given
    stuck_names = {
        "restore-fails": ["a.txt"],
        "unlink-fails": ["a.txt"],
        "two-stuck": ["a.txt", "b.txt"],
        "interrupt-stuck": ["a.txt"],
    }.get(extra, [])
    names = THREE_NAMES if extra in ("restore-fails", "unlink-fails", "two-stuck") else NAMES
    contents = {} if extra == "empty" else {tmp_path / name: f"new {name}" for name in names}
    if old_files:
        for path in contents:
            path.write_text("old", encoding="utf-8")
    if extra == "stale-staging":
        (tmp_path / f"a.txt{STAGING_SUFFIX}").write_text("stale", encoding="utf-8")
    if failure == "first-write":
        fail_writes_named(monkeypatch, "a.txt")
    if failure == "second-write":
        fail_writes_named(monkeypatch, "b.txt")
    if failure == "second-rename":
        fail_replace_number(monkeypatch, 2)
    if failure == "third-rename":
        fail_replace_number(monkeypatch, 3)
    if extra in ("restore-fails", "two-stuck", "interrupt-stuck"):
        fail_restores_named(monkeypatch, "a.txt")
    if extra == "two-stuck":
        fail_restores_named(monkeypatch, "b.txt")
    if extra == "unlink-fails":
        fail_unlinks_named(monkeypatch, "a.txt")
    if extra == "staging-cleanup-fails":
        fail_staging_unlinks(monkeypatch)
    if failure == "interrupted-rename":
        fail_replace_number(monkeypatch, 2, interrupt=True)
    errors = {"interrupted-rename": KeyboardInterrupt}
    expectation: AbstractContextManager[Any] = (
        nullcontext() if failure is None else pytest.raises(errors.get(failure, PermissionError))
    )
    expected = contents if failure is None else {path: "old" for path in contents if old_files}
    for name in stuck_names:
        expected[tmp_path / name] = f"new {name}"
    if extra == "staging-cleanup-fails":
        expected = {
            tmp_path / f"a.txt{STAGING_SUFFIX}": "new a.txt",
            tmp_path / f"b.txt{STAGING_SUFFIX}": "partial",
        }

    # when
    with expectation as raised:
        write_files_atomically(contents)

    # then
    assert {path: path.read_text(encoding="utf-8") for path in tmp_path.iterdir()} == expected
    if failure in ("first-write", "second-write", "second-rename", "third-rename"):
        assert Path(raised.value.filename).suffix == ".txt"
    if failure in ("second-rename", "third-rename"):
        assert raised.value.filename2 is None
    if extra in ("restore-fails", "unlink-fails", "two-stuck"):
        assert Path(raised.value.filename).name == "c.txt"
    if extra == "staging-cleanup-fails":
        assert Path(raised.value.filename).name == "b.txt"
    if failure is not None:
        stuck = ", ".join(str(tmp_path / name) for name in stuck_names)
        expected_notes = [f"{UNRESTORED_NOTE_PREFIX}{stuck}"] if stuck_names else []
        assert getattr(raised.value, "__notes__", []) == expected_notes
