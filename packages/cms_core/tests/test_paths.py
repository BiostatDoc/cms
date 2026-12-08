from contextlib import AbstractContextManager, nullcontext

import pytest
from cms_core.paths import validate_relative_path

ok = nullcontext()


def rejected(reason: str) -> AbstractContextManager:
    return pytest.raises(ValueError, match=f"relative path.*{reason}")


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
        pytest.param("/etc/passwd", rejected("absolute"), id="unix-absolute"),
        pytest.param(r"\\server\share\f.txt", rejected("absolute"), id="unc"),
        pytest.param(r"\windows\f.txt", rejected("absolute"), id="leading-backslash"),
        pytest.param(r"C:\Users\me\f.pdf", rejected("drive letter"), id="drive-backslash"),
        pytest.param("C:/f.pdf", rejected("drive letter"), id="drive-slash"),
        pytest.param("c:f.pdf", rejected("drive letter"), id="drive-relative"),
        pytest.param("C:", rejected("drive letter"), id="drive-only"),
        pytest.param("a:b.txt", rejected("drive letter"), id="colon-at-index-one"),
        pytest.param("../secret.txt", rejected("up a folder"), id="parent"),
        pytest.param("a/../../b", rejected("up a folder"), id="nested-parent"),
        pytest.param(r"a\..\b", rejected("up a folder"), id="backslash-parent"),
        pytest.param(r"..\x", rejected("up a folder"), id="leading-backslash-parent"),
        pytest.param(r"x\..", rejected("up a folder"), id="trailing-backslash-parent"),
        pytest.param("a/b/..", rejected("up a folder"), id="trailing-parent"),
        pytest.param("..", rejected("up a folder"), id="only-parent"),
        pytest.param(" ../x", rejected("up a folder"), id="leading-space-parent"),
        pytest.param("a/.. ", rejected("up a folder"), id="trailing-space-parent"),
        pytest.param("/a\x00", rejected("control character"), id="control-before-absolute"),
        pytest.param(r"\..", rejected("absolute"), id="absolute-before-parent"),
        pytest.param("C:/../x", rejected("drive letter"), id="drive-before-parent"),
        pytest.param("\t", rejected("empty"), id="whitespace-control-is-empty"),
        pytest.param("", rejected("empty"), id="empty"),
        pytest.param("   ", rejected("empty"), id="blank"),
        pytest.param("a\x00b", rejected("control character"), id="nul"),
        pytest.param("a\tb", rejected("control character"), id="tab"),
        pytest.param("a\nb", rejected("control character"), id="newline"),
        pytest.param("..\n", rejected("control character"), id="parent-with-newline"),
        pytest.param("a\x7fb", rejected("control character"), id="delete-character"),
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
