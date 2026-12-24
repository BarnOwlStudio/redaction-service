import spacy

from app.redaction.pii_match import PiiMatch

# The parts of the models we don't need: leaving them out makes them faster
UNUSED = ["parser", "lemmatizer", "attribute_ruler", "tagger", "morphologizer"]

MODELS = {
    "en": spacy.load("en_core_web_lg", exclude=UNUSED),
    "pl": spacy.load("pl_core_news_lg", exclude=UNUSED),
    "nl": spacy.load("nl_core_news_lg", exclude=UNUSED)
}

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

    doc = MODELS.get(language)(text)

    for entity in doc.ents:
        if entity.label_ in TYPES:
            matches.append(PiiMatch(TYPES[entity.label_], entity.start_char, entity.end_char))

    return matches