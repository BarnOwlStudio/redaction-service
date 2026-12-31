import pytest

from app.redaction.detectors.repeat_detector import find_repeats, search_terms


def found(text: str, terms: dict[str, str]) -> list[tuple[str, str]]:
    return [(match.type, text[match.start:match.end]) for match in find_repeats(text, terms)]


@pytest.mark.parametrize(
    "type, name, language, expected",
    [
        pytest.param("PERSON", "Gary Mason", "en", ["Gary Mason", "Gary", "Mason"], id="a person: every part"),
        pytest.param("PERSON", "Gary", "en", ["Gary"], id="one word"),
        pytest.param("COMPANY", "Juniper Interiors", "en", ["Juniper Interiors"], id="a company: only the full name"),
        pytest.param("ADDRESS", "New York", "en", ["New York"], id="a place: only the full name"),
        pytest.param("PERSON", "Jo Mason", "en", ["Jo Mason", "Mason"], id="a short part"),
        pytest.param("COMPANY", "B", "pl", [], id="a short name"),
        pytest.param("PERSON", "Jan van den Berg", "nl", ["Jan van den Berg", "Jan", "Berg"], id="parts without a capital"),
        pytest.param("PERSON", "The Mason", "en", ["The Mason", "Mason"], id="a common word with a capital"),
        pytest.param("PERSON", "Will", "en", [], id="a name that is only a common word"),
        pytest.param("PERSON", "Mrs Helen Whitfield", "en", ["Mrs Helen Whitfield", "Helen", "Whitfield"], id="a title"),
        pytest.param("PERSON", "Dhr. Jansen", "nl", ["Dhr. Jansen", "Jansen"], id="a title with a dot"),
        pytest.param("PERSON", "Mrs", "en", [], id="only a title"),
        pytest.param("PERSON", "Mrs.", "en", [], id="only a title, with a dot"),
        pytest.param("PERSON", "Mr.", "en", [], id="only a short title, with a dot"),
        pytest.param("PERSON", "Dhr.", "nl", [], id="only a Dutch title, with a dot"),
        pytest.param("PERSON", "Mrs. Green", "en", ["Mrs. Green", "Green"], id="a name after a title with a dot"),
        pytest.param("COMPANY", "Juniper Ltd.", "en", ["Juniper Ltd."], id="a company keeps its dot"),
        pytest.param("COMPANY", "B.V.", "nl", ["B.V."], id="a dot that is not at the end counts as a letter"),
        pytest.param("PERSON", "Panu Nowak", "pl", ["Panu Nowak", "Nowak"], id="a Polish title"),
        pytest.param("COMPANY", "klient", "pl", [], id="no capital at all"),
        pytest.param("PERSON", "Anna Nowak-Kowalska", "pl", ["Anna Nowak-Kowalska", "Anna", "Nowak-Kowalska"],
                     id="a double surname"),
        pytest.param("PERSON", "Sean O'Brien", "en", ["Sean O'Brien", "Sean", "O'Brien"], id="an apostrophe"),
        pytest.param("PERSON", "Gary Mason's", "en", ["Gary Mason's", "Gary Mason", "Gary", "Mason"], id="a possessive"),
        pytest.param("PERSON", "Mason’s", "en", ["Mason’s", "Mason"], id="a possessive with a curly apostrophe"),
        pytest.param("PERSON", "Gary Mason’s", "en", ["Gary Mason’s", "Gary Mason", "Gary", "Mason"],
                     id="a possessive of two words with a curly apostrophe"),
        pytest.param("PERSON", 'Robert "Bobby" Mason', "en", ['Robert "Bobby" Mason', "Robert", "Bobby", "Mason"],
                     id="a nickname in quotes"),
        pytest.param("COMPANY", "de Zonnehoek", "nl", ["de Zonnehoek"], id="a company that starts with a small letter"),
        pytest.param("COMPANY", "Juniper Interiors's", "en", ["Juniper Interiors's", "Juniper Interiors"],
                     id="a possessive company"),
        pytest.param("COMPANY", "Juniper Interiors'", "en", ["Juniper Interiors'", "Juniper Interiors"],
                     id="a possessive without an s"),
        pytest.param("COMPANY", "Budimex’s", "en", ["Budimex’s", "Budimex"], id="a possessive company, curly apostrophe"),
        pytest.param("ADDRESS", "London's", "en", ["London's", "London"], id="a possessive place"),
        pytest.param("PERSON", "Łukasz Żak", "pl", ["Łukasz Żak", "Łukasz", "Żak"], id="Polish capitals"),
    ],
)
def test_search_terms(type, name, language, expected):
    assert search_terms(type, name, language) == expected


@pytest.mark.parametrize(
    "text, expected",
    [
        pytest.param("Mason called, then Mason left.", ["Mason", "Mason"], id="every time"),
        pytest.param("Is it Mason's? (Mason)", ["Mason", "Mason"], id="next to punctuation"),
        pytest.param("Ask _Mason_, see offer_Mason.pdf and Mason_2.pdf", ["Mason"] * 3, id="next to an underscore"),
        pytest.param("Mason is a mason.", ["Mason"], id="not in lower case"),
        pytest.param("Masonry by DeMason, Masons, Mason2, 2Mason", [], id="not inside another word"),
        pytest.param("Nothing here", [], id="not there"),
        pytest.param("", [], id="empty"),
    ],
)
def test_find_repeats(text, expected):
    assert found(text, {"Mason": "PERSON"}) == [("PERSON", name) for name in expected]


def test_find_repeats_keeps_the_type_of_each_name():
    terms = {"Mason": "PERSON", "Juniper Interiors": "COMPANY"}

    assert found("Juniper Interiors sent Mason", terms) == [("PERSON", "Mason"), ("COMPANY", "Juniper Interiors")]


def test_find_repeats_finds_a_name_with_a_line_break_in_it():
    assert found("from Juniper\nInteriors today", {"Juniper Interiors": "COMPANY"}) == [("COMPANY", "Juniper\nInteriors")]


def test_find_repeats_searches_for_a_name_that_was_found_with_a_line_break_in_it():
    assert found("from Juniper Interiors today", {"Juniper\nInteriors": "COMPANY"}) == [("COMPANY", "Juniper Interiors")]


def test_find_repeats_takes_the_name_literally():
    # The dots must not match just any character
    assert found("Budimex Sp. z o.o. and Budimex Spa z oxo.", {"Budimex Sp. z o.o.": "COMPANY"}) == [
        ("COMPANY", "Budimex Sp. z o.o.")
    ]
