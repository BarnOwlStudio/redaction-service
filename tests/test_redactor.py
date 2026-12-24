import pytest

from app.redaction.pii_match import PiiMatch
from app.redaction.redactor import Placeholders, merge_overlaps, redact


def phone(start: int, end: int) -> PiiMatch:
    return PiiMatch("PHONE", start, end)


def email(start: int, end: int) -> PiiMatch:
    return PiiMatch("EMAIL", start, end)


@pytest.mark.parametrize(
    "matches, expected",
    [
        pytest.param([], [], id="nothing found"),
        pytest.param([phone(5, 21)], [phone(5, 21)], id="one match"),
        pytest.param([phone(5, 10), phone(20, 25)], [phone(5, 10), phone(20, 25)], id="no overlap"),
        pytest.param([phone(20, 25), phone(5, 10)], [phone(5, 10), phone(20, 25)], id="sorted by position"),
        pytest.param([phone(5, 21), phone(5, 21)], [phone(5, 21)], id="the same match twice"),
        pytest.param([phone(5, 21), phone(9, 12)], [phone(5, 21)], id="one inside the other"),
        pytest.param([phone(5, 15), phone(10, 21)], [phone(5, 21)], id="partly overlapping"),
        pytest.param([phone(0, 5), phone(4, 9), phone(8, 12)], [phone(0, 12)], id="a chain of three"),
        pytest.param([phone(5, 10), email(10, 20)], [phone(5, 10), email(10, 20)], id="touching is not overlapping"),
        pytest.param([phone(0, 9), email(0, 21)], [email(0, 21)], id="the longest one gives the type"),
    ],
)
def test_merge_overlaps(matches, expected):
    assert merge_overlaps(matches) == expected


def test_new_texts_are_numbered_from_one():
    placeholders = Placeholders()

    assert placeholders.get("PHONE", "07700 900412") == "[PHONE_1]"
    assert placeholders.get("PHONE", "01632 960918") == "[PHONE_2]"


def test_the_same_text_gets_the_same_placeholder():
    placeholders = Placeholders()
    first = placeholders.get("PHONE", "07700 900412")
    placeholders.get("PHONE", "01632 960918")

    assert placeholders.get("PHONE", "07700 900412") == first


def test_each_type_has_its_own_numbers():
    placeholders = Placeholders()

    assert placeholders.get("PHONE", "07700 900412") == "[PHONE_1]"
    assert placeholders.get("EMAIL", "kev@example.com") == "[EMAIL_1]"


def test_a_text_inside_another_text_is_still_new():
    placeholders = Placeholders()

    assert placeholders.get("PHONE", "07700 900412") == "[PHONE_1]"
    assert placeholders.get("PHONE", "900412") == "[PHONE_2]"


def test_redact_replaces_the_matches_and_keeps_the_rest():
    result = redact(["Call the builder on 07700 900412 or kev@example.com, before 15.10.2026."])

    assert result.texts == ["Call the builder on [PHONE_1] or [EMAIL_1], before 15.10.2026."]
    assert result.mapping == {"[PHONE_1]": "07700 900412", "[EMAIL_1]": "kev@example.com"}


def test_redact_shares_placeholders_between_texts():
    result = redact(["Call 07700 900412.", "Call 01632 960918 or 07700 900412."])

    assert result.texts == ["Call [PHONE_1].", "Call [PHONE_2] or [PHONE_1]."]
    assert result.mapping == {"[PHONE_1]": "07700 900412", "[PHONE_2]": "01632 960918"}


def test_redact_starts_over_for_every_request():
    redact(["Call 07700 900412."])

    result = redact(["Call 01632 960918."])

    assert result.texts == ["Call [PHONE_1]."]
    assert result.mapping == {"[PHONE_1]": "01632 960918"}


@pytest.mark.parametrize("texts", [[], [""], ["Nothing to hide here.", "Electrician"]])
def test_redact_leaves_texts_without_matches_alone(texts):
    result = redact(texts)

    assert result.texts == texts
    assert result.mapping == {}


def test_the_mapping_brings_the_original_back():
    original = "builder: 07700 900412\noffice: +48 601 234 567, anna@example.com\n\nZażółć gęślą jaźń."
    result = redact([original])
    [redacted] = result.texts

    for placeholder, text in result.mapping.items():
        redacted = redacted.replace(placeholder, text)

    assert len(result.mapping) == 3
    assert redacted == original
