import json
from contextlib import AbstractContextManager, nullcontext
from pathlib import Path
from typing import Any

import pytest
import yaml
from builders import package_data, with_changes
from cms_core.io import (
    LoadError,
    dump_yaml,
    export_json_schema,
    load_core,
    load_overlay,
    save_yaml,
    schema_paths,
)
from cms_core.overlay import SectionOverlay
from cms_core.schema import CorePackage
from cms_core.usernames import USERNAME_PATTERN
from failures import fail_second_replace, fail_writes_named
from overlay_builders import custom_item, overlay_data, week_entry
from pydantic import BaseModel

ok = nullcontext()


class Directory:
    pass


DIRECTORY = Directory()
INVALID_UTF8 = bytes([0xFF, 0xFE, 0x41])


def prepare(path: Path, content: str | bytes | Directory | None) -> None:
    if isinstance(content, Directory):
        path.mkdir()
    elif isinstance(content, str):
        path.write_text(content, encoding="utf-8")
    elif isinstance(content, bytes):
        path.write_bytes(content)


def load_error(match: str) -> AbstractContextManager:
    return pytest.raises(LoadError, match="(?s)" + match)


def dump(data: dict[str, Any] | list[str]) -> str:
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)


CORE_TEXT = dump(package_data())
OVERLAY_TEXT = dump(overlay_data())
EXPECTED_CORE = CorePackage.model_validate(package_data())
EXPECTED_OVERLAY = SectionOverlay.model_validate(overlay_data())


@pytest.mark.parametrize(
    ("content", "expectation"),
    [
        pytest.param(CORE_TEXT, ok, id="valid"),
        pytest.param(None, load_error("core.yaml.*not found"), id="missing-file"),
        pytest.param("a: [1, 2", load_error("core.yaml.*invalid YAML"), id="bad-yaml"),
        pytest.param(dump(["a", "b"]), load_error("core.yaml.*mapping"), id="list-at-top-level"),
        pytest.param("", load_error("core.yaml.*mapping"), id="empty-file"),
        pytest.param(
            dump(with_changes(package_data(), ((("course", "code"), "bios 700"),))),
            load_error("core.yaml.*is not a course code"),
            id="invalid-package",
        ),
        pytest.param(
            dump(with_changes(package_data(), ((("learning_outcomes", 0, "id"), "LO1"),))),
            load_error("core.yaml.*is not a learning outcome id"),
            id="invalid-id",
        ),
        pytest.param(
            CORE_TEXT.replace("version: '2027.1'", "version: 2027.1"),
            load_error("core.yaml.*version"),
            id="unquoted-version",
        ),
        pytest.param(
            CORE_TEXT + "version: '9'",
            load_error("core.yaml.*duplicate key.*version"),
            id="duplicate-key",
        ),
        pytest.param(
            "x: !!python/object:os.system {}",
            load_error("core.yaml.*invalid YAML"),
            id="python-object-tag",
        ),
        pytest.param(INVALID_UTF8, load_error("core.yaml.*cannot read file"), id="invalid-utf8"),
        pytest.param(DIRECTORY, load_error("core.yaml.*cannot read file"), id="is-a-directory"),
    ],
)
def test_load_core(
    tmp_path: Path, content: str | bytes | Directory | None, expectation: AbstractContextManager
) -> None:
    # given
    path = tmp_path / "core.yaml"
    prepare(path, content)

    # when
    with expectation:
        package = load_core(path)

        # then
        assert package == EXPECTED_CORE


@pytest.mark.parametrize(
    ("content", "expectation"),
    [
        pytest.param(OVERLAY_TEXT, ok, id="valid"),
        pytest.param(None, load_error("overlay.yaml.*not found"), id="missing-file"),
        pytest.param("a: [1, 2", load_error("overlay.yaml.*invalid YAML"), id="bad-yaml"),
        pytest.param(dump(["a"]), load_error("overlay.yaml.*mapping"), id="list-at-top-level"),
        pytest.param(
            dump(with_changes(overlay_data(), ((("term",), "2027-winter"),))),
            load_error("overlay.yaml.*is not a term"),
            id="invalid-term",
        ),
        pytest.param(
            dump(with_changes(overlay_data(), ((("instructors",), "jdoe"),))),
            load_error("overlay.yaml.*instructors"),
            id="instructors-as-string",
        ),
        pytest.param(
            dump(
                with_changes(
                    overlay_data(),
                    ((("schedule",), [week_entry(1, [], [custom_item() | {"path": "../x"}])]),),
                )
            ),
            load_error("overlay.yaml.*relative path"),
            id="custom-path-leaves-folder",
        ),
        pytest.param(
            OVERLAY_TEXT.replace("core_version: '2027.1'", "core_version: 2027.1"),
            load_error("overlay.yaml.*core_version"),
            id="unquoted-core-version",
        ),
        pytest.param(
            OVERLAY_TEXT + "term: 2027-fall",
            load_error("overlay.yaml.*duplicate key.*term"),
            id="duplicate-key",
        ),
    ],
)
def test_load_overlay(
    tmp_path: Path, content: str | bytes | Directory | None, expectation: AbstractContextManager
) -> None:
    # given
    path = tmp_path / "overlay.yaml"
    prepare(path, content)

    # when
    with expectation:
        overlay = load_overlay(path)

        # then
        assert overlay == EXPECTED_OVERLAY


DASH_TITLE = "Intro " + chr(0x2013) + " Biostatistics " + chr(0xE9)
SPARSE_OVERLAY = with_changes(
    overlay_data(),
    ((("schedule",), []), (("custom_assessments",), [])),
)


