import cms_web


def test_version() -> None:
    # given
    expected = "0.1.0"

    # when
    version = cms_web.__version__

    # then
    assert version == expected
