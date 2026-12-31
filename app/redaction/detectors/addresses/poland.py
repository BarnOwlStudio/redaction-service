import re

from app.redaction.detectors.addresses.shared import (HOUSE_NUMBER, POSTCODE_END, POSTCODE_START, STREET_START,
                                                      TOWN, WORD)

STREET_WORD = r"[Uu]l\.|[Aa]l\.|[Oo]s\.|[Pp]l\.|[Uu]lic[aęyi]ą?|[Aa]lej[aęi]|[Oo]siedl[eua]"

# ul. Jaśminowa 14, ul. 3 Maja 5, ulicy Lipowej, ul. gen. Jana Nowaka 4. Without a number, only one word is sure to be
# the street: the next one can be a person
STREET = re.compile(
    rf"""
    {STREET_START}
    (?:{STREET_WORD}) [ ] (?:\d{{1,2}}[ ](?={WORD}))? (?:\w{{1,5}}\.[ ]?){{0,3}}
    {WORD} (?: (?:[ ]{WORD}){{0,2}} [ ]{HOUSE_NUMBER} )?
    """,
    re.VERBOSE,
)

# 43-999 Zielonogaj. Only with a town of at least three letters: "10-150" and "25-310 CD" can be anything
POSTCODE = re.compile(rf"{POSTCODE_START} \d{{2}}-\d{{3}} [ ] (?=\w{{3}}){TOWN} {POSTCODE_END}", re.VERBOSE)
