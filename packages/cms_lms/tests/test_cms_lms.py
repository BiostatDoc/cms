import cms_lms


def test_version() -> None:
    # given
    expected = "0.1.0"

    # when
    version = cms_lms.__version__

    # then
    assert version == expected
