import threading
import time

import pytest

from app.redaction.detectors import name_detector
from app.redaction.detectors.name_detector import GROUP_SIZE, MODELS, find_names, groups
from app.redaction import redactor
from app.redaction.redactor import redact

ENGLISH = "Gary Mason from Juniper Interiors visited the house in Manchester on Monday."
POLISH = "Tomasz Kowalski z firmy Budimex spotkał się z klientem w Krakowie w poniedziałek."
DUTCH = "Jan de Vries woont in Utrecht en werkt sinds maandag voor Philips."


def found(text: str, language: str) -> list[tuple[str, str]]:
    """What was found, as (type, the words themselves): easier to read than positions."""
    [matches] = find_names([text], language)
    return [(match.type, text[match.start:match.end]) for match in matches]


@pytest.mark.parametrize(
    "text, language, expected",
    [
        pytest.param(ENGLISH, "en", ("PERSON", "Gary Mason"), id="English person"),
        pytest.param(ENGLISH, "en", ("COMPANY", "Juniper Interiors"), id="English company"),
        pytest.param(ENGLISH, "en", ("ADDRESS", "Manchester"), id="English place"),
        pytest.param(POLISH, "pl", ("PERSON", "Tomasz Kowalski"), id="Polish person"),
        pytest.param(POLISH, "pl", ("COMPANY", "Budimex"), id="Polish company"),
        pytest.param(POLISH, "pl", ("ADDRESS", "Krakowie"), id="Polish place"),
        pytest.param(DUTCH, "nl", ("PERSON", "Jan de Vries"), id="Dutch person"),
        pytest.param(DUTCH, "nl", ("COMPANY", "Philips"), id="Dutch company"),
        pytest.param(DUTCH, "nl", ("ADDRESS", "Utrecht"), id="Dutch place"),
    ],
)
def test_find_names(text, language, expected):
    assert expected in found(text, language)


def test_dates_and_amounts_are_not_names():
    # spaCy marks these too (DATE, MONEY), but whoever reads the redacted text needs them
    assert found("The kitchen costs 500 dollars and must be ready on 15 October 2026.", "en") == []


@pytest.mark.parametrize("language", ["en", "pl", "nl"])
def test_an_empty_text_has_no_names(language):
    assert find_names([""], language) == [[]]


@pytest.mark.parametrize(
    "texts, expected",
    [
        pytest.param([], [], id="no texts"),
        pytest.param(["one"], [["one"]], id="one text"),
        pytest.param(["one", "two"], [["one", "two"]], id="they fit exactly"),
        pytest.param(["one", "two", "3"], [["one", "two"], ["3"]], id="one character too many"),
        pytest.param(["one", "", "two", ""], [["one", "", "two", ""]], id="empty texts keep their place"),
        pytest.param(["far too long", "a", "b"], [["far too long"], ["a", "b"]], id="a long text first"),
        pytest.param(["a", "far too long", "b"], [["a"], ["far too long"], ["b"]], id="a long text in the middle"),
        pytest.param(["far too long", "even longer than that"], [["far too long"], ["even longer than that"]],
                     id="two long texts"),
    ],
)
def test_groups(monkeypatch, texts, expected):
    monkeypatch.setattr(name_detector, "GROUP_SIZE", 6)

    assert list(groups(texts)) == expected


