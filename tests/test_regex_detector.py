import pytest

from app.detectors.regex_detector import detect


def found_in(text: str) -> list[tuple[str, str]]:
    """What detect finds, as (type, the text at those positions)."""
    return [(match.type, text[match.start:match.end]) for match in detect(text)]


@pytest.mark.parametrize(
    "text, email",
    [
        ("Mail d.brown@example.com today", "d.brown@example.com"),
        ("Mail d.brown@example.com.", "d.brown@example.com"),
        ("Mail d.brown@example.com, please", "d.brown@example.com"),
        ("Kev <kev+site@example.co.uk>", "kev+site@example.co.uk"),
        ("Napisz: łukasz.żak@example.pl", "łukasz.żak@example.pl"),
        ("first line\nkev@my-firm.example.com\nlast line", "kev@my-firm.example.com"),
    ],
)
def test_finds_an_email(text, email):
    assert found_in(text) == [("EMAIL", email)]


def test_finds_every_email_in_order():
    text = "d.brown@example.com or c.smith@example.com"

    assert found_in(text) == [
        ("EMAIL", "d.brown@example.com"),
        ("EMAIL", "c.smith@example.com"),
    ]


@pytest.mark.parametrize("text", ["", "no email here", "3 samples @ 10 euros", "kev@", "@example.com"])
def test_finds_nothing_without_an_email(text):
    assert detect(text) == []
