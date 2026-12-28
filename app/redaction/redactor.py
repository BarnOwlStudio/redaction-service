from app.redaction.pii_match import PiiMatch
from app.redaction.redaction_result import RedactionResult
from app.redaction.detectors.regex_detector import find_emails_and_phones
from app.redaction.detectors.name_detector import detect_language, find_names

def redact(texts: list[str]) -> RedactionResult:
    """Takes unredacted texts and returns them redacted, together with the mapping to restore them.
    Example: ["Call 07700 900412."] -> texts=["Call [PHONE_1]."], mapping={"[PHONE_1]": "07700 900412"}"""

    placeholders = Placeholders()
    redacted = []

    language = detect_language(texts)

    for text in texts:

        # Finds emails and phone numbers, returns their position.
        contacts = merge_overlaps(find_emails_and_phones(text))

        # Finds names, people and businesses, returns their position.
        names = find_names(text, language)

        # A name can contain an email or phone number by mistake: cut it out, so it keeps its own type.
        names = cut_out_contacts(text, names, contacts)

        # Merges all overlaps in the matches, if there are any, and sorts them by position.
        matches = merge_overlaps(contacts + names)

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

def cut_out_contacts(text: str, names: list[PiiMatch], contacts: list[PiiMatch]) -> list[PiiMatch]:
    """The names without the emails and phone numbers inside them. A caller may put names back but not emails, so an
    email must never be part of a name. Names without a contact in them stay exactly as they are."""
    result = []

    for name in names:
        pieces = subtract(name, contacts)

        if pieces == [name]:
            result.append(name)
            continue

        for piece in pieces:
            trimmed = trim(text, piece)
            if trimmed is not None:
                result.append(trimmed)

    return result

def subtract(name: PiiMatch, contacts: list[PiiMatch]) -> list[PiiMatch]:
    """The parts of a name that are not an email or phone number: "Gary gary@example.com Mason" gives "Gary " and
    " Mason". The contacts must be sorted and must not overlap each other (merge_overlaps does both)."""
    pieces = []
    start = name.start

    for contact in contacts:
        # No overlap with what is left of the name
        if contact.end <= start or contact.start >= name.end:
            continue

        # The part of the name before this contact
        if contact.start > start:
            pieces.append(PiiMatch(name.type, start, contact.start))

        start = contact.end

    # The part after the last contact
    if start < name.end:
        pieces.append(PiiMatch(name.type, start, name.end))

    return pieces

def trim(text: str, match: PiiMatch) -> PiiMatch | None:
    """Cuts everything that is not a letter or digit off both ends: "Gary " and "Gary" must get the same placeholder.
    Returns None if nothing is left. Only for a piece of a name that was cut around an email or phone number: a whole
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
    Create a new one for every request, so personal data never ends up in another mapping."""

    def __init__(self):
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
        self.counts[type] = number

        placeholder = f"[{type}_{number}]"
        self.by_text[text] = placeholder
        return placeholder