from collections.abc import Iterator
from threading import Lock

import spacy
from spacy.tokens import Doc

from app.redaction.pii_match import PiiMatch

# The parts of the models we don't need: leaving them out makes them faster
UNUSED = ["parser", "lemmatizer", "attribute_ruler", "tagger", "morphologizer"]

MODELS = {
    "en": spacy.load("en_core_web_lg", exclude=UNUSED),
    "pl": spacy.load("pl_core_news_lg", exclude=UNUSED),
    "nl": spacy.load("nl_core_news_lg", exclude=UNUSED)
}

# Short texts are read together, up to this many characters. Starting the model for every text apart is three times as
# slow. Larger groups are hardly faster, but they need more memory.
GROUP_SIZE = 5_000

# One group at a time. Every text that is being read needs extra memory: four large ones at once stopped the service.
# It is hardly slower, because the texts would have to share the processor anyway.
ONE_AT_A_TIME = Lock()

TYPES = {
    "PERSON": "PERSON",
    "persName": "PERSON",
    "ORG": "COMPANY",
    "orgName": "COMPANY",
    "GPE": "ADDRESS",
    "LOC": "ADDRESS",
    "FAC": "ADDRESS",
    "placeName": "ADDRESS",
    "geogName": "ADDRESS"
}

def find_names(texts: list[str], language: str) -> list[list[PiiMatch]]:
    """The names in each text. The first list belongs to the first text, and so on."""
    names_per_text = []

    model = MODELS[language]

    for group in groups(texts):

        # spaCy remembers every word it sees until the service stops, also names. The memory zone makes it forget the
        # words of this group at the end. Threads would share a zone, so it only works together with the lock.
        with ONE_AT_A_TIME, model.memory_zone():
            for doc in model.pipe(group):
                names_per_text.append(names_in(doc))

    return names_per_text

def groups(texts: list[str]) -> Iterator[list[str]]:
    """Splits the texts into groups of at most GROUP_SIZE characters, in the same order. A longer text gets a group of
    its own."""
    group = []
    size = 0

    for text in texts:
        if group and size + len(text) > GROUP_SIZE:
            yield group  # hands out this group, and goes on here when the next one is asked for
            group = []
            size = 0

        group.append(text)
        size += len(text)

    if group:
        yield group

def names_in(doc: Doc) -> list[PiiMatch]:
    """What spaCy found in one text, as our own matches."""
    matches = []

    for entity in doc.ents:
        if entity.label_ in TYPES:
            # The models sometimes include the line break after a name, never the one before it
            end = entity.start_char + len(entity.text.rstrip())
            matches.append(PiiMatch(TYPES[entity.label_], entity.start_char, end))

    return matches