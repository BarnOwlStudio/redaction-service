import re
from collections.abc import Iterator

import spacy
from spacy.tokens import Doc

from app.redaction.fair_lock import FairLock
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

# A long text is read in pieces of at most this many characters. The model needs about 3 MB of memory for every 1,000
# characters it reads at once, so without pieces a very long text stops the service. Not much smaller: the model looks
# at the words around a name, and those are missing where we cut. With 5,000 it missed some names, with 20,000 none.
PIECE_SIZE = 20_000

# One group at a time. Every text that is being read needs extra memory: four large ones at once stopped the service.
# It is hardly slower, because the texts would have to share the processor anyway. After each group, the next request
# in the queue gets a turn, so a short text doesn't have to wait for a whole long one.
ONE_AT_A_TIME = FairLock()

# A long row of symbols: "==========" or "__________"
SYMBOL_ROW = re.compile(r"(?:[^\w\s]|_){40,}")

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
    pieces_per_text = [list(pieces(without_symbol_rows(text))) for text in texts]

    # All pieces of all texts in one row, so short texts still go together
    names_per_piece = iter(read([piece for text_pieces in pieces_per_text for piece in text_pieces], language))

    names_per_text = []

    for text_pieces in pieces_per_text:
        names = []
        start = 0  # where the piece starts in its text

        for piece in text_pieces:
            for name in next(names_per_piece):
                names.append(PiiMatch(name.type, start + name.start, start + name.end))
            start += len(piece)

        names_per_text.append(names)

    return names_per_text

def read(texts: list[str], language: str) -> list[list[PiiMatch]]:
    """Lets the model read the texts, and returns the names in each of them."""
    names_per_text = []

    model = MODELS[language]

    for group in groups(texts):

        # spaCy remembers every word it sees until the service stops, also names. The memory zone makes it forget the
        # words of this group at the end. Threads would share a zone, so it only works together with the lock.
        with ONE_AT_A_TIME, model.memory_zone():
            for doc in model.pipe(group):
                names_per_text.append(names_in(doc))

    return names_per_text

def without_symbol_rows(text: str) -> str:
    """The text with spaces instead of long rows of symbols. spaCy needs 9 seconds for 8,000 times "=", and there is
    never a name in them. Equally many, so the positions stay the same."""
    return SYMBOL_ROW.sub(lambda row: " " * len(row.group()), text)

def pieces(text: str) -> Iterator[str]:
    """Cuts a text into pieces of at most PIECE_SIZE characters. Preferably at an empty line, otherwise at the end of a
    line, a sentence or a word: then a name stays whole. Together, the pieces are exactly the text."""
    start = 0

    while len(text) - start > PIECE_SIZE:
        end = start + PIECE_SIZE

        for mark in ["\n\n", "\n", ". ", " "]:
            # The last one in the second half of the piece, so the pieces don't get too small. -1 if there is none
            found = text.rfind(mark, start + PIECE_SIZE // 2, end)
            if found != -1:
                end = found + len(mark)
                break

        yield text[start:end]
        start = end

    yield text[start:]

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