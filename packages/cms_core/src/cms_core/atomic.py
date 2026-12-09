from contextlib import suppress
from pathlib import Path

STAGING_SUFFIX = ".tmp"
UNRESTORED_NOTE_PREFIX = "not restored: "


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
                error.filename2 = None
                raise
    except BaseException as error:
        stuck: list[Path] = []
        for path in created:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                stuck.append(path)
        for path, content in previous.items():
            try:
                path.write_bytes(content)
            except OSError:
                stuck.append(path)
        if stuck:
            error.add_note(UNRESTORED_NOTE_PREFIX + ", ".join(str(path) for path in stuck))
        raise
    finally:
        for staged_path in staged:
            with suppress(OSError):
                staged_path.unlink(missing_ok=True)
