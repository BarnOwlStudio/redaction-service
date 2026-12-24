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
        contacts = find_emails_and_phones(text)

        # Finds names, people and businesses, returns their position.
        names = find_names(text, language)

        # Merges all overlaps in the matches, if there are any.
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