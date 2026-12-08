from contextlib import AbstractContextManager, nullcontext

import pytest
from cms_core.paths import validate_relative_path

ok = nullcontext()


def rejected() -> AbstractContextManager:
    return pytest.raises(ValueError, match="relative path")


@pytest.mark.parametrize(
    ("value", "expectation"),
    [
        pytest.param("materials/m01.qmd", ok, id="folder-and-file"),
        pytest.param("a/b/c.pdf", ok, id="nested"),
        pytest.param("file.txt", ok, id="bare-file"),
        pytest.param("./notes.txt", ok, id="dot-prefix"),
        pytest.param("a..b/c.txt", ok, id="dots-inside-name"),
        pytest.param("my folder/file 1.pdf", ok, id="spaces"),
        pytest.param("a//b", ok, id="double-slash"),
        pytest.param("a/./b", ok, id="current-folder-segment"),
        pytest.param("a/", ok, id="trailing-slash"),
        pytest.param("a/..../b", ok, id="four-dots"),
        pytest.param("file:name.txt", ok, id="colon-after-first-two"),
        pytest.param("ab:cd", ok, id="colon-at-index-two"),
        pytest.param("/etc/passwd", rejected(), id="unix-absolute"),
        pytest.param(r"\\server\share\f.txt", rejected(), id="unc"),
        pytest.param(r"\windows\f.txt", rejected(), id="leading-backslash"),
        pytest.param(r"C:\Users\me\f.pdf", rejected(), id="drive-backslash"),
        pytest.param("C:/f.pdf", rejected(), id="drive-slash"),
        pytest.param("c:f.pdf", rejected(), id="drive-relative"),
        pytest.param("C:", rejected(), id="drive-only"),
        pytest.param("a:b.txt", rejected(), id="colon-at-index-one"),
        pytest.param("../secret.txt", rejected(), id="parent"),
        pytest.param("a/../../b", rejected(), id="nested-parent"),
        pytest.param(r"a\..\b", rejected(), id="backslash-parent"),
        pytest.param(r"..\x", rejected(), id="leading-backslash-parent"),
        pytest.param(r"x\..", rejected(), id="trailing-backslash-parent"),
        pytest.param("a/b/..", rejected(), id="trailing-parent"),
        pytest.param("..", rejected(), id="only-parent"),
        pytest.param(" ../x", rejected(), id="leading-space-parent"),
        pytest.param("a/.. ", rejected(), id="trailing-space-parent"),
        pytest.param("", rejected(), id="empty"),
        pytest.param("   ", rejected(), id="blank"),
        pytest.param("a\x00b", rejected(), id="nul"),
        pytest.param("a\tb", rejected(), id="tab"),
        pytest.param("a\nb", rejected(), id="newline"),
        pytest.param("..\n", rejected(), id="parent-with-newline"),
        pytest.param("a\x7fb", rejected(), id="delete-character"),
    ],
)
def test_validate_relative_path(value: str, expectation: AbstractContextManager) -> None:
    # given
    path = value

    # when
    with expectation:
        result = validate_relative_path(path)

        # then
        assert result == value
