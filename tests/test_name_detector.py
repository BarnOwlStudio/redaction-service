import threading
import time

import pytest

from app.redaction.detectors import name_detector
from app.redaction.detectors.name_detector import GROUP_SIZE, MODELS, PIECE_SIZE, find_names, groups, pieces, without_symbol_rows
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
        # The models have other types for places that are not a town: FAC, LOC and geogName
        pytest.param("They met at Baker Street on Monday.", "en", ("ADDRESS", "Baker Street"), id="English street"),
        pytest.param("We drove to the Lake District on Monday.", "en", ("ADDRESS", "the Lake District"),
                     id="English region"),
        pytest.param("Spotkanie jest na ulicy Jaśminowej w poniedziałek.", "pl", ("ADDRESS", "ulicy Jaśminowej"),
                     id="Polish street"),
        pytest.param("De boot voer over de Noordzee.", "nl", ("ADDRESS", "Noordzee"), id="Dutch sea"),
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


@pytest.mark.parametrize(
    "text, expected",
    [
        pytest.param("", [""], id="empty"),
        pytest.param("one two th", ["one two th"], id="fits exactly"),
        pytest.param("one t\n\nthree", ["one t\n\n", "three"], id="at an empty line"),
        pytest.param("one 2\n\n3\nfour", ["one 2\n\n", "3\nfour"], id="rather an empty line than a later line break"),
        pytest.param("one tw\n3 four", ["one tw\n", "3 four"], id="rather a line break than a later space"),
        pytest.param("One tw. 3 four", ["One tw. ", "3 four"], id="rather after a sentence than a later space"),
        pytest.param("one two three", ["one two ", "three"], id="at a space"),
        pytest.param("a\n\nb two three", ["a\n\nb two ", "three"], id="not so early that the piece is very small"),
        pytest.param("onetwothreefour", ["onetwothre", "efour"], id="no place to cut"),
        pytest.param("one two three four five", ["one two ", "three ", "four five"], id="three pieces"),
    ],
)
def test_pieces(monkeypatch, text, expected):
    monkeypatch.setattr(name_detector, "PIECE_SIZE", 10)
    monkeypatch.setattr(name_detector, "OVERLAP", 0)

    assert [piece for _, piece in pieces(text)] == expected


@pytest.mark.parametrize(
    "text, expected",
    [
        pytest.param("one two", [(0, "one two")], id="one piece"),
        pytest.param("one two three four five six", [(0, "one two three four "), (14, "four five six")], id="whole words"),
        pytest.param("one two three\nab\nfive six seven", [(0, "one two three\nab\n"), (14, "ab\nfive six seven")],
                     id="a word after a line break"),
        pytest.param("onetwothreefourfivesix", [(0, "onetwothreefourfives"), (13, "urfivesix")], id="no spaces"),
    ],
)
def test_pieces_overlap(monkeypatch, text, expected):
    monkeypatch.setattr(name_detector, "PIECE_SIZE", 20)
    monkeypatch.setattr(name_detector, "OVERLAP", 7)

    assert list(pieces(text)) == expected


@pytest.mark.parametrize(
    "language, before, after",
    [
        ("en", "The plumber comes on Monday. " * 20 + "Then we talked to Erica\n", "Mason about the red furniture."),
        ("pl", "Hydraulik przyjdzie jutro. " * 20 + "Potem rozmawialiśmy z panem Robertem\n", "Kowalskim o meblach."),
        ("nl", "De loodgieter komt maandag. " * 20 + "Gisteren belde Robert\n", "Visser over de offerte."),
    ],
)
def test_a_name_on_a_cut_is_hidden_as_one_name(monkeypatch, language, before, after):
    name = before.split()[-1] + "\n" + after.split()[0]
    monkeypatch.setattr(name_detector, "PIECE_SIZE", len(before) + 5)

    # Check that the cut is really inside the name
    assert next(pieces(before + after)) == (0, before)

    result = redact([before + after])

    assert result.texts == [(before + after).replace(name, "[PERSON_1]")]
    assert result.mapping == {"[PERSON_1]": name}


