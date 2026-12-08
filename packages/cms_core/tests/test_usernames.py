import re
from contextlib import AbstractContextManager, nullcontext

import pytest
from cms_core.usernames import USERNAME_PATTERN, validate_username

NEWLINE = chr(10)
E_ACUTE = chr(0xE9)
KELVIN_SIGN = chr(0x212A)
DOTTED_CAPITAL_I = chr(0x130)
FULLWIDTH_J = chr(0xFF4A)
ARABIC_INDIC_THREE = chr(0x663)
TAB = chr(9)


def accepted() -> AbstractContextManager:
    return nullcontext()


def not_a_username(value: str) -> AbstractContextManager:
    message = f"{value!r} is not a username; use lowercase letters and digits, like jdoe or jdoe2"
    return pytest.raises(ValueError, match=re.escape(message))


@pytest.mark.parametrize(
    ("value", "expectation", "expected"),
    [
        pytest.param("jdoe", accepted(), "jdoe", id="letters-only"),
        pytest.param("jdoe2", accepted(), "jdoe2", id="one-digit"),
        pytest.param("jdoe123", accepted(), "jdoe123", id="three-digits"),
        pytest.param("ab", accepted(), "ab", id="shortest-letters"),
        pytest.param("abcdefghijkl", accepted(), "abcdefghijkl", id="twelve-letters"),
        pytest.param("JDoe", accepted(), "jdoe", id="lowercased"),
        pytest.param("JDOE2", accepted(), "jdoe2", id="lowercased-with-digit"),
        pytest.param("j", not_a_username("j"), None, id="one-letter"),
        pytest.param(
            "abcdefghijklm", not_a_username("abcdefghijklm"), None, id="thirteen-letters"
        ),
        pytest.param("jdoe1234", not_a_username("jdoe1234"), None, id="four-digits"),
        pytest.param("jane doe", not_a_username("jane doe"), None, id="space"),
        pytest.param("Jane Doe", not_a_username("Jane Doe"), None, id="space-and-capitals"),
        pytest.param("j.doe", not_a_username("j.doe"), None, id="dot"),
        pytest.param(
            "jdoe@email.sc.edu", not_a_username("jdoe@email.sc.edu"), None, id="email-address"
        ),
        pytest.param("jdoe2x", not_a_username("jdoe2x"), None, id="letter-after-digit"),
        pytest.param("2jdoe", not_a_username("2jdoe"), None, id="digit-first"),
        pytest.param("", not_a_username(""), None, id="empty"),
        pytest.param(
            "jd" + E_ACUTE + "e", not_a_username("jd" + E_ACUTE + "e"), None, id="non-ascii-letter"
        ),
        pytest.param(
            "Kate".replace("K", KELVIN_SIGN),
            not_a_username("Kate".replace("K", KELVIN_SIGN)),
            None,
            id="kelvin-sign-would-lowercase-to-k",
        ),
        pytest.param(
            DOTTED_CAPITAL_I + "ris",
            not_a_username(DOTTED_CAPITAL_I + "ris"),
            None,
            id="dotted-capital-i",
        ),
        pytest.param(
            FULLWIDTH_J + "doe", not_a_username(FULLWIDTH_J + "doe"), None, id="fullwidth-letter"
        ),
        pytest.param(
            "jdoe" + ARABIC_INDIC_THREE,
            not_a_username("jdoe" + ARABIC_INDIC_THREE),
            None,
            id="non-ascii-digit",
        ),
        pytest.param("jdoe" + TAB, not_a_username("jdoe" + TAB), None, id="tab"),
        pytest.param("jdoe ", not_a_username("jdoe "), None, id="trailing-space"),
        pytest.param("jdoe" + NEWLINE, not_a_username("jdoe" + NEWLINE), None, id="newline"),
        pytest.param(" jdoe", not_a_username(" jdoe"), None, id="leading-space"),
    ],
)
def test_validate_username(
    value: str, expectation: AbstractContextManager, expected: str | None
) -> None:
    # given
    pattern = USERNAME_PATTERN

    # when
    with expectation:
        result = validate_username(value)

        # then
        assert result == expected
        assert re.fullmatch(pattern, result)
