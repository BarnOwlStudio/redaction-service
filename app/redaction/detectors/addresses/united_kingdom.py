import re

from app.redaction.detectors.addresses.shared import HOUSE_NUMBER, POSTCODE_END, POSTCODE_START, STREET_START, WORD

# Streets in other English-speaking countries often look the same, so those are found too. Their postcodes are not.

STREET_WORD = "Street|Road|Lane|Avenue|Close|Crescent"

# Only after a house number, because these are ordinary words too: "Harry Hill", "Google Drive"
STREET_OR_WORD = (f"{STREET_WORD}|Drive|Court|Way|Place|Gardens|Terrace|Grove|Hill|Row|Square|Mews|Walk|Park"
                  "|Green|View|Rise")

FLAT = r"(?: (?:Flat|Unit|Apartment|Suite)[ ]\d{1,4}[a-zA-Z]? ,?[ ] )?"

# ZZ99 9ZZ. A line can break in the middle. "A29 7PM" is a road and a time
CODE = r"[A-Z]{1,2}\d[A-Z\d]?\s?\d(?!AM|PM)[A-Z]{2}"

STREET = re.compile(
    rf"""
    {STREET_START}
    (?:
        # 14 Jasmine Close, Flat 3, 8 Orchard Court. A line can break before the last word
        {FLAT} {HOUSE_NUMBER} [ ] (?:{WORD}[ ]){{0,3}} {WORD}[ \n] (?:{STREET_OR_WORD})
        # Station Road, Unit 4, Mill Lane
      | {FLAT} (?!(?:The|At|On|In|From|Near|To|And|Of|Off|For|Along)[ ])
        (?:{WORD}[ ])? {WORD}[ \n] (?:{STREET_WORD})
    )
    (?!\w)
    # Everything up to the postcode belongs to it, also on the next lines: 14 Jasmine Close, Leeds, ZZ99 9ZZ
    (?: (?:,?[ \n]{WORD}){{0,6}} ,?[ \n] {CODE} (?!\w) )?
    """,
    re.VERBOSE,
)

POSTCODE = re.compile(rf"{POSTCODE_START} {CODE} {POSTCODE_END}", re.VERBOSE)
