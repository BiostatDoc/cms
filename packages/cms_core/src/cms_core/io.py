import json
from collections.abc import Hashable
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ValidationError
from yaml.constructor import ConstructorError

from cms_core.overlay import SectionOverlay
from cms_core.schema import CorePackage

SCHEMA_NOTE = (
    "Field constraints only: types, required keys, id and term patterns, and ranges. "
    "Cross-field rules are not expressed here and are checked when the file is loaded "
    "and by the linter: references between ids, week limits, rubric score ranges, "
    "unique instructors, and relative file paths. The loader lowercases instructor "
    "usernames before checking them; the pattern here is for lowercase names."
)


MERGE_TAG = "tag:yaml.org,2002:merge"


class LoadError(Exception):
    pass


class _UniqueKeyLoader(yaml.SafeLoader):
    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        seen: set[Hashable] = set()
        for key_node, _ in node.value:
            if key_node.tag == MERGE_TAG:
                continue
            key = self.construct_object(key_node, deep=deep)
            if isinstance(key, Hashable) and key in seen:
                raise ConstructorError(None, None, f"duplicate key: {key!r}", key_node.start_mark)
            if isinstance(key, Hashable):
                seen.add(key)
        return super().construct_mapping(node, deep=deep)


def _read_mapping(path: Path) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise LoadError(f"{path}: file not found") from None
    except (OSError, UnicodeDecodeError) as error:
        raise LoadError(f"{path}: cannot read file: {error}") from error
    try:
        data = yaml.load(text, Loader=_UniqueKeyLoader)
    except yaml.YAMLError as error:
        raise LoadError(f"{path}: invalid YAML: {error}") from error
    if not isinstance(data, dict):
        raise LoadError(f"{path}: top level must be a mapping")
    return data


def _load[T: BaseModel](path: Path, model_class: type[T]) -> T:
    data = _read_mapping(path)
    try:
        return model_class.model_validate(data)
    except ValidationError as error:
        raise LoadError(f"{path}: {error}") from error


def load_core(path: Path) -> CorePackage:
    return _load(path, CorePackage)


def load_overlay(path: Path) -> SectionOverlay:
    return _load(path, SectionOverlay)


def dump_yaml(model: BaseModel) -> str:
    data = model.model_dump(mode="json", exclude_defaults=True)
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)


def save_yaml(model: BaseModel, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dump_yaml(model), encoding="utf-8")


SCHEMA_TARGETS = [
    (CorePackage, "core-package.schema.json"),
    (SectionOverlay, "section-overlay.schema.json"),
]


def schema_paths(out_dir: Path) -> list[Path]:
    return [out_dir / file_name for _, file_name in SCHEMA_TARGETS]


def export_json_schema(out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = schema_paths(out_dir)
    staged = [path.with_name(path.name + ".tmp") for path in paths]
    created: list[Path] = []
    previous: dict[Path, bytes] = {}
    try:
        for (model_class, _), staged_path, path in zip(SCHEMA_TARGETS, staged, paths, strict=True):
            schema = model_class.model_json_schema()
            schema["description"] = SCHEMA_NOTE
            try:
                staged_path.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
            except OSError as error:
                error.filename = str(path)
                raise
        for staged_path, path in zip(staged, paths, strict=True):
            if path.exists():
                previous[path] = path.read_bytes()
            else:
                created.append(path)
            staged_path.replace(path)
    except BaseException:
        for path in created:
            path.unlink(missing_ok=True)
        for path, content in previous.items():
            path.write_bytes(content)
        raise
    finally:
        for staged_path in staged:
            staged_path.unlink(missing_ok=True)
    return paths
