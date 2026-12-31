import pytest

from app.redaction.pii_match import PiiMatch
from app.redaction import redactor
from app.redaction.redactor import Placeholders, find_placeholders, merge_overlaps, redact, subtract, trim


def phone(start: int, end: int) -> PiiMatch:
    return PiiMatch("PHONE", start, end)


def email(start: int, end: int) -> PiiMatch:
    return PiiMatch("EMAIL", start, end)


def person(start: int, end: int) -> PiiMatch:
    return PiiMatch("PERSON", start, end)


@pytest.mark.parametrize(
    "matches, expected",
    [
        pytest.param([], [], id="nothing found"),
        pytest.param([phone(5, 21)], [phone(5, 21)], id="one match"),
        pytest.param([phone(5, 10), phone(20, 25)], [phone(5, 10), phone(20, 25)], id="no overlap"),
        pytest.param([phone(20, 25), phone(5, 10)], [phone(5, 10), phone(20, 25)], id="sorted by position"),
        pytest.param([phone(5, 21), phone(5, 21)], [phone(5, 21)], id="the same match twice"),
        pytest.param([phone(5, 21), phone(9, 12)], [phone(5, 21)], id="one inside the other"),
        pytest.param([phone(5, 15), phone(10, 21)], [phone(5, 21)], id="partly overlapping"),
        pytest.param([phone(0, 5), phone(4, 9), phone(8, 12)], [phone(0, 12)], id="a chain of three"),
        pytest.param([phone(5, 10), email(10, 20)], [phone(5, 10), email(10, 20)], id="touching is not overlapping"),
        pytest.param([phone(0, 9), email(0, 21)], [email(0, 21)], id="the longest one gives the type"),
    ],
)
def test_merge_overlaps(matches, expected):
    assert merge_overlaps(matches) == expected


@pytest.mark.parametrize(
    "contacts, expected",
    [
        pytest.param([], [person(10, 30)], id="no contacts"),
        pytest.param([email(0, 5), phone(40, 50)], [person(10, 30)], id="contacts elsewhere"),
        pytest.param([email(0, 10), phone(30, 40)], [person(10, 30)], id="touching is not overlapping"),
        pytest.param([email(15, 20)], [person(10, 15), person(20, 30)], id="in the middle"),
        pytest.param([email(10, 20)], [person(20, 30)], id="at the start"),
        pytest.param([email(20, 30)], [person(10, 20)], id="at the end"),
        pytest.param([email(5, 20)], [person(20, 30)], id="sticks out before the name"),
        pytest.param([email(20, 40)], [person(10, 20)], id="sticks out after the name"),
        pytest.param([email(12, 15), phone(20, 25)], [person(10, 12), person(15, 20), person(25, 30)], id="two contacts"),
        pytest.param([email(12, 20), phone(20, 25)], [person(10, 12), person(25, 30)], id="two contacts side by side"),
        pytest.param([email(10, 30)], [], id="the name is only the email"),
        pytest.param([email(5, 40)], [], id="the name is inside the email"),
    ],
)
def test_subtract(contacts, expected):
    assert subtract(person(10, 30), contacts) == expected


@pytest.mark.parametrize(
    "piece, expected",
    [
        pytest.param("Gary", "Gary", id="nothing to trim"),
        pytest.param("Gary ", "Gary", id="a space at the end"),
        pytest.param(" Mason", "Mason", id="a space at the start"),
        pytest.param(", Mason (", "Mason", id="punctuation on both sides"),
        pytest.param("Gary <", "Gary", id="an opening bracket of the email"),
        pytest.param(" Anna Nowak-Kowalska\n", "Anna Nowak-Kowalska", id="the inside stays as it is"),
        pytest.param(" Łukasz Żabiński ", "Łukasz Żabiński", id="Polish letters are letters"),
        pytest.param(" Studio 54 ", "Studio 54", id="digits stay"),
        pytest.param("J", "J", id="one letter"),
        pytest.param(" ", None, id="only a space"),
        pytest.param(">, ", None, id="only punctuation"),
        pytest.param("", None, id="empty"),
    ],
)
def test_trim(piece, expected):
    # Punctuation around the piece: trimming must stop at the edges of the match, not at the next letter
    before, after = "Mail: ", " - today"
    text = before + piece + after

    result = trim(text, PiiMatch("PERSON", len(before), len(before) + len(piece)))

    if expected is None:
        assert result is None
    else:
        assert result.type == "PERSON"
        assert text[result.start:result.end] == expected