@pytest.mark.parametrize(
    ("model_class", "data", "needle", "existing"),
    [
        pytest.param(CorePackage, package_data(), "", None, id="core"),
        pytest.param(SectionOverlay, overlay_data(), "", None, id="overlay"),
        pytest.param(SectionOverlay, SPARSE_OVERLAY, "", None, id="overlay-with-defaults"),
        pytest.param(
            SectionOverlay, overlay_data(), "", "stale: true", id="overwrites-existing-file"
        ),
        pytest.param(
            CorePackage,
            with_changes(package_data(), ((("course", "title"), DASH_TITLE),)),
            DASH_TITLE,
            None,
            id="non-ascii-core",
        ),
    ],
)
def test_save_yaml(
    tmp_path: Path,
    model_class: type[BaseModel],
    data: dict[str, Any],
    needle: str,
    existing: str | None,
) -> None:
    # given
    model = model_class.model_validate(data)
    path = tmp_path / "nested" / "deeper" / "file.yaml"
    path.parent.mkdir(parents=True)
    prepare(path, existing)

    # when
    save_yaml(model, path)

    # then
    assert model_class.model_validate(yaml.safe_load(path.read_text(encoding="utf-8"))) == model
    assert needle in path.read_text(encoding="utf-8")


SCHEMA_NAMES = ["core-package.schema.json", "section-overlay.schema.json"]


@pytest.mark.parametrize(
    ("file_name", "property_name", "pattern_starts", "failure", "old_files"),
    [
        pytest.param("core-package.schema.json", "course", {}, None, False, id="core"),
        pytest.param(
            "section-overlay.schema.json",
            "term",
            {"term": "^[0-9]{4}-"},
            None,
            False,
            id="overlay",
        ),
        pytest.param(
            "core-package.schema.json", "course", {}, "first-write", False, id="first-write-fails"
        ),
        pytest.param(
            "core-package.schema.json",
            "course",
            {},
            "second-write",
            False,
            id="second-write-fails",
        ),
        pytest.param(
            "core-package.schema.json",
            "course",
            {},
            "second-write",
            True,
            id="second-write-fails-old-files-kept",
        ),
        pytest.param(
            "core-package.schema.json",
            "course",
            {},
            "second-rename",
            False,
            id="second-rename-fails",
        ),
        pytest.param(
            "core-package.schema.json",
            "course",
            {},
            "second-rename",
            True,
            id="second-rename-fails-old-files-restored",
        ),
    ],
)
def test_export_json_schema(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    file_name: str,
    property_name: str,
    pattern_starts: dict[str, str],
    failure: str | None,
    old_files: bool,
) -> None:
    # given
    out_dir = tmp_path / "schemas" / "v1"
    if old_files:
        out_dir.mkdir(parents=True)
        for name in SCHEMA_NAMES:
            (out_dir / name).write_text("old", encoding="utf-8")
    if failure == "first-write":
        fail_writes_named(monkeypatch, "core-package")
    if failure == "second-write":
        fail_writes_named(monkeypatch, "section-overlay")
    if failure == "second-rename":
        fail_second_replace(monkeypatch)

    # when
    expectation: AbstractContextManager[Any] = (
        nullcontext() if failure is None else pytest.raises(PermissionError)
    )
    with expectation:
        paths = export_json_schema(out_dir)
        first_run = {path.name: path.read_bytes() for path in paths}
        export_json_schema(out_dir)
    monkeypatch.undo()

    # then
    left = sorted(path.name for path in out_dir.iterdir()) if out_dir.exists() else []
    if failure is not None:
        assert left == (SCHEMA_NAMES if old_files else [])
        assert all((out_dir / name).read_text(encoding="utf-8") == "old" for name in left)
        return
    assert left == SCHEMA_NAMES
    assert {path.name: path.read_bytes() for path in paths} == first_run
    assert sorted(path.name for path in paths) == SCHEMA_NAMES
    schema = json.loads((out_dir / file_name).read_text(encoding="utf-8"))
    assert property_name in schema["properties"]
    assert "Cross-field" in schema["description"]
    assert "unique instructors" in schema["description"]
    assert "relative file paths" in schema["description"]
    assert "lowercases" in schema["description"]
    for name, start in pattern_starts.items():
        assert schema["properties"][name]["pattern"].startswith(start)
    if file_name == "section-overlay.schema.json":
        assert schema["properties"]["instructors"]["items"]["pattern"] == USERNAME_PATTERN


@pytest.mark.parametrize(
    ("model_class", "data", "needle"),
    [
        pytest.param(CorePackage, package_data(), "", id="core"),
        pytest.param(SectionOverlay, overlay_data(), "", id="overlay"),
        pytest.param(SectionOverlay, SPARSE_OVERLAY, "", id="overlay-with-defaults"),
        pytest.param(
            CorePackage,
            with_changes(package_data(), ((("course", "title"), DASH_TITLE),)),
            DASH_TITLE,
            id="non-ascii-core",
        ),
    ],
)
def test_dump_yaml(model_class: type[BaseModel], data: dict[str, Any], needle: str) -> None:
    # given
    model = model_class.model_validate(data)

    # when
    text = dump_yaml(model)

    # then
    assert model_class.model_validate(yaml.safe_load(text)) == model
    assert needle in text


@pytest.mark.parametrize(
    "folder_parts",
    [
        pytest.param([], id="the-folder-itself"),
        pytest.param(["nested", "schemas"], id="nested-folder"),
    ],
)
def test_schema_paths(folder_parts: list[str], tmp_path: Path) -> None:
    # given
    out_dir = tmp_path.joinpath(*folder_parts)

    # when
    paths = schema_paths(out_dir)

    # then
    assert paths == [out_dir / "core-package.schema.json", out_dir / "section-overlay.schema.json"]
    assert not out_dir.exists() or list(out_dir.iterdir()) == []
