from pathlib import Path

import pytest
from cms_core.atomic import STAGING_SUFFIX


def fail_writes_named(monkeypatch: pytest.MonkeyPatch, fragment: str) -> None:
    real_write_text = Path.write_text

    def write_text(self: Path, data: str, encoding: str | None = None) -> int:
        if fragment in self.name:
            real_write_text(self, "partial", encoding=encoding)
            raise PermissionError(13, "Permission denied", str(self))
        return real_write_text(self, data, encoding=encoding)

    monkeypatch.setattr(Path, "write_text", write_text)


def fail_replace_number(
    monkeypatch: pytest.MonkeyPatch, number: int, interrupt: bool = False
) -> None:
    real_replace = Path.replace
    calls: list[Path] = []

    def replace(self: Path, target: Path) -> Path:
        calls.append(self)
        if len(calls) == number:
            if interrupt:
                raise KeyboardInterrupt
            raise PermissionError(13, "Permission denied", str(self), None, str(target))
        return real_replace(self, target)

    monkeypatch.setattr(Path, "replace", replace)


def fail_restores_named(monkeypatch: pytest.MonkeyPatch, fragment: str) -> None:
    real_write_bytes = Path.write_bytes

    def write_bytes(self: Path, data: bytes) -> int:
        if fragment in self.name:
            raise PermissionError(13, "Permission denied", str(self))
        return real_write_bytes(self, data)

    monkeypatch.setattr(Path, "write_bytes", write_bytes)


def fail_unlinks_named(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    real_unlink = Path.unlink

    def unlink(self: Path, missing_ok: bool = False) -> None:
        if self.name == name:
            raise PermissionError(13, "Permission denied", str(self))
        real_unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", unlink)


def fail_staging_unlinks(monkeypatch: pytest.MonkeyPatch) -> None:
    real_unlink = Path.unlink

    def unlink(self: Path, missing_ok: bool = False) -> None:
        if self.name.endswith(STAGING_SUFFIX):
            raise PermissionError(13, "Permission denied", str(self))
        real_unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", unlink)