def test_new_texts_are_numbered_from_one():
    placeholders = Placeholders()

    assert placeholders.get("PHONE", "07700 900412") == "[PHONE_1]"
    assert placeholders.get("PHONE", "01632 960918") == "[PHONE_2]"


def test_the_same_text_gets_the_same_placeholder():
    placeholders = Placeholders()
    first = placeholders.get("PHONE", "07700 900412")
    placeholders.get("PHONE", "01632 960918")

    assert placeholders.get("PHONE", "07700 900412") == first


def test_each_type_has_its_own_numbers():
    placeholders = Placeholders()

    assert placeholders.get("PHONE", "07700 900412") == "[PHONE_1]"
    assert placeholders.get("EMAIL", "kev@example.com") == "[EMAIL_1]"


def test_a_text_inside_another_text_is_still_new():
    placeholders = Placeholders()

    assert placeholders.get("PHONE", "07700 900412") == "[PHONE_1]"
    assert placeholders.get("PHONE", "900412") == "[PHONE_2]"


@pytest.mark.parametrize(
    "text, expected",
    [
        pytest.param("a [PERSON_1] b [PHONE_12]", ["[PERSON_1]", "[PHONE_12]"], id="ours"),
        pytest.param("[PERSOON_1] [OSOBA_1]", ["[PERSOON_1]", "[OSOBA_1]"], id="a word in another language"),
        pytest.param("[SPÓŁKA_1] [GESCHÄFT_1]", ["[SPÓŁKA_1]", "[GESCHÄFT_1]"], id="capitals with accents"),
        # Not in capitals, so it can be a real name: that must still be hidden
        pytest.param("[Kowalski_1] [persoon 1] [PERSON] PERSON_1", [], id="not a placeholder"),
    ],
)
def test_find_placeholders(text, expected):
    assert [text[match.start:match.end] for match in find_placeholders(text)] == expected


@pytest.mark.parametrize(
    "texts, expected, mapping",
    [
        pytest.param(["[PHONE_1] or 07700 900412"], ["[PHONE_1] or [PHONE_2]"],
                     {"[PHONE_2]": "07700 900412"}, id="the number is taken"),
        pytest.param(["07700 900412 or [PHONE_1]"], ["[PHONE_2] or [PHONE_1]"],
                     {"[PHONE_2]": "07700 900412"}, id="taken further on in the text"),
        pytest.param(["Call 07700 900412", "Electrician [PHONE_1]"], ["Call [PHONE_2]", "Electrician [PHONE_1]"],
                     {"[PHONE_2]": "07700 900412"}, id="taken in a later text"),
        pytest.param(["[PHONE_1] [PHONE_2] [PHONE_4] 07700 900412, 01632 960918"],
                     ["[PHONE_1] [PHONE_2] [PHONE_4] [PHONE_3], [PHONE_5]"],
                     {"[PHONE_3]": "07700 900412", "[PHONE_5]": "01632 960918"}, id="several taken, with a gap"),
        pytest.param([" ".join(f"[PHONE_{n}]" for n in range(1, 11)) + " 07700 900412"],
                     [" ".join(f"[PHONE_{n}]" for n in range(1, 12))],
                     {"[PHONE_11]": "07700 900412"}, id="two digits"),
        pytest.param(["[EMAIL_1] or 07700 900412"], ["[EMAIL_1] or [PHONE_1]"],
                     {"[PHONE_1]": "07700 900412"}, id="another type does not count"),
        pytest.param(["[PHONE_1] 07700 900412, 07700 900412"], ["[PHONE_1] [PHONE_2], [PHONE_2]"],
                     {"[PHONE_2]": "07700 900412"}, id="the same text still gets the same placeholder"),
    ],
)
def test_redact_never_reuses_a_placeholder_that_is_already_in_a_text(monkeypatch, texts, expected, mapping):
    # Reusing it would put the wrong name back later
    monkeypatch.setattr(redactor, "find_names", lambda texts, language: [[] for _ in texts])

    result = redact(texts)

    assert result.texts == expected
    assert result.mapping == mapping


