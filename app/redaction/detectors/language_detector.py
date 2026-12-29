import re
from importlib import import_module

from app.redaction.unsupported_language_error import UnsupportedLanguageError

# The languages we have a model for. With an equal score the first one wins
SUPPORTED = ["en", "pl", "nl"]

# Languages we refuse if they fit better. We only need their common words ("und", "the"): spaCy has those for many
# languages, without a model. Languages with another script are not here, because their letters are enough.
REFUSED = ["ca", "cs", "da", "de", "es", "fi", "fr", "hr", "hu", "id", "it", "lt", "nb", "pt", "ro", "sk", "sl", "sq",
           "sv", "tr", "vi"]

COMMON_WORDS = {
    language: {word.lower() for word in import_module(f"spacy.lang.{language}.stop_words").STOP_WORDS}
    for language in SUPPORTED + REFUSED
}

# A short text has too few common words to be sure ("Electrician", a list of names), so it goes through
ENOUGH_WORDS = 5
# Languages share words ("de", "in", "was"), so the other language has to win clearly
CLEARLY_MORE = 1.5
# One or two words in another script can be a name in an English text
ENOUGH_LETTERS = 10

# A letter is \w without digits and _
WORD = re.compile(r"[^\W\d_]+")
LATIN_LETTER = re.compile(r"[A-Za-z\u00c0-\u024f\u1e00-\u1eff]")


def detect_language(texts: list[str]) -> str:
    """The language that fits best on all texts together: "en", "pl" or "nl".
    Raises an UnsupportedLanguageError if they are clearly in another language."""
    words = [word for text in texts for word in WORD.findall(text.lower())]

    if mostly_another_script("".join(words)):
        raise UnsupportedLanguageError()

    counts = {
        language: sum(word in common for word in words)
        for language, common in COMMON_WORDS.items()
    }

    best = max(SUPPORTED, key=counts.get)
    best_refused = max(counts[language] for language in REFUSED)

    if best_refused >= ENOUGH_WORDS and best_refused > counts[best] * CLEARLY_MORE:
        raise UnsupportedLanguageError()

    return best


def mostly_another_script(letters: str) -> bool:
    """Chinese, Ukrainian, Arabic: more than half of the letters are not the ones we use."""
    others = len(letters) - len(LATIN_LETTER.findall(letters))

    return others >= ENOUGH_LETTERS and others > len(letters) / 2
