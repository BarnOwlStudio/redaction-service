import threading
import time

import pytest

from app.redaction.detectors import name_detector
from app.redaction.detectors.name_detector import MODELS, detect_language, find_names
from app.redaction import redactor
from app.redaction.redactor import redact

ENGLISH = "Gary Mason from Juniper Interiors visited the house in Manchester on Monday."
POLISH = "Tomasz Kowalski z firmy Budimex spotkał się z klientem w Krakowie w poniedziałek."
DUTCH = "Jan de Vries woont in Utrecht en werkt sinds maandag voor Philips."


def found(text: str, language: str) -> list[tuple[str, str]]:
    """What was found, as (type, the words themselves): easier to read than positions."""
    return [(match.type, text[match.start:match.end]) for match in find_names(text, language)]


@pytest.mark.parametrize(
    "texts, language",
    [
        pytest.param([ENGLISH], "en", id="English"),
        pytest.param([POLISH], "pl", id="Polish"),
        pytest.param(["Prosze o kontakt z klientem, to jest pilne i nie moze czekac."], "pl", id="Polish without accents"),
        pytest.param(["The meeting with Agnieszka Wróblewicz is on Monday, and she will bring the plans."], "en",
                     id="English with a Polish name"),
        pytest.param([DUTCH], "nl", id="Dutch"),
        pytest.param(["Elektryk", POLISH], "pl", id="all texts count together"),
        pytest.param([], "en", id="no texts"),
        pytest.param([""], "en", id="an empty text"),
    ],
)
def test_detect_language(texts, language):
    assert detect_language(texts) == language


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
    assert find_names("", language) == []


def test_no_words_of_a_text_stay_in_memory():
    text = "Please call Zbyrandolph Quixwell at zq.unique77@example.com or 01632 960918."

    assert ("PERSON", "Zbyrandolph Quixwell") in found(text, "en")

    # spaCy remembers every word it sees, until the service stops
    for word in ["Zbyrandolph", "Quixwell", "zq.unique77@example.com", "960918"]:
        assert word not in MODELS["en"].vocab.strings


def test_a_text_that_fails_does_not_break_the_next_one():
    with pytest.raises(ValueError):
        find_names("a " * 500_001, "en")

    assert found("Gary Mason called.", "en") == [("PERSON", "Gary Mason")]


def test_the_models_read_one_text_at_a_time(monkeypatch):
    # Several texts at once need so much memory that the service stops
    busy = []
    most_at_once = []
    model = MODELS["en"]

    class SlowModel:
        memory_zone = model.memory_zone

        def __call__(self, text):
            busy.append(text)
            most_at_once.append(len(busy))
            time.sleep(0.05)
            busy.pop()
            return model.make_doc(text)

    monkeypatch.setitem(name_detector.MODELS, "en", SlowModel())
    threads = [threading.Thread(target=find_names, args=("Gary Mason called.", "en")) for _ in range(5)]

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
    languages = []
    monkeypatch.setattr(redactor, "find_names", lambda text, language: languages.append(language) or [])

    redact(["Elektryk", POLISH])

    assert languages == ["pl", "pl"]