@pytest.mark.parametrize(
    "name, expected, mapping",
    [
        pytest.param("PERSON_1", "Mail [PERSON_1] today.", {}, id="inside the brackets"),
        pytest.param("[PERSON_1]", "Mail [PERSON_1] today.", {}, id="the whole placeholder"),
        pytest.param("[PERSON_1] Mason", "Mail [PERSON_1] [PERSON_2] today.", {"[PERSON_2]": "Mason"},
                     id="a name around it"),
    ],
)
def test_redact_leaves_a_placeholder_alone_when_the_model_calls_it_a_name(monkeypatch, name, expected, mapping):
    text = "Mail [PERSON_1] Mason today." if "Mason" in name else "Mail [PERSON_1] today."
    start = text.index(name)
    monkeypatch.setattr(redactor, "find_names", lambda texts, language: [[person(start, start + len(name))]])

    result = redact([text])

    assert result.texts == [expected]
    assert result.mapping == mapping


@pytest.mark.parametrize(
    "text, expected, mapping",
    [
        ("[PERSON_1] 202-555-0143", "[PERSON_1] [PHONE_1]", {"[PHONE_1]": "202-555-0143"}),
        ("[PERSON_3]: 612 345 678", "[PERSON_3]: [PHONE_1]", {"[PHONE_1]": "612 345 678"}),
        ("[PERSON_1]07700 900412", "[PERSON_1][PHONE_1]", {"[PHONE_1]": "07700 900412"}),
        ("[ORDER_600700800] is ready", "[ORDER_600700800] is ready", {}),
    ],
)
def test_redact_keeps_a_placeholder_whole_next_to_a_phone_number(text, expected, mapping):
    result = redact([text])

    assert result.texts == [expected]
    assert result.mapping == mapping


def the_model_finds(monkeypatch, *names: tuple[str, str]):
    """The model only finds a (type, name) at the start of a text, and misses it everywhere else."""
    def find(texts, language):
        return [[PiiMatch(type, 0, len(name)) for type, name in names if text.startswith(name)] for text in texts]

    monkeypatch.setattr(redactor, "find_names", find)


def test_redact_hides_a_name_everywhere_once_it_is_found(monkeypatch):
    the_model_finds(monkeypatch, ("PERSON", "Gary Mason"))

    result = redact(["Gary Mason called. Mason will pay, says Gary Mason."])

    assert result.texts == ["[PERSON_1] called. [PERSON_2] will pay, says [PERSON_1]."]
    assert result.mapping == {"[PERSON_1]": "Gary Mason", "[PERSON_2]": "Mason"}


def test_redact_hides_a_name_in_the_other_texts_too(monkeypatch):
    # Also in the texts before the one it was found in
    the_model_finds(monkeypatch, ("PERSON", "Gary Mason"))

    result = redact(["Ask Mason", "Gary Mason called.", "Electrician for Mason"])

    assert result.texts == ["Ask [PERSON_1]", "[PERSON_2] called.", "Electrician for [PERSON_1]"]


def test_redact_keeps_the_type_of_a_repeated_name(monkeypatch):
    # Also in a text before the one it was found in: that one gets its placeholder first
    the_model_finds(monkeypatch, ("COMPANY", "Juniper Interiors"))

    result = redact(["Ask Juniper Interiors.", "Juniper Interiors called."])

    assert result.texts == ["Ask [COMPANY_1].", "[COMPANY_1] called."]


