import pytest

from app.redaction.redaction_result import RedactionResult
from tests import score
from tests.score import Mark, compare, documents, mistakes, read_marks, recorded, score_all, visible_words

GROUPS = [f"{folder} {language}" for folder in score.FOLDERS for language in score.LANGUAGES]


# --- The command counts correctly. These tests use a fixed result instead of the models ---

def check(marked: str, redacted: str, mapping: dict[str, str]) -> tuple[list[list[str]], list[str]]:
    """Per mark the words that are still visible, and the words that were hidden by mistake."""
    text, marks = read_marks(marked)
    hidden = score.hidden_characters(text, RedactionResult([redacted], mapping))
    return [visible_words(text, mark, hidden) for mark in marks], mistakes(text, marks, hidden)


def test_reads_the_marks():
    text, marks = read_marks("Call [[P|Gary Mason]] of [[C|Juniper]].")

    assert text == "Call Gary Mason of Juniper."
    assert marks == [Mark("people", 5, 15), Mark("companies", 19, 26)]


@pytest.mark.parametrize("marked", ["[[X|Gary]]", "[[P|Gary]", "[P|Gary]]", "[[P|]]", "[[P|Gary [[C|Mason]]]]"])
def test_a_typing_mistake_in_a_mark_stops_the_score(marked):
    with pytest.raises(ValueError):
        read_marks(marked)


def test_everything_hidden_and_nothing_by_mistake():
    assert check("Call [[P|Gary Mason]] today.", "Call [PERSON_1] today.", {"[PERSON_1]": "Gary Mason"}) == ([[]], [])


def test_a_name_counts_as_missed_if_one_word_is_visible():
    assert check("Call [[P|Gary Mason]].", "Call [PERSON_1] Mason.", {"[PERSON_1]": "Gary"}) == ([["Mason"]], [])


def test_half_a_word_is_still_visible():
    assert check("Call [[P|Mason]].", "Call [PERSON_1]on.", {"[PERSON_1]": "Mas"}) == ([["Mason"]], [])


def test_words_without_a_mark_are_hidden_by_mistake():
    visible, wrong = check("The budget of [[P|Gary]]", "[COMPANY_1] of [PERSON_1]",
                           {"[COMPANY_1]": "The budget", "[PERSON_1]": "Gary"})
    assert visible == [[]]
    assert wrong == ["The", "budget"]


def test_a_title_or_ul_is_not_a_mistake():
    visible, wrong = check("Mrs [[P|Green]], ul. [[A|Lipowa 7]]", "[PERSON_1], [ADDRESS_1]",
                           {"[PERSON_1]": "Mrs Green", "[ADDRESS_1]": "ul. Lipowa 7"})
    assert wrong == []


def test_the_same_placeholder_twice_and_ten_or_more():
    mapping = {"[PERSON_1]": "Gary", "[PERSON_10]": "Kev"}
    assert check("[[P|Gary]], [[P|Kev]], [[P|Gary]]", "[PERSON_1], [PERSON_10], [PERSON_1]", mapping) == ([[], [], []], [])


def test_a_result_that_does_not_fit_the_text_stops_the_score():
    with pytest.raises(ValueError):
        check("Call [[P|Gary]] today", "Call [PERSON_1] tomorrow", {"[PERSON_1]": "Gary"})


def test_counts_all_documents_of_a_group_together(tmp_path, monkeypatch):
    (tmp_path / "exam").mkdir()
    (tmp_path / "exam" / "en_one.txt").write_text("Budget of [[P|Gary]] and [[P|Kev]]", encoding="utf-8")
    (tmp_path / "exam" / "en_two.txt").write_text("Budget of [[P|Gary]]", encoding="utf-8")
    (tmp_path / "exam" / "nl_one.txt").write_text("Budget van [[P|Gary]]", encoding="utf-8")
    monkeypatch.setattr(score, "DOCUMENTS", tmp_path)
    monkeypatch.setattr(score, "redact", lambda texts: RedactionResult(
        [texts[0].replace("Budget", "[COMPANY_1]").replace("Gary", "[PERSON_1]")],
        {"[COMPANY_1]": "Budget", "[PERSON_1]": "Gary"}))

    result = score.score_group("exam", "en")

    assert result.total == {"people": 3}
    assert result.wrong == {"people": 1, "by mistake": 2}
    assert result.details == ["en_one: people missed: Kev (visible: Kev)", "en_one: hidden by mistake: Budget",
                              "en_two: hidden by mistake: Budget"]


def test_compare_finds_worse_and_better():
    now = {"practice en": {"people": 4, "companies": 1, "by mistake": 2}}
    before = {"practice en": {"people": 3, "companies": 2, "by mistake": 2}}

    worse, better = compare(now, before)

    assert worse == ["practice en, people: 4 now, 3 recorded"]
    assert better == ["practice en, companies: 1 now, 2 recorded"]


# --- The documents ---

def test_every_group_has_three_documents():
    assert {group: len(documents(*group.split())) for group in GROUPS} == dict.fromkeys(GROUPS, 3)


@pytest.mark.parametrize("path", sorted(score.DOCUMENTS.glob("*/*.txt")), ids=lambda path: f"{path.parent.name}/{path.stem}")
def test_documents_are_marked_and_have_no_real_email_address(path):
    text, marks = read_marks(path.read_text(encoding="utf-8"))
    emails = [text[mark.start:mark.end] for mark in marks if mark.kind == "emails"]

    assert marks
    assert text.count("@") == len(emails)
    assert all(email.endswith("@example.com") for email in emails)


# --- The score itself, with the real models ---

@pytest.fixture(scope="module")
def scores() -> dict[str, score.Score]:
    return score_all()


@pytest.mark.parametrize("group", GROUPS)
def test_the_score_did_not_get_worse(scores, group):
    """More is missed or hidden by mistake than before. See it with: python -m tests.score --details
    Is it worth it, for example because something else got much better? Then change recorded.json and say why."""
    worse, _ = compare({group: scores[group].wrong}, recorded())
    assert worse == []


def test_details_never_show_the_exam(scores):
    shown = score.report(scores, details=True)

    assert any(line in shown for line in scores["practice nl"].details)
    assert scores["exam nl"].details
    assert not any(line in shown for name in GROUPS if name.startswith("exam") for line in scores[name].details)
