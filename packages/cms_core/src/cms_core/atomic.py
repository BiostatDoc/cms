from contextlib import suppress
from pathlib import Path

STAGING_SUFFIX = ".tmp"


def write_files_atomically(contents: dict[Path, str]) -> None:
    paths = list(contents)
    staged = [path.with_name(path.name + STAGING_SUFFIX) for path in paths]
    created: list[Path] = []
    previous: dict[Path, bytes] = {}
    try:
        for staged_path, path in zip(staged, paths, strict=True):
            try:
                staged_path.write_text(contents[path], encoding="utf-8")
            except OSError as error:
                error.filename = str(path)
                raise
        for staged_path, path in zip(staged, paths, strict=True):
            if path.exists():
                previous[path] = path.read_bytes()
            else:
                created.append(path)
            try:
                staged_path.replace(path)
            except OSError as error:
                error.filename = str(path)
                raise
    except BaseException:
        for path in created:
            with suppress(OSError):
                path.unlink(missing_ok=True)
        for path, content in previous.items():
            with suppress(OSError):
                path.write_bytes(content)
        raise
    finally:
        for staged_path in staged:
            staged_path.unlink(missing_ok=True)
