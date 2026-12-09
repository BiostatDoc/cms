from pathlib import Path

import pytest


def fail_writes_named(monkeypatch: pytest.MonkeyPatch, fragment: str) -> None:
    real_write_text = Path.write_text

    def write_text(self: Path, data: str, encoding: str | None = None) -> int:
        if fragment in self.name:
            real_write_text(self, "partial", encoding=encoding)
            raise PermissionError(13, "Permission denied", str(self))
        return real_write_text(self, data, encoding=encoding)

    monkeypatch.setattr(Path, "write_text", write_text)


def fail_second_replace(monkeypatch: pytest.MonkeyPatch, interrupt: bool = False) -> None:
    real_replace = Path.replace
    calls: list[Path] = []

    def replace(self: Path, target: Path) -> Path:
        calls.append(self)
        if len(calls) == 2:
            if interrupt:
                raise KeyboardInterrupt
            raise PermissionError(13, "Permission denied", str(target))
        return real_replace(self, target)

    monkeypatch.setattr(Path, "replace", replace)
