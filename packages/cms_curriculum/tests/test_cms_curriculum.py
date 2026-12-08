import cms_curriculum


def test_version() -> None:
    # given
    expected = "0.1.0"

    # when
    version = cms_curriculum.__version__

    # then
    assert version == expected
