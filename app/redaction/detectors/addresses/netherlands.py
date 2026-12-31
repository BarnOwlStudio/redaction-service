import re

from app.redaction.detectors.addresses.shared import (CAPITAL, HOUSE_NUMBER, POSTCODE_END, POSTCODE_START,
                                                      STREET_START, TOWN, WORD, YEAR)

STREET_ENDING = "straat|laan|plein|gracht|singel|steeg|dreef|kade|weg|dijk|hof|pad"

# Kerkstraat 5, Lange Dijk 27a. Only with a number, because "Onderweg" is an ordinary word
STREET = re.compile(
    rf"""
    {STREET_START}
    (?:{WORD}[ ]){{0,2}} (?:{CAPITAL}\w{{1,30}}(?:{STREET_ENDING})|Dijk|Weg|Plein|Laan|Hof) [ ] {HOUSE_NUMBER}
    """,
    re.VERBOSE,
)

# 1234 AB Utrecht, also without the town, but not "2026 EU"
POSTCODE = re.compile(
    rf"""
    {POSTCODE_START}
    (?: (?!{YEAR})[1-9]\d{{3}}[ ] | [1-9]\d{{3}} ) (?!EU|KM|MW|TV)[A-Z]{{2}} (?:[ ]{TOWN})?
    {POSTCODE_END}
    """,
    re.VERBOSE,
)
