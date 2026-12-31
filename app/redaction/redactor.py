import re
import unicodedata

from app.redaction.pii_match import PiiMatch
from app.redaction.redaction_result import RedactionResult
from app.redaction.detectors.address_detector import find_addresses, whole_addresses
from app.redaction.detectors.regex_detector import find_emails_and_phones
from app.redaction.detectors.language_detector import detect_language
from app.redaction.detectors.name_detector import find_names
from app.redaction.detectors.repeat_detector import find_repeats, search_terms

# Every capital letter in Latin, Greek and Cyrillic, also with accents (Ó, Ł)
CAPITALS = "".join(filter(str.isupper, map(chr, range(0x530))))

# What placeholders look like: [PERSON_1]. Any word in capitals counts, so it does not depend on the language
PLACEHOLDER = re.compile(rf"\[[{CAPITALS}]+_\d+]")

# Many emoji are stored in two halves. A program that cuts a text off can leave one half behind: that is not a valid
# character, so spaCy can't read it, and it can't be sent back.
HALF_CHARACTER = re.compile("[\ud800-\udfff]")

def redact(texts: list[str]) -> RedactionResult:
    """Takes unredacted texts and returns them redacted, together with the mapping to restore them.
    Example: ["Call 07700 900412."] -> texts=["Call [PHONE_1]."], mapping={"[PHONE_1]": "07700 900412"}
    Raises an UnsupportedLanguageError if the texts are clearly not in English, Polish or Dutch."""

    # First make every text readable for the models. All positions below are positions in these texts.
    texts = [readable(text) for text in texts]

    # A text can already contain placeholders, if someone redacted it before. Look in all texts before handing out the
    # first one: they share one mapping, so a [PERSON_1] in the last text counts for the first text too.
    taken = set()
    for text in texts:
        taken.update(PLACEHOLDER.findall(text))

    language = detect_language(texts)

    # First round: find everything in all texts, before anything is replaced.
    contacts_per_text = []
    names_per_text = []
    terms = {}

    # Finds people, businesses and places, for all texts together: that is much faster if there are many.
    for text, found_names in zip(texts, find_names(texts, language)):

        # Finds emails and phone numbers, returns their position. The same number can be in it more than once: that is
        # merged below, together with the names.
        contacts = find_emails_and_phones(without_placeholders(text))

        # Adds the addresses, and keeps emails and phone numbers out of the names.
        names = cut_out(text, find_addresses(text) + found_names, protected(text, contacts))

        contacts_per_text.append(contacts)
        names_per_text.append(names)

        # The model can find a name in one sentence and miss it in the next: remember what to search for.
        for name in names:
            for term in search_terms(name.type, text[name.start:name.end], language):
                terms.setdefault(term, name.type)

    # Second round: search all texts for the names that were found in any of them, and replace.
    placeholders = Placeholders(taken)
    redacted = []

    for text, contacts, names in zip(texts, contacts_per_text, names_per_text):

        repeats = cut_out(text, find_repeats(text, terms), protected(text, contacts))

        # Merges all overlaps in the matches, if there are any, and sorts them by position.
        matches = merge_overlaps(contacts + names + repeats)
        matches = whole_addresses(text, matches)

        new_text = ""
        position = 0

        for match in matches:
            new_text += text[position:match.start]
            original = text[match.start:match.end]
            new_text += placeholders.get(match.type, original)

            position = match.end

        new_text += text[position:]

        redacted.append(new_text)

    mapping = {}
    for original, placeholder in placeholders.by_text.items():
        mapping[placeholder] = original

    return RedactionResult(redacted, mapping)

def readable(text: str) -> str:
    """Half an emoji becomes the usual sign for a broken character. Accents get their normal form (NFC): é can be stored
    as one character, or as an e and a separate accent. They look the same, but the models only know the first one."""
    return unicodedata.normalize("NFC", HALF_CHARACTER.sub("\ufffd", text))

