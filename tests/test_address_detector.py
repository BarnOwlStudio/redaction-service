import time

import pytest

from app.redaction import redactor
from app.redaction.detectors.address_detector import find_addresses, street_and_town
from app.redaction.pii_match import PiiMatch
from app.redaction.redactor import merge_overlaps, redact


def found_in(text: str) -> list[str]:
    return [text[match.start:match.end] for match in merge_overlaps(find_addresses(text))]


@pytest.mark.parametrize(
    "address",
    [
        # English
        "14 Jasmine Close",
        "27a Station Road",
        "112-114 Old Mill Park",
        "Flat 3, 8 Orchard Court",
        "Unit 4, Mill Lane",
        "Station Road",
        "14 Jasmine\nClose",
        "14 Jasmine Close, Little Hadworth, ZZ99 9ZZ",
        "14 Jasmine Close\nLittle Hadworth\nZZ99 9ZZ",
        "Station Road ZZ9 9ZZ",
        "ZZ99 9ZZ",
        "ZZ99\n9ZZ",
        # Dutch
        "Jasmijnstraat 14",
        "Prins Hendrikkade 118-2",
        "Stationsweg 8 bis",
        "Lange Dijk 27a",
        "1234 SS Oosterveen",
        "1234SS",
        "1234 SS Bergen op Zoom",
        # Polish
        "ul. Jaśminowa 14",
        "ul. Lipowa 7/12",
        "os. Słoneczne 8 m. 3",
        "ul. 3 Maja 5",
        "ul. gen. Jana Nowaka 4",
        "ulicy Lipowej",
        "al. Łąkowa 5",
        "43-999 Zielonogaj",
        "62-997 Brzezinki Nowe",
    ],
)
def test_finds_a_whole_address(address):
    assert found_in(f"to jest {address}, is here") == [address]


@pytest.mark.parametrize(
    "text",
    [
        "The meeting is on 14 October 2026 at 10.30.",
        "Take the A29 at 7PM, or the A29 7PM bus",
        "45 m² of tiles, 12 lamps and 2500 mm of pipe",
        "In 2026 EU rules change, and 1500 KM is far",
        "see case 25-310 CD and pages 10-150",
        "Ask Harry Hill about Google Drive",
        "Onderweg is er koffie. Onderweg stoppen we.",
        "close the road, and clean the street",
        "Kerkstraat 15 mei",
        "Kerkstraat 10 uur",
        "Kerkstraat 10.30",
        "Kerkstraat 2026",
        # Only a piece of a longer word or number
        "Station Roadworks start on Monday",
        "Paul. Gary called",
        "order ABC12 3DE and order AB12 3DEF",
        "order 91234 AB and order 143-999 Zielonogaj",
    ],
)
def test_leaves_other_numbers_and_words_alone(text):
    assert found_in(text) == []


@pytest.mark.parametrize(
    "text, expected",
    [
        ("On Station Road", ["Station Road"]),
        ("Station Road 7pm", ["Station Road"]),
        ("at 10.30 Station Road was closed", ["Station Road"]),
        ("in 2026 Station Road was closed", ["Station Road"]),
        # The next word can be a person
        ("ul. Kwiatowej Anna Nowak", ["ul. Kwiatowej"]),
        ("ul. Lipowa 15 maja", ["ul. Lipowa"]),
        ("ul. Lipowa 7 w Dolanach", ["ul. Lipowa 7"]),
    ],
)
def test_finds_only_the_address(text, expected):
    assert found_in(text) == expected


def the_model_finds(monkeypatch, *names: tuple[str, str]):
    """The model finds each (type, name) at the first place in a text."""
    def find_in(text):
        return [PiiMatch(type, text.index(name), text.index(name) + len(name)) for type, name in names if name in text]

    def find(texts, language):
        return [find_in(text) for text in texts]

    monkeypatch.setattr(redactor, "find_names", find)


