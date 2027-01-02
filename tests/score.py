"""Shows how much personal data the service hides in our own documents, and what it hides by mistake.

    python -m tests.score             the score
    python -m tests.score --details   also what went wrong, but only in the practice documents

What the marks mean, and why there are two folders: see documents/README.md.
"""
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from app.redaction.redaction_result import RedactionResult
from app.redaction.redactor import redact

DOCUMENTS = Path(__file__).parent / "documents"
RECORDED = DOCUMENTS / "recorded.json"
FOLDERS = ["practice", "exam"]
LANGUAGES = ["en", "nl", "pl"]

KINDS = {"P": "people", "C": "companies", "A": "addresses", "E": "emails", "T": "phones"}
BY_MISTAKE = "by mistake"

# [[P|Gary Mason]]
MARK = re.compile(r"\[\[([A-Z])\|([^\[\]]+)]]")

# Words next to a name or street that may be hidden with it, so they are not a mistake.
# On purpose not the list of the service itself: a change there must not change how we count.
MAY_BE_HIDDEN = set("mr mrs ms dr s dhr mevr mevrouw meneer heer de "
                    "pan pana panem pani panią panie państwo państwa ul al os".split())


@dataclass(frozen=True)
class Mark:
    """One right answer: text[start:end] must be hidden."""
    kind: str
    start: int
    end: int


@dataclass
class Score:
    """The result of all documents in one folder and one language."""
    total: Counter = field(default_factory=Counter)  # {"people": 46}
    wrong: Counter = field(default_factory=Counter)  # missed, per kind, and the words hidden by mistake
    details: list[str] = field(default_factory=list)


def read_marks(marked: str) -> tuple[str, list[Mark]]:
    """Takes the marks out: "Call [[P|Gary]]" gives "Call Gary" and where Gary is."""
    text = ""
    marks = []
    position = 0

    for found in MARK.finditer(marked):
        text += marked[position:found.start()]
        letter, words = found.groups()
        if letter not in KINDS:
            raise ValueError(f"Unknown mark: {found.group()}")
        marks.append(Mark(KINDS[letter], len(text), len(text) + len(words)))
        text += words
        position = found.end()

    text += marked[position:]

    # Without this, a typing mistake in a mark would quietly change the score
    if re.search(r"\[\[|]]|\[?[A-Z]\|", text):
        raise ValueError("A mark is not written as [[P|Gary Mason]]")

    return text, marks


def hidden_characters(text: str, result: RedactionResult) -> list[bool]:
    """For every character of the text: is it hidden? Walks through the redacted text and puts the originals back."""
    hidden = []
    original = ""
    position = 0
    [redacted] = result.texts

    for found in re.finditer(r"\[\w+_\d+]", redacted):
        if found.group() not in result.mapping:
            continue

        between = redacted[position:found.start()]
        words = result.mapping[found.group()]
        original += between + words
        hidden += [False] * len(between) + [True] * len(words)
        position = found.end()

    original += redacted[position:]
    hidden += [False] * (len(text) - len(hidden))

    if original != text:
        raise ValueError("The redacted text and the mapping together don't give the original text")

    return hidden


def visible_words(text: str, mark: Mark, hidden: list[bool]) -> list[str]:
    """The words of this name that someone can still read. It only counts as hidden if there are none."""
    return [word.group() for word in re.finditer(r"\w+", text)
            if mark.start < word.end() and word.start() < mark.end and not all(hidden[word.start():word.end()])]


def mistakes(text: str, marks: list[Mark], hidden: list[bool]) -> list[str]:
    """The words that were hidden, but that are no personal data."""
    return [word.group() for word in re.finditer(r"\w+", text)
            if any(hidden[word.start():word.end()])
            and word.group().lower() not in MAY_BE_HIDDEN
            and not any(mark.start < word.end() and word.start() < mark.end for mark in marks)]


def documents(folder: str, language: str) -> list[Path]:
    return sorted((DOCUMENTS / folder).glob(f"{language}_*.txt"))


def score_group(folder: str, language: str) -> Score:
    score = Score()

    for path in documents(folder, language):
        text, marks = read_marks(path.read_text(encoding="utf-8"))
        hidden = hidden_characters(text, redact([text]))

        for mark in marks:
            score.total[mark.kind] += 1
            visible = visible_words(text, mark, hidden)
            if visible:
                score.wrong[mark.kind] += 1
                score.details.append(f"{path.stem}: {mark.kind} missed: {text[mark.start:mark.end]}"
                                     f" (visible: {' '.join(visible)})")

        by_mistake = mistakes(text, marks, hidden)
        score.wrong[BY_MISTAKE] += len(by_mistake)
        if by_mistake:
            score.details.append(f"{path.stem}: hidden by mistake: {', '.join(by_mistake)}")

    return score


def score_all() -> dict[str, Score]:
    return {f"{folder} {language}": score_group(folder, language) for folder in FOLDERS for language in LANGUAGES}


def recorded() -> dict[str, dict[str, int]]:
    """How many were wrong the last time we wrote it down. Everything that is not in it is 0."""
    return json.loads(RECORDED.read_text(encoding="utf-8"))


def compare(now: dict[str, dict[str, int]], before: dict[str, dict[str, int]]) -> tuple[list[str], list[str]]:
    """What got worse and what got better. These numbers count mistakes, so higher is worse."""
    worse, better = [], []

    for group, wrong in now.items():
        for kind in [*KINDS.values(), BY_MISTAKE]:
            new, old = wrong.get(kind, 0), before.get(group, {}).get(kind, 0)
            if new != old:
                (worse if new > old else better).append(f"{group}, {kind}: {new} now, {old} recorded")

    return worse, better


def report(scores: dict[str, Score], details: bool) -> str:
    lines = [f"{'hidden':12}" + "".join(f"{kind:>11}" for kind in [*KINDS.values(), BY_MISTAKE])]

    for group, score in scores.items():
        cells = [f"{score.total[kind] - score.wrong[kind]}/{score.total[kind]}" for kind in KINDS.values()]
        cells.append(str(score.wrong[BY_MISTAKE]))
        lines.append(f"{group:12}" + "".join(f"{cell:>11}" for cell in cells))

    worse, better = compare({group: score.wrong for group, score in scores.items()}, recorded())
    for title, changes in [("Worse than recorded:", worse), ("Better than recorded, so lower recorded.json:", better)]:
        if changes:
            lines += ["", title, *changes]

    if details:
        # Whoever sees what goes wrong in the exam, makes rules for it. Then it no longer tells us anything.
        lines += ["", "What went wrong in the practice documents:"]
        for group, score in scores.items():
            if group.startswith("practice"):
                lines += score.details

    return "\n".join(lines)


if __name__ == "__main__":
    print(report(score_all(), details="--details" in sys.argv))
