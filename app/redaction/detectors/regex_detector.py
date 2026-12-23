import re

from phonenumbers import PhoneNumberMatcher

from app.redaction.pii_match import PiiMatch

# The countries whose local phone numbers we recognise. Numbers with a country code (+47 ...) are found for
# every country, also those not listed here. Norway is left out on purpose: its rules match about half of all
# 8-digit numbers.
REGIONS = ["PL", "GB", "DE", "UA", "NL", "CZ", "FR", "ES", "IT", "SE", "US"]

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")

# Day and month in either order (EU and US): only the digits count.
DATE = re.compile(
    r"""
    (?<!\d)
    (?:
        # 15.10.2026, 15/10/2026, 15-10-2026, 15. 10. 2026
        \d{1,2} ([/-]|\.[ ]?) \d{1,2} \1 (?:19|20)\d\d
        # 2026-10-15
      | (?:19|20)\d\d ([./-]) \d{1,2} \2 \d{1,2}
        # 15 10 2026 and 15.10.26: these can also be a piece of a phone number (01.12.26.45.89),
        # so no other digits may be next to them, except a time (15.10.26 10:30)
      | (?<!\+) (?<!\d[ ./)-])
        (?:0?[1-9]|[12]\d|3[01])
        (?: [ ] (?:0?[1-9]|[12]\d|3[01]) [ ] (?:19|20)\d\d
          | ([./-]) (?:0?[1-9]|[12]\d|3[01]) \3 \d\d
        )
        (?! [ ./-]? \d (?!\d?:\d\d) )
    )
    (?!\d)
    """,
    re.VERBOSE,
)

# The safety net next to the phone library: it knows no countries, so it also finds numbers the library
# considers invalid (a typo, a missing area code).
PHONE = re.compile(
    r"""
    (?<!\w)
    (?:
        # Long: 9 to 15 digits, brackets allowed
        \+?\(?\d(?:[ -]?(?:[()][ -]?)?\d){8,14}
        # Short, written like 123 45 67
      | \d{3}[ -]\d{2}[ -]\d{2}
        # Short, written like 555-1234
      | \d{3}-\d{4}
    )
    (?!\w)
    """,
    re.VERBOSE,
)


def find_emails_and_phones(text: str) -> list[PiiMatch]:
    """Finds where the emails and phone numbers are; it changes nothing in the text itself. Names are not covered.
    The same phone number can be reported more than once."""
    matches = []

    for found in EMAIL.finditer(text):
        matches.append(PiiMatch("EMAIL", found.start(), found.end()))

    # Many dates look like a phone number in some country, so search for phones in a copy without dates.
    # Each date becomes equally many x's: the positions stay the same as in the original text.
    without_dates = DATE.sub(lambda date: "x" * len(date.group()), text)

    for found in PHONE.finditer(without_dates):
        matches.append(PiiMatch("PHONE", found.start(), found.end()))

    for region in REGIONS:
        for found in PhoneNumberMatcher(without_dates, region):
            matches.append(PiiMatch("PHONE", found.start, found.end))

    return matches
