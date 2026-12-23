from datetime import date, timedelta

import pytest

from app.redaction.detectors.regex_detector import find_emails_and_phones


def found_in(text: str) -> list[tuple[str, str]]:
    """What find_emails_and_phones finds, as (type, the text at those positions)."""
    return [(match.type, text[match.start:match.end]) for match in find_emails_and_phones(text)]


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
    assert find_emails_and_phones(text) == []


@pytest.mark.parametrize(
    "text, phone",
    [
        ("David, tel. 07700 900412.", "07700 900412"),
        ("tel. +48 000 412 377, dom", "+48 000 412 377"),
        ("(kierownik, tel. 000 918 264)", "000 918 264"),
        ("Call 000-918-264 today", "000-918-264"),
        ("Call 000918264 today", "000918264"),
        ("first line\n07700 900412\nlast line", "07700 900412"),
        # Brackets
        ("Call (22) 123 45 67 today", "(22) 123 45 67"),
        ("Call +48 (22) 123 45 67 today", "+48 (22) 123 45 67"),
        ("Call +44 (0)20 7946 0958 today", "+44 (0)20 7946 0958"),
        ("Call (555) 123-4567 today", "(555) 123-4567"),
        # Short local numbers
        ("Call 123 45 67 today", "123 45 67"),
        ("Call 123-45-67.", "123-45-67"),
        ("Call 555-1234 today", "555-1234"),
        # Formats and countries that only the phone library knows
        ("Call 030/1234567 today", "030/1234567"),
        ("Call 600.700.800 today", "600.700.800"),
        ("Call 01.23.45.67.89 today", "01.23.45.67.89"),
        ("Call +380 50 123 4567 today", "+380 50 123 4567"),
        ("Call +678 22123 today", "+678 22123"),
        # A piece of the number looks like a date
        ("Call 01.12.26.45.89 today", "01.12.26.45.89"),
        ("Call 01 12 20 26 89 today", "01 12 20 26 89"),
        ("Call +33 1.12.26.45.89 today", "+33 1.12.26.45.89"),
        # Next to a date
        ("07700 900412 2026-10-15", "07700 900412"),
    ],
)
def test_finds_a_phone_number(text, phone):
    # A set: the regex and the library may both find the same number.
    assert set(found_in(text)) == {("PHONE", phone)}


@pytest.mark.parametrize(
    "text",
    [
        "Meeting on 15.10.2026",
        "Meeting on 15.10.2026 10:00",
        "Meeting on 14-15.10.2026",
        "Meeting on 2026-10-15",
        "Built in 1978, approx. 45 m²",
        "Budget: 1 500 000 zł",
        "Meeting on 2026-10-15 10:00",
        "Meeting on 15-10-2026 10:00",
        "(1) 2026-10-15",
        "The years 2026-2027",
        "43-999 Zielonogaj",
        "Order 960918",
    ],
)
def test_leaves_dates_and_amounts_alone(text):
    assert find_emails_and_phones(text) == []


def test_finds_an_email_and_a_phone_number_in_one_text():
    text = "Contact: d.brown@example.com, tel. 07700 900412."

    assert set(found_in(text)) == {
        ("EMAIL", "d.brown@example.com"),
        ("PHONE", "07700 900412"),
    }


@pytest.mark.parametrize(
    "date_format",
    [
        "%d.%m.%Y",
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%m/%d/%Y",
        "%Y-%m-%d",
        "%d.%m.%Y 10:00",
        "(1) %Y-%m-%d",
        "%d. %m. %Y",
        "%d %m %Y",
        "%d %m %Y 10:00",
        "%d.%m.%y",
        "%d-%m-%y",
        "%d.%m.%y 10:00",
    ],
)
def test_never_hides_a_date(date_format):
    # Every day of a year: to the phone library, some dates look like a phone number in some countries.
    days = [date(2026, 1, 1) + timedelta(days=day) for day in range(365)]
    texts = [f"Meeting on {day.strftime(date_format)} at the office" for day in days]

    assert [text for text in texts if find_emails_and_phones(text)] == []