@pytest.mark.parametrize(
    "text, expected",
    [
        # One placeholder for a whole address
        ("Jasmijnstraat 14, 1234 SS Oosterveen.", "[ADDRESS_1]."),
        ("ul. Jaśminowa 14, 43-999 Zielonogaj.", "[ADDRESS_1]."),
        ("14 Jasmine Close, Manchester.", "[ADDRESS_1]."),
        ("Leeds ZZ99 9ZZ.", "[ADDRESS_1]."),
        # Two addresses stay two
        ("14 Jasmine Close, 27a Station Road.", "[ADDRESS_1], [ADDRESS_2]."),
        ("ZZ99 9ZZ, ZZ99 7AB.", "[ADDRESS_1], [ADDRESS_2]."),
        # Two towns are not one address
        ("Manchester, Leeds.", "[ADDRESS_1], [ADDRESS_2]."),
        ("14 Jasmine Close in Manchester.", "[ADDRESS_1] in [ADDRESS_2]."),
        ("14 Jasmine Close, Gary Mason.", "[ADDRESS_1], [PERSON_1]."),
        ("Gary Mason, 14 Jasmine Close.", "[PERSON_1], [ADDRESS_1]."),
        # The 14 belongs to the next street, not to Leeds
        ("Leeds 14 Jasmine Close.", "[ADDRESS_1]."),
        # The model found the street, so the number after it is a house number
        ("Zamkowa 9, parter", "[ADDRESS_1], parter"),
        ("Zamkowa 9 w Dolanach", "[ADDRESS_1] w Dolanach"),
        ("Zamkowa 9", "[ADDRESS_1]"),
        # But not always
        ("Leeds 9 houses", "[ADDRESS_1] 9 houses"),
        ("Leeds 2026.", "[ADDRESS_1] 2026."),
        ("Leeds 14 May.", "[ADDRESS_1] 14 May."),
        ("Gary Mason 9.", "[PERSON_1] 9."),
        # A phone number is never part of an address
        ("Zamkowa 07700 900412.", "[ADDRESS_1] [PHONE_1]."),
    ],
)
def test_redact_gives_a_whole_address_one_placeholder(monkeypatch, text, expected):
    the_model_finds(monkeypatch, ("ADDRESS", "Manchester"), ("ADDRESS", "Leeds"), ("ADDRESS", "Zamkowa"),
                    ("PERSON", "Gary Mason"))

    result = redact([text])

    assert result.texts == [expected]

    restored = result.texts[0]
    for placeholder, original in result.mapping.items():
        restored = restored.replace(placeholder, original)
    assert restored == text


def test_redact_hides_a_street_also_without_its_number(monkeypatch):
    the_model_finds(monkeypatch)

    dutch = redact(["Jasmijnstraat 14, 1234 SS Oosterveen", "De Jasmijnstraat ligt in Oosterveen."])
    english = redact(["Flat 3, 8 Orchard Court", "A Flat near Orchard Court"])

    assert dutch.texts == ["[ADDRESS_1]", "De [ADDRESS_2] ligt in [ADDRESS_3]."]
    assert english.texts == ["[ADDRESS_1]", "A Flat near [ADDRESS_2]"]


@pytest.mark.parametrize(
    "address, names",
    [
        ("Flat 3, 8 Orchard Court, Leeds ZZ99 9ZZ", ["Orchard Court", "Leeds"]),
        ("14 Jasmine Close\nLittle Hadworth\nZZ99 9ZZ", ["Jasmine Close", "Little Hadworth"]),
        # The street breaks over two lines: "Close" is not a name on its own
        ("14 Jasmine\nClose", ["Jasmine\nClose"]),
        ("Jasmijnstraat 14, 1234 SS Oosterveen", ["Jasmijnstraat", "Oosterveen"]),
        ("ul. Lipowa 8 m. 3, 43-999 Zielonogaj", ["Lipowa", "Zielonogaj"]),
        # No number: the model can be wrong, and then every "Treatment" would be hidden
        ("the Hadworth\nTreatment", []),
    ],
)
def test_street_and_town(address, names):
    assert street_and_town(address) == names


def test_redact_stays_fast_with_strange_texts():
    # Without a limit on the abbreviations, this took 6 seconds
    text = "ul. a. " * 8000
    start = time.perf_counter()

    assert found_in(text) == []
    assert time.perf_counter() - start < 2
