from threading import Lock

import spacy

from app.redaction.pii_match import PiiMatch

# The parts of the models we don't need: leaving them out makes them faster
UNUSED = ["parser", "lemmatizer", "attribute_ruler", "tagger", "morphologizer"]

MODELS = {
    "en": spacy.load("en_core_web_lg", exclude=UNUSED),
    "pl": spacy.load("pl_core_news_lg", exclude=UNUSED),
    "nl": spacy.load("nl_core_news_lg", exclude=UNUSED)
}

# One text at a time. Every text that is being read needs extra memory: four large ones at once stopped the service.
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

def detect_language(texts: list[str]) -> str:
    counts = {
        "en": 0,
        "pl": 0,
        "nl": 0
    }

    for text in texts:
        for word in str.lower(text).split():
            for language in MODELS.keys():
                if word in MODELS[language].Defaults.stop_words:
                    counts[language] += 1


    return max(counts, key=counts.get)


def find_names(text: str, language: str) -> list[PiiMatch]:
    matches = []

    model = MODELS[language]

    # spaCy remembers every word it sees until the service stops, also names. The memory zone makes it forget the words
    # of this text at the end. Threads would share a zone, so it only works together with the lock.
    with ONE_AT_A_TIME, model.memory_zone():
        doc = model(text)

        for entity in doc.ents:
            if entity.label_ in TYPES:
                # The models sometimes include the line break after a name, never the one before it
                end = entity.start_char + len(entity.text.rstrip())
                matches.append(PiiMatch(TYPES[entity.label_], entity.start_char, end))

    return matches