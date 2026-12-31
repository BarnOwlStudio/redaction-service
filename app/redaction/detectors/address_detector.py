import re

from app.redaction.detectors.addresses import netherlands, poland, united_kingdom
from app.redaction.detectors.addresses.shared import HOUSE_NUMBER, WORD
from app.redaction.pii_match import PiiMatch

# The model finds streets and towns, but not the house number and the postcode. Together those still point to one house.

# We try all countries on every text: an English text can contain a Polish address. For another country, add a file in
# addresses/ and put its patterns in these lists.
STREETS = [united_kingdom.STREET, netherlands.STREET, poland.STREET]
POSTCODES = [united_kingdom.POSTCODE, netherlands.POSTCODE, poland.POSTCODE]

# Also a house number if the model found the street: "Zamkowa 9, ". What comes next has to look like the end of
# an address, so "in Utrecht 9 houses" keeps its 9
NUMBER_AFTER = re.compile(rf"[ ]{HOUSE_NUMBER} (?= $ | \n | [^\w\s] | [ ](?:{WORD}|w|we|in|te)\b )", re.VERBOSE)

# What is in an address, but is not the name of a street or a town
NOT_A_NAME = re.compile(
    rf"""
    \b(?:Flat|Unit|Apartment|Suite)\b | (?<!\w)(?:{poland.STREET_WORD})(?!\w)
    # A Dutch postcode, and everything else with a digit in it
  | \d{{4}}[ ]?[A-Z]{{2}}\b | \S*\d\S*
    # The next line, but a line can also break inside a street: "Jasmine\nClose"
  | , | \n(?!(?:{united_kingdom.STREET_OR_WORD})\b)
    """,
    re.VERBOSE,
)


def find_addresses(text: str) -> list[PiiMatch]:
    """Finds streets with their house number, and postcodes with their town. The matches can overlap."""
    return [
        PiiMatch("ADDRESS", found.start(), found.end())
        for pattern in STREETS + POSTCODES
        for found in pattern.finditer(text)
    ]


def whole_addresses(text: str, matches: list[PiiMatch]) -> list[PiiMatch]:
    """Adds the house number to a street that the model found, and joins the parts of one address into one match.
    The matches must be sorted and must not overlap."""
    result = []
    # Where the next match starts: a house number must not reach into it
    limits = [match.start for match in matches[1:]] + [len(text)]

    for match, limit in zip(matches, limits):
        if match.type == "ADDRESS":
            number = NUMBER_AFTER.match(text, match.end)
            if number and number.end() <= limit:
                match = PiiMatch("ADDRESS", match.start, number.end())

            if result and belong_together(text, result[-1], match):
                match = PiiMatch("ADDRESS", result.pop().start, match.end)

        result.append(match)

    return result


def street_and_town(address: str) -> list[str]:
    """"Flat 3, 8 Orchard Court, Leeds" gives "Orchard Court" and "Leeds", to search for them in the rest of the texts.
    Only for an address with a number: without one, the model is wrong too often to search for a part of it."""
    if not re.search(r"\d", address):
        return []

    parts = [part.strip() for part in NOT_A_NAME.split(address)]
    return [part for part in parts if part[:1].isupper()]


def belong_together(text: str, first: PiiMatch, second: PiiMatch) -> bool:
    """Two parts of one address: only a comma or a space between them, and at most one street and one postcode.
    "Manchester, Leeds" are two towns, so there has to be a street or a postcode."""
    if first.type != "ADDRESS" or text[first.end:second.start] not in [" ", ", "]:
        return False

    both = text[first.start:second.end]
    streets = count(STREETS, both)
    postcodes = count(POSTCODES, both)

    return streets <= 1 and postcodes <= 1 and streets + postcodes > 0


def count(patterns: list[re.Pattern], text: str) -> int:
    return sum(len(pattern.findall(text)) for pattern in patterns)