@pytest.mark.parametrize("language, sentence", [("en", ENGLISH), ("pl", POLISH), ("nl", DUTCH)])
def test_a_long_text_gives_the_same_names_in_pieces(monkeypatch, language, sentence):
    text = "\n\n".join(f"{number}. {sentence}" for number in range(40))
    in_one_go = find_names([text], language)

    monkeypatch.setattr(name_detector, "PIECE_SIZE", 500)

    # With a short text before and after it, to see that every name ends up in the right text
    first, long_one, last = find_names([sentence, text, sentence], language)

    assert first == last == find_names([sentence], language)[0]
    # Names in the overlap are found twice
    assert set(long_one) == set(in_one_go[0])


def test_the_model_never_reads_more_than_one_piece_at_a_time(monkeypatch):
    # The memory it needs depends on how much it reads at once
    sizes = []
    model = MODELS["en"]

    class MeasuringModel:
        memory_zone = model.memory_zone

        def pipe(self, texts):
            sizes.append(sum(len(text) for text in texts))
            return [model.make_doc(text) for text in texts]

    monkeypatch.setitem(name_detector.MODELS, "en", MeasuringModel())

    find_names([(ENGLISH + "\n") * 1_000, ENGLISH], "en")

    assert len(sizes) > 1
    assert max(sizes) <= PIECE_SIZE


def test_a_text_of_more_than_a_million_characters_is_not_too_long():
    # spaCy refuses more than 1,000,000 characters at once. Mostly spaces, because those are fast.
    spaces = " " * 1_000_000

    result = redact([f"Gary Mason called.{spaces}Helen Whitfield called."])

    assert result.texts == [f"[PERSON_1] called.{spaces}[PERSON_2] called."]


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


@pytest.mark.parametrize("row", ["=" * 5_000, "_" * 5_000, "=-*#" * 1_250], ids=["equals", "underscores", "mixed"])
def test_a_long_row_of_symbols_is_fast(row):
    # Without a fix, 5,000 of the same symbol take seconds, and twice as many take four times as long
    text = f"Gary Mason called.\n{row}\nHelen Whitfield called."
    start = time.perf_counter()

    result = redact([text])

    assert time.perf_counter() - start < 0.5
    # The row itself comes back unchanged, and the names after it are still in the right place
    assert result.texts == [f"[PERSON_1] called.\n{row}\n[PERSON_2] called."]


def test_only_long_rows_of_symbols_are_hidden_from_the_model():
    assert without_symbol_rows("a" + "=" * 40 + "b") == "a" + " " * 40 + "b"
    assert without_symbol_rows("a" + "=" * 39 + "b") == "a" + "=" * 39 + "b"
    # Letters, digits and line breaks are never touched
    assert without_symbol_rows("x" * 50 + "1" * 50 + "\n" * 50) == "x" * 50 + "1" * 50 + "\n" * 50


def test_no_words_of_a_text_stay_in_memory():
    text = "Please call Zbyrandolph Quixwell at zq.unique77@example.com or 01632 960918."

    assert ("PERSON", "Zbyrandolph Quixwell") in found(text, "en")

    # spaCy remembers every word it sees, until the service stops
    for word in ["Zbyrandolph", "Quixwell", "zq.unique77@example.com", "960918"]:
        assert word not in MODELS["en"].vocab.strings


def test_a_text_that_fails_does_not_break_the_next_one(monkeypatch):
    model = MODELS["en"]

    class BrokenModel:
        memory_zone = model.memory_zone

        def pipe(self, texts):
            raise ValueError()

    with monkeypatch.context() as broken:
        broken.setitem(name_detector.MODELS, "en", BrokenModel())
        with pytest.raises(ValueError):
            find_names(["Gary Mason called."], "en")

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
