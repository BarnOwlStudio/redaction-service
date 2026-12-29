import re

from phonenumbers import PhoneNumberMatcher

from app.redaction.pii_match import PiiMatch

# The countries whose local phone numbers we recognise. Numbers with a country code (+47 ...) are found for
# every country, also those not listed here. Norway is left out on purpose: its rules match about half of all
# 8-digit numbers.
REGIONS = ["PL", "GB", "DE", "UA", "NL", "CZ", "FR", "ES", "IT", "SE", "US"]

# Letters, digits and _, and also accents that are stored as a separate character: é can be one character, or e + accent
LETTER = r"\w\u0300-\u036f"

# An apostrophe only counts inside the name (o'brien@), so quotes around an email stay outside.
# The part before the @ has at most 64 characters, says the standard. Without a limit, a text of 57,000 characters
# without spaces takes 10 seconds: for every letter, the search looks for an @ in the whole rest of the text.
# The last + is for two emails with nothing between them: nobody can tell where the first one ends, so they are one.
EMAIL = re.compile(rf"[{LETTER}.+-]{{1,64}}(?:['’][{LETTER}.+-]{{1,64}}){{0,3}}(?:@[{LETTER}-]+(?:\.[{LETTER}-]+)+)+")

# Turns no-break spaces (Word, web pages) into normal ones, so the patterns below only have to know one space
NORMAL_SPACES = str.maketrans({"\u00a0": " ", "\u202f": " "})

# A time with a dot, or from one time to another: 10.30, 9.00-12.30
DOT_TIME = r"(?:[01]?\d|2[0-3])\.[0-5]\d (?:[ ]?[-–][ ]? (?:[01]?\d|2[0-3])\.[0-5]\d)?"

TIME = re.compile(
    rf"""
    # 10:30 is always a time: nobody writes a phone number with a colon in it
    (?<![\d:]) (?:[01]?\d|2[0-3]):[0-5]\d (?::[0-5]\d)? (?![\d:])
    # 10.30 can be a piece of a phone number, so only right before a date: 10.30 15.10.2026
  | (?<!\d) (?<!\d[ ./)-]) {DOT_TIME}
    (?= [ ]+ (?: \d{{1,2}} ([ ./-]) \d{{1,2}} \1 (?:19|20)\d\d | \d{{1,2}} ([./-]) \d{{1,2}} \2 \d\d )
        (?! [ ./-]? \d ) )
    """,
    re.VERBOSE,
)

# Day and month in either order (EU and US): only the digits count.
DATE = re.compile(
    rf"""
    (?<!\d)
    (?:
        # 15.10.2026, 15/10/2026, 15-10-2026, 15. 10. 2026
        \d{{1,2}} ([/-]|\.[ ]?) \d{{1,2}} \1 (?:19|20)\d\d
        # 2026-10-15
      | (?:19|20)\d\d ([./-]) \d{{1,2}} \2 \d{{1,2}}
        # 15 10 2026 and 15.10.26: these can also be a piece of a phone number (01.12.26.45.89),
        # so no other digits may be next to them, except a time (15.10.26 10.30)
      | (?<!\+) (?<!\d[ ./)-])
        (?:0?[1-9]|[12]\d|3[01])
        (?: [ ] (?:0?[1-9]|[12]\d|3[01]) [ ] (?:19|20)\d\d
          | ([./-]) (?:0?[1-9]|[12]\d|3[01]) \3 \d\d
        )
        (?= [ ,]+ {DOT_TIME} (?![ .-]?\d) | (?! [ ./-]? \d ) )
    )
    (?!\d)
    # A time after the date belongs to it
    (?: [ ,]+ {DOT_TIME} (?![ .-]?\d) )?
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


def blank(found: re.Match) -> str:
    return "x" * len(found.group())


def find_emails_and_phones(text: str) -> list[PiiMatch]:
    """Finds where the emails and phone numbers are; it changes nothing in the text itself. Names are not covered.
    The same phone number can be reported more than once."""
    matches = []

    for found in EMAIL.finditer(text):
        matches.append(PiiMatch("EMAIL", found.start(), found.end()))

    # Many dates look like a phone number in some country, so search for phones in a copy without times and dates.
    # Each one becomes equally many x's: the positions stay the same as in the original text.
    without_times = TIME.sub(blank, text.translate(NORMAL_SPACES))
    without_dates = DATE.sub(blank, without_times)

    for found in PHONE.finditer(without_dates):
        matches.append(PiiMatch("PHONE", found.start(), found.end()))

    for region in REGIONS:
        for found in PhoneNumberMatcher(without_dates, region):
            matches.append(PiiMatch("PHONE", found.start, found.end))

    return matches