def test_redact_keeps_one_placeholder_for_a_name_that_is_found_with_two_types(monkeypatch):
    # Two placeholders would look like two different names. The first type that was found counts, also in a text before it.
    monkeypatch.setattr(redactor, "find_names", lambda texts, language: [
        [], [PiiMatch("PERSON", 0, 5)], [PiiMatch("COMPANY", 0, 5)]
    ])

    result = redact(["Ask Mason.", "Mason called.", "Mason sent a bill."])

    assert result.texts == ["Ask [PERSON_1].", "[PERSON_1] called.", "[PERSON_1] sent a bill."]
    assert result.mapping == {"[PERSON_1]": "Mason"}


def test_redact_leaves_titles_readable_when_the_model_calls_one_a_name(monkeypatch):
    the_model_finds(monkeypatch, ("PERSON", "Mrs."), ("PERSON", "Green"))

    result = redact(["Mrs.", "Green called.", "The letter is for Mrs. Green and Mrs. Brown."])

    # Only hidden where the model found it, not in the last text
    assert result.texts == ["[PERSON_1]", "[PERSON_2] called.", "The letter is for Mrs. [PERSON_2] and Mrs. Brown."]


def test_redact_keeps_a_repeated_name_out_of_emails_and_placeholders(monkeypatch):
    the_model_finds(monkeypatch, ("PERSON", "Mason"), ("PERSON", "PERSON"))

    result = redact(["Mason: Mason@example.com", "PERSON is not [PERSON_1]"])

    assert result.texts == ["[PERSON_2]: [EMAIL_1]", "[PERSON_3] is not [PERSON_1]"]
    assert result.mapping["[EMAIL_1]"] == "Mason@example.com"


def test_redact_does_not_search_for_the_email_that_was_in_a_name(monkeypatch):
    # Only what is left of the name after cutting out the email
    the_model_finds(monkeypatch, ("COMPANY", "Juniper info@example.com"))

    result = redact(["Juniper info@example.com", "Ask Juniper"])

    assert result.texts == ["[COMPANY_1] [EMAIL_1]", "Ask [COMPANY_1]"]


def test_redact_keeps_an_email_out_of_a_repeated_name_that_runs_into_it(monkeypatch):
    # "Gary Mason" is found in "Gary Mason@example.com" too, and must not swallow the start of the email
    the_model_finds(monkeypatch, ("PERSON", "Gary Mason"))

    result = redact(["Gary Mason called", "Mail Gary Mason@example.com"])

    assert result.texts == ["[PERSON_1] called", "Mail [PERSON_2] [EMAIL_1]"]
    assert result.mapping["[EMAIL_1]"] == "Mason@example.com"


def test_redact_still_hides_a_short_name_where_the_model_finds_it(monkeypatch):
    # Too short to search for everywhere, but the model's own hits always count
    the_model_finds(monkeypatch, ("PERSON", "Jo"))

    result = redact(["Jo called. Ask Jo."])

    assert result.texts == ["[PERSON_1] called. Ask Jo."]


def test_redact_gives_a_longer_name_priority_over_a_part(monkeypatch):
    the_model_finds(monkeypatch, ("PERSON", "Gary Mason"), ("COMPANY", "Mason Builders"))

    result = redact(["Gary Mason", "Mason Builders", "Call Mason Builders or Mason"])

    assert result.texts == ["[PERSON_1]", "[COMPANY_1]", "Call [COMPANY_1] or [PERSON_2]"]


def test_redact_replaces_the_matches_and_keeps_the_rest():
    result = redact(["Call the builder on 07700 900412 or kev@example.com, before 15.10.2026."])

    assert result.texts == ["Call the builder on [PHONE_1] or [EMAIL_1], before 15.10.2026."]
    assert result.mapping == {"[PHONE_1]": "07700 900412", "[EMAIL_1]": "kev@example.com"}