def merge_overlaps(matches: list[PiiMatch]) -> list[PiiMatch]:
    """Turns matches that overlap into one, so no part of the text is replaced twice."""
    merged = []

    # Earliest start first; with the same start, the longest first
    for match in sorted(matches, key=lambda m: (m.start, -m.end)):

        # merged[-1] is the last one we kept. Starting before it ends means they overlap
        if merged and match.start < merged[-1].end:
            last = merged[-1]
            # match can lie inside last, so keep the end that reaches furthest
            merged[-1] = PiiMatch(last.type, last.start, max(last.end, match.end))
        else:
            merged.append(match)

    return merged

def protected(text: str, contacts: list[PiiMatch]) -> list[PiiMatch]:
    """What must never be part of a name. An email or phone number, so it keeps its own type. And a placeholder that
    was already in the text: it hides something already, so it stays as it is."""
    return merge_overlaps(contacts + find_placeholders(text))

def find_placeholders(text: str) -> list[PiiMatch]:
    """Where the placeholders are that were already in the text."""
    return [PiiMatch("PLACEHOLDER", found.start(), found.end()) for found in PLACEHOLDER.finditer(text)]

def without_placeholders(text: str) -> str:
    """The text with line breaks instead of its placeholders. Otherwise the 1 of "[PERSON_1] 202-555-0143" is taken for
    a part of the phone number. Equally many, so the positions stay the same."""
    return PLACEHOLDER.sub(lambda found: "\n" * len(found.group()), text)

def cut_out(text: str, names: list[PiiMatch], others: list[PiiMatch]) -> list[PiiMatch]:
    """The names without the other matches inside them. A caller may put names back but not emails, so an email must
    never be part of a name. Names without another match in them stay exactly as they are."""
    result = []

    for name in names:
        pieces = subtract(name, others)

        if pieces == [name]:
            result.append(name)
            continue

        for piece in pieces:
            trimmed = trim(text, piece)
            if trimmed is not None:
                result.append(trimmed)

    return result

def subtract(name: PiiMatch, others: list[PiiMatch]) -> list[PiiMatch]:
    """The parts of a name that are not in another match: "Gary gary@example.com Mason" gives "Gary " and
    " Mason". The others must be sorted and must not overlap each other (merge_overlaps does both)."""
    pieces = []
    start = name.start

    for other in others:
        # No overlap with what is left of the name
        if other.end <= start or other.start >= name.end:
            continue

        # The part of the name before this match
        if other.start > start:
            pieces.append(PiiMatch(name.type, start, other.start))

        start = other.end

    # The part after the last match
    if start < name.end:
        pieces.append(PiiMatch(name.type, start, name.end))

    return pieces

def trim(text: str, match: PiiMatch) -> PiiMatch | None:
    """Cuts everything that is not a letter or digit off both ends: "Gary " and "Gary" must get the same placeholder.
    Returns None if nothing is left. Only for a piece of a name that was cut around another match: a whole
    name can end in a dot that belongs to it (Sp. z o.o.)."""
    start, end = match.start, match.end

    while start < end and not text[start].isalnum():
        start += 1

    while end > start and not text[end - 1].isalnum():
        end -= 1

    if start == end:
        return None

    return PiiMatch(match.type, start, end)

class Placeholders:
    """A dictionary plus a counter: remembers which text got which placeholder.
    A known text gets the same placeholder again, a new text gets the next number of its type.
    Create a new one for every request, so personal data never ends up in another mapping.
    Placeholders in taken are skipped: they were already in the texts, and stand for something we don't know."""

    def __init__(self, taken: set[str] | None = None):
        self.taken = taken or set()
        self.by_text = {}  # dictionary holding all texts and their placeholders {"person@email.com": "[EMAIL_1]"}
        self.counts = {}   # dictionary holding all types and how many placeholders they have so far {"EMAIL": 1}

    def get(self, type: str, text: str) -> str:
        # Seen this text before: give back the placeholder it already has
        if text in self.by_text:
            return self.by_text[text]

        # New text: take the next number for this type.
        # .get(type, 0) means: give me the value for this key, or 0 if the key isn't there (Java's getOrDefault)
        # I didn't use counts[type] because this will throw an exception when counts is empty (first round)
        number = self.counts.get(type, 0) + 1
        while f"[{type}_{number}]" in self.taken:
            number += 1
        self.counts[type] = number

        placeholder = f"[{type}_{number}]"
        self.by_text[text] = placeholder
        return placeholder