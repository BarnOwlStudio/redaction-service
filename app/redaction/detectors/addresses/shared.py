# The parts of an address that all countries use. Each country has its own file, which builds its patterns with these.
# The README in this folder explains how to add a country.

# A word that starts with a capital letter, also with accents: Hadworth, Łąkowa, Ashcombe-Vane
CAPITAL = r"[^\W\d_a-zß-öø-ÿąćęłńóśźż]"
WORD = rf"{CAPITAL}[\w'’-]{{0,40}}"

# What may not come right before or after an address, so we never take a piece of a longer word or number
STREET_START = r"(?<![\w.,/-])"
POSTCODE_START = r"(?<![\w-])"
POSTCODE_END = r"(?![\w-])"

# 2026 after a street or a town is a year, not a house number
YEAR = r"(?:19|20)\d\d(?!\d)"

# With one of these after it, a number is a date or a time: "Kerkstraat 15 mei", "Kerkstraat 10 uur"
NOT_A_HOUSE = "|".join([
    "January|February|March|April|May|June|July|August|September|October|November|December",
    "januari|februari|maart|mei|juni|juli|augustus|oktober|uur",
    "stycznia|lutego|marca|kwietnia|maja|czerwca|lipca|sierpnia|września|października|listopada|grudnia",
])

# 14, 14a, 14 A, 12-14, 7/12, 8 bis, 8 m. 3. Not 10.30 or 14%
HOUSE_NUMBER = rf"""
    (?!{YEAR}) \d{{1,4}} (?:[a-zA-Z]|[ ][A-Z])? (?:[ ]?[-/][ ]?\d{{1,4}}[a-zA-Z]?)?
    (?:[ ](?:m\.|lok\.)[ ]?\d{{1,4}}|[ ]bis)?
    (?! [\w%/-] | [.,:]\d | \.?[ ](?i:{NOT_A_HOUSE})\b )
"""

# One or two words, also with "aan de" or "op" between them: Zielonogaj, Den Haag, Bergen op Zoom
TOWN = rf"{WORD}(?:[ ](?:(?:aan[ ](?:de|den|het)|op|am|nad)[ ])?{CAPITAL}[a-ząćęłńóśźż][\w'’-]{{0,40}})?"