@pytest.mark.parametrize(
    "name, expected, mapping",
    [
        pytest.param("Gary gary@example.com Mason", "Mail [PERSON_1] [EMAIL_1] [PERSON_2] today.",
                     {"[PERSON_1]": "Gary", "[EMAIL_1]": "gary@example.com", "[PERSON_2]": "Mason"}, id="in the middle"),
        pytest.param("Gary <gary@example.com>", "Mail [PERSON_1] <[EMAIL_1]> today.",
                     {"[PERSON_1]": "Gary", "[EMAIL_1]": "gary@example.com"}, id="in brackets"),
        pytest.param("gary@example.com", "Mail [EMAIL_1] today.",
                     {"[EMAIL_1]": "gary@example.com"}, id="only an email"),
        pytest.param("Gary, 07700 900412", "Mail [PERSON_1], [PHONE_1] today.",
                     {"[PERSON_1]": "Gary", "[PHONE_1]": "07700 900412"}, id="a phone number"),
        # The detector reports emails before phone numbers, so these come in the wrong order
        pytest.param("Gary 07700 900412 gary@example.com", "Mail [PERSON_1] [PHONE_1] [EMAIL_1] today.",
                     {"[PERSON_1]": "Gary", "[PHONE_1]": "07700 900412", "[EMAIL_1]": "gary@example.com"},
                     id="a phone number before an email"),
        # Not cut, so not trimmed: the last dot belongs to the name
        pytest.param("Budimex Sp. z o.o.", "Mail [PERSON_1] today.",
                     {"[PERSON_1]": "Budimex Sp. z o.o."}, id="no contact in the name"),
    ],
)
def test_redact_keeps_contacts_out_of_names(monkeypatch, name, expected, mapping):
    # The caller may put names back but not emails, so an email may never end up inside a PERSON.
    # The language model is replaced: these are the mistakes it can make, not the ones it makes on this text.
    text = f"Mail {name} today."
    monkeypatch.setattr(redactor, "find_names", lambda texts, language: [[person(5, 5 + len(name))]])

    result = redact([text])

    assert result.texts == [expected]
    assert result.mapping == mapping


def test_redact_shares_placeholders_between_texts():
    result = redact(["Call 07700 900412.", "Call 01632 960918 or 07700 900412."])

    assert result.texts == ["Call [PHONE_1].", "Call [PHONE_2] or [PHONE_1]."]
    assert result.mapping == {"[PHONE_1]": "07700 900412", "[PHONE_2]": "01632 960918"}


def test_redact_gives_accents_their_normal_form(monkeypatch):
    # é can be one character, or an e and a separate accent. They look the same, but the models only know the first one
    the_model_finds(monkeypatch, ("PERSON", "René"))

    result = redact(["René called about the cafe\u0301 of 45 m²", "Ask Rene\u0301, rene\u0301@example.com"])

    assert result.texts == ["[PERSON_1] called about the café of 45 m²", "Ask [PERSON_1], [EMAIL_1]"]
    assert result.mapping == {"[PERSON_1]": "René", "[EMAIL_1]": "rené@example.com"}


def test_redact_replaces_half_an_emoji():
    # Half an emoji, from a text that was cut off, can't be read by spaCy and can't be sent back
    result = redact(["Call 07700 900412 \ud83d", "\ude00 it was fine", "A whole one: \U0001f600"])

    assert result.texts == ["Call [PHONE_1] \ufffd", "\ufffd it was fine", "A whole one: \U0001f600"]
    assert result.mapping == {"[PHONE_1]": "07700 900412"}


def test_redact_starts_over_for_every_request():
    redact(["Call 07700 900412."])

    result = redact(["Call 01632 960918."])

    assert result.texts == ["Call [PHONE_1]."]
    assert result.mapping == {"[PHONE_1]": "01632 960918"}


@pytest.mark.parametrize("texts", [[], [""], ["Nothing to hide here.", "Electrician"]])
def test_redact_leaves_texts_without_matches_alone(texts):
    result = redact(texts)

    assert result.texts == texts
    assert result.mapping == {}


def test_the_mapping_brings_the_original_back():
    original = "builder: 07700 900412\noffice: +48 601 234 567, anna@example.com\n\nZażółć gęślą jaźń."
    result = redact([original])
    [redacted] = result.texts

    for placeholder, text in result.mapping.items():
        redacted = redacted.replace(placeholder, text)

    assert len(result.mapping) == 3
    assert redacted == original
