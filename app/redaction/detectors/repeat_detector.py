import re

from app.redaction.detectors.address_detector import street_and_town
from app.redaction.detectors.name_detector import MODELS
from app.redaction.pii_match import PiiMatch

# Shorter than this gives too many wrong hits ("Jo", "B")
SHORTEST = 3

# The models often include the title in the name ("Mrs Whitfield"). Searching for it would hide every "Mrs"
TITLES = {
    "mrs", "miss", "sir", "madam", "doctor", "prof", "professor",
    "pan", "pani", "pana", "panu", "panem", "panią", "państwo", "państwa", "inż", "mgr", "doktor", "profesor",
    "dhr", "heer", "meneer", "mijnheer", "mevr", "mevrouw", "drs", "ing"
}

def search_terms(type: str, name: str, language: str) -> list[str]:
    """What to search for once a name is found. People are often called by one name, so for a person every part counts:
    "Gary Mason" gives "Gary Mason", "Gary" and "Mason". Companies and places only count as a whole: from
    "Juniper Interiors", hiding every "Interiors" goes too far. From an address with a number, also the
    street and the town count: "Kerkstraat 5" gives "Kerkstraat"."""
    terms = []

    if any(letter.isupper() for letter in name):
        terms.append(name)
        # "Gary Mason's" and "Juniper Interiors'" are the same name without the ending
        terms.append(re.sub(r"['’]s?$", "", name))

    if type == "ADDRESS":
        terms.extend(street_and_town(name))

    if type == "PERSON":
        for word in name.split():
            part = re.sub(r"['’]s$", "", word).strip(".,;:()\"'’")

            # "van" in "Jan van Dijk" is not a name on its own
            if part[:1].isupper():
                terms.append(part)

    # A name can also be a common word (Will, The): hiding that everywhere makes the text unreadable
    skip = TITLES | MODELS[language].Defaults.stop_words

    def worth_searching(term: str) -> bool:
        # Without the dot at the end: "Mrs." is a title too
        bare = term.rstrip(".")
        return len(bare) >= SHORTEST and bare.lower() not in skip

    terms = [term for term in terms if worth_searching(term)]

    # A name of one word is in the list twice. A dictionary keeps every key once, in order
    return list(dict.fromkeys(terms))

def find_repeats(text: str, terms: dict[str, str]) -> list[PiiMatch]:
    """Every place where a term is in the text, as a whole word and with the same capitals.
    The terms are a dictionary with their type: {"Mason": "PERSON"}. The matches can overlap."""
    matches = []

    for term, type in terms.items():
        words = [re.escape(word) for word in term.split()]

        # Quick check first: most terms are not in most texts
        if term.split()[0] not in text:
            continue

        # \s+ because a line can break in the middle of a name. [^\W_] is a letter or digit: there can't be one around
        # the name. An underscore is fine (_Mason_, offer_Mason.pdf), but \w counts it as a letter.
        pattern = r"(?<![^\W_])" + r"\s+".join(words) + r"(?![^\W_])"

        for found in re.finditer(pattern, text):
            matches.append(PiiMatch(type, found.start(), found.end()))

    return matches
