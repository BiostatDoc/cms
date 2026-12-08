import cms_core


def test_version() -> None:
    # given
    expected = "0.1.0"

    # when
    version = cms_core.__version__

    # then
    assert version == expected
