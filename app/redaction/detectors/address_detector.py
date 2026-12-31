import re

from app.redaction.pii_match import PiiMatch

# The model finds streets and towns, but not the house number and the postcode. Together those still point to one house.

# A word that starts with a capital letter, also with accents: Hadworth, Łąkowa, Ashcombe-Vane
CAPITAL = r"[^\W\d_a-zß-öø-ÿąćęłńóśźż]"
WORD = rf"{CAPITAL}[\w'’-]{{0,40}}"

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

FLAT = r"(?: (?:Flat|Unit|Apartment|Suite)[ ]\d{1,4}[a-zA-Z]? ,?[ ] )?"

ENGLISH_STREET = "Street|Road|Lane|Avenue|Close|Crescent"

# Only after a house number, because these are ordinary words too: "Harry Hill", "Google Drive"
STREET_OR_WORD = (f"{ENGLISH_STREET}|Drive|Court|Way|Place|Gardens|Terrace|Grove|Hill|Row|Square|Mews|Walk|Park|Green"
                  "|View|Rise")

DUTCH_STREET = "straat|laan|plein|gracht|singel|steeg|dreef|kade|weg|dijk|hof|pad"

POLISH_STREET = r"[Uu]l\.|[Aa]l\.|[Oo]s\.|[Pp]l\.|[Uu]lic[aęyi]ą?|[Aa]lej[aęi]|[Oo]siedl[eua]"

# ZZ99 9ZZ. A line can break in the middle. "A29 7PM" is a road and a time
BRITISH_POSTCODE = r"[A-Z]{1,2}\d[A-Z\d]?\s?\d(?!AM|PM)[A-Z]{2}(?!\w)"

STREET = re.compile(
    rf"""
    (?<![\w.,/-])
    (?:
        (?:
            # 14 Jasmine Close, Flat 3, 8 Orchard Court. A line can break before the last word
            {FLAT} {HOUSE_NUMBER} [ ] (?:{WORD}[ ]){{0,3}} {WORD}[ \n] (?:{STREET_OR_WORD})
            # Station Road, Unit 4, Mill Lane
          | {FLAT} (?!(?:The|At|On|In|From|Near|To|And|Of|Off|For|Along)[ ])
            (?:{WORD}[ ])? {WORD}[ \n] (?:{ENGLISH_STREET})
        )
        (?!\w)
        # Everything up to the postcode belongs to it, also on the next lines: 14 Jasmine Close, Leeds, ZZ99 9ZZ
        (?: (?:,?[ \n]{WORD}){{0,6}} ,?[ \n] {BRITISH_POSTCODE} )?

        # Kerkstraat 5, Lange Dijk 27a. Only with a number, because "Onderweg" is an ordinary word
      | (?:{WORD}[ ]){{0,2}} (?:{CAPITAL}\w{{1,30}}(?:{DUTCH_STREET})|Dijk|Weg|Plein|Laan|Hof) [ ] {HOUSE_NUMBER}

        # ul. Jaśminowa 14, ul. 3 Maja 5, ulicy Lipowej, ul. gen. Andersa 4. Without a number, only one word is sure
        # to be the street: the next one can be a person
      | (?:{POLISH_STREET}) [ ] (?:\d{{1,2}}[ ](?={WORD}))? (?:\w{{1,5}}\.[ ]?){{0,3}}
        {WORD} (?: (?:[ ]{WORD}){{0,2}} [ ]{HOUSE_NUMBER} )?
    )
    (?!\w)
    """,
    re.VERBOSE,
)

# One or two words, also with "aan de" or "op" between them: Zielonogaj, Den Haag, Bergen op Zoom
TOWN = rf"{WORD}(?:[ ](?:(?:aan[ ](?:de|den|het)|op|am|nad)[ ])?{CAPITAL}[a-ząćęłńóśźż][\w'’-]{{0,40}})?"

POSTCODE = re.compile(
    rf"""
    (?<![\w-])
    (?:
        {BRITISH_POSTCODE}
        # 1234 AB, but not "2026 EU"
      | (?: (?!{YEAR})[1-9]\d{{3}}[ ] | [1-9]\d{{3}} ) (?!EU|KM|MW|TV)[A-Z]{{2}} (?:[ ]{TOWN})?
        # 43-999 Zielonogaj. Only with a town of at least three letters: "10-150" and "25-310 CD" can be anything
      | \d{{2}}-\d{{3}} [ ] (?=\w{{3}}){TOWN}
    )
    (?![\w-])
    """,
    re.VERBOSE,
)

# Also a house number if the model found the street: "Zamkowa 9, ". What comes next has to look like the end of
# an address, so "in Utrecht 9 houses" keeps its 9
NUMBER_AFTER = re.compile(rf"[ ]{HOUSE_NUMBER} (?= $ | \n | [^\w\s] | [ ](?:{WORD}|w|we|in|te)\b )", re.VERBOSE)

# What is in an address, but is not the name of a street or a town
NOT_A_NAME = re.compile(
    rf"""
    \b(?:Flat|Unit|Apartment|Suite)\b | (?<!\w)(?:{POLISH_STREET})(?!\w)
    # A Dutch postcode, and everything else with a digit in it
  | \d{{4}}[ ]?[A-Z]{{2}}\b | \S*\d\S*
    # The next line, but a line can also break inside a street: "Jasmine\nClose"
  | , | \n(?!(?:{STREET_OR_WORD})\b)
    """,
    re.VERBOSE,
)


def find_addresses(text: str) -> list[PiiMatch]:
    """Finds streets with their house number, and postcodes with their town. The matches can overlap."""
    return [
        PiiMatch("ADDRESS", found.start(), found.end())
        for pattern in [STREET, POSTCODE]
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
    streets = len(STREET.findall(both))
    postcodes = len(POSTCODE.findall(both))

    return streets <= 1 and postcodes <= 1 and streets + postcodes > 0