@pytest.mark.parametrize("language, sentence", [("en", ENGLISH), ("pl", POLISH), ("nl", DUTCH)])
def test_a_group_gives_the_same_names_as_one_text_at_a_time(language, sentence):
    long = (sentence + " ") * (GROUP_SIZE // len(sentence) + 1)
    texts = ["", sentence, "Notes", long, sentence.split()[0], "\n" + sentence, ""] + [sentence[i:] for i in range(60)]

    one_at_a_time = [find_names([text], language)[0] for text in texts]

    assert find_names(texts, language) == one_at_a_time


def test_many_short_texts_start_the_model_once(monkeypatch):
    # Starting it for every text made 1,000 short texts three times as slow
    started = []
    model = MODELS["en"]

    class CountingModel:
        memory_zone = model.memory_zone

        def pipe(self, texts):
            started.append(len(texts))
            return model.pipe(texts)

    monkeypatch.setitem(name_detector.MODELS, "en", CountingModel())

    find_names(["Gary Mason called."] * 100, "en")

    assert started == [100]


def test_no_words_of_a_text_stay_in_memory():
    text = "Please call Zbyrandolph Quixwell at zq.unique77@example.com or 01632 960918."

    assert ("PERSON", "Zbyrandolph Quixwell") in found(text, "en")

    # spaCy remembers every word it sees, until the service stops
    for word in ["Zbyrandolph", "Quixwell", "zq.unique77@example.com", "960918"]:
        assert word not in MODELS["en"].vocab.strings


def test_a_text_that_fails_does_not_break_the_next_one():
    with pytest.raises(ValueError):
        find_names(["Gary Mason called.", "a " * 500_001], "en")

    assert found("Gary Mason called.", "en") == [("PERSON", "Gary Mason")]


def test_the_models_read_one_group_at_a_time(monkeypatch):
    # Several large texts at once need so much memory that the service stops
    busy = []
    most_at_once = []
    model = MODELS["en"]

    class SlowModel:
        memory_zone = model.memory_zone

        def pipe(self, texts):
            busy.append(texts)
            most_at_once.append(len(busy))
            time.sleep(0.05)
            busy.pop()
            return [model.make_doc(text) for text in texts]

    monkeypatch.setitem(name_detector.MODELS, "en", SlowModel())
    threads = [threading.Thread(target=find_names, args=(["Gary Mason called."], "en")) for _ in range(5)]

    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert most_at_once == [1, 1, 1, 1, 1]


def test_a_name_does_not_include_the_line_break_after_it():
    assert found("Philips\r\nJan de Vries\r\n", "nl") == [("COMPANY", "Philips"), ("PERSON", "Jan de Vries")]


def test_positions_are_right_on_a_later_line():
    text = "Notes\n\n" + ENGLISH

    assert ("PERSON", "Gary Mason") in found(text, "en")


def test_redact_hides_names_next_to_emails_and_phone_numbers():
    result = redact([ENGLISH + " Call him on 07700 900412."])

    assert result.texts == [
        "[PERSON_1] from [COMPANY_1] visited the house in [ADDRESS_1] on Monday. Call him on [PHONE_1]."
    ]
    assert result.mapping["[PERSON_1]"] == "Gary Mason"


@pytest.mark.parametrize(
    "text, expected",
    [
        pytest.param("[PERSON_1] met Gary Mason on Monday.", "[PERSON_1] met [PERSON_2] on Monday.", id="English"),
        pytest.param("Klient [PERSON_1] chce nową kuchnię. Tomasz Kowalski zadzwoni w poniedziałek.",
                     "Klient [PERSON_1] chce nową kuchnię. [PERSON_2] zadzwoni w poniedziałek.", id="Polish"),
        # The Dutch model calls PERSON_1 itself a place
        pytest.param("De klant [PERSON_1] van [COMPANY_1] wil een nieuwe keuken. Jan de Vries belt [PERSON_1] maandag.",
                     "De klant [PERSON_1] van [COMPANY_1] wil een nieuwe keuken. [PERSON_2] belt [PERSON_1] maandag.",
                     id="Dutch"),
    ],
)
def test_redact_keeps_placeholders_that_are_already_in_the_text(text, expected):
    assert redact([text]).texts == [expected]


def test_redact_hides_a_name_the_model_misses_the_second_time():
    # In a list, without a sentence around it, the model misses Whitfield
    result = redact(["Mrs Helen Whitfield wants a new kitchen.\nActions:\n- Whitfield: send the drawings"])

    assert "Whitfield" not in result.texts[0]


def test_redact_hides_names_with_separate_accents():
    text = "Rene\u0301 Bakker belt maandag met Jose\u0301 de Vries over het dak, en dat is klaar."

    assert redact([text]).texts == ["[PERSON_1] belt maandag met [PERSON_2] over het dak, en dat is klaar."]


def test_redact_picks_the_polish_model_by_itself():
    [redacted] = redact([POLISH]).texts

    assert "Kowalski" not in redacted
    assert "Budimex" not in redacted


def test_redact_uses_one_language_for_all_texts(monkeypatch):
    # "Elektryk" alone is too short to recognise as Polish, but the other text makes it clear
    asked = []

    def find(texts, language):
        asked.append((texts, language))
        return [[] for _ in texts]

    monkeypatch.setattr(redactor, "find_names", find)

    redact(["Elektryk", POLISH])

    assert asked == [(["Elektryk", POLISH], "pl")]


def test_redact_puts_the_names_in_the_right_text():
    texts = ["Notes of Monday", "Gary Mason called.", "", "Helen Whitfield called.", "Nothing new"]

    assert redact(texts).texts == ["Notes of Monday", "[PERSON_1] called.", "", "[PERSON_2] called.", "Nothing new"]
